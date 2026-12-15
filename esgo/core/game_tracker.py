# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun Süreç ve PID/SID İzleme Modülü.

Başlatılan oyunların PID ve SID (Session ID) bilgilerini `~/.config/esgo/active/*.pid.json`
dosyalarında tutarak çalışan ve yetim (orphan) kalan süreçlerin güvenle taranmasını ve sonlandırılmasını sağlar.
"""

import datetime
import json
import os
from pathlib import Path
from typing import Optional

import psutil  # type: ignore[import-untyped]

from esgo.core import logger
from esgo.core.file_utils import safe_json_save
from esgo.core.process_tracker import kill_all_wine_processes
from esgo.core.xdg import esgo_config_dir

ACTIVE_DIR: str = str(esgo_config_dir() / "active")


def _path(safe_name: str) -> str:
    """
    Güvenli oyun adı için PID meta veri dosyası yolunu üretir.

    Args:
        safe_name (str): Alfanümerik güvenli oyun adı.

    Returns:
        str: PID dosyasının mutlak yolu.
    """
    return str(Path(ACTIVE_DIR) / f"{safe_name}.pid.json")


def write_pid_file(name: str, safe_name: str, exe: str, prefix: str, sid: int) -> None:
    """
    Başlatılan bir oyun için PID/SID bilgilerini JSON olarak diske yazar.

    Args:
        name (str): Oyunun kullanıcıya gösterilen adı.
        safe_name (str): Güvenli dosya adı formatındaki oyun adı.
        exe (str): Çalıştırılan dosyanın yolu.
        prefix (str): Kullanılan Wineprefix veya Steam compat data yolu.
        sid (int): Oyun oturumunun Session ID (SID) değeri.
    """
    os.makedirs(ACTIVE_DIR, exist_ok=True)
    data: dict[str, object] = {
        "name": name,
        "exe": exe,
        "prefix": prefix,
        "sid": sid,
        "launcher_pid": os.getpid(),
        "started_at": datetime.datetime.now().isoformat(),
    }
    safe_json_save(_path(safe_name), data, indent=2)
    logger.debug(f"PID dosyasi olusturuldu: {_path(safe_name)} (SID: {sid})")


def remove_pid_file(safe_name: str) -> None:
    """
    Oyun kapandığında PID meta veri dosyasını temizler.

    Args:
        safe_name (str): Güvenli dosya adı formatındaki oyun adı.
    """
    path = _path(safe_name)
    try:
        if os.path.exists(path):
            os.remove(path)
            logger.debug(f"PID dosyasi silindi: {path}")
    except OSError as e:
        logger.warning(f"PID dosyasi silinemedi ({path}): {e}")


def list_active_games() -> list[dict[str, object]]:
    """
    Halen çalışan veya yetim kalmış oyun süreçlerini tespit eder ve listeler.

    Returns:
        list[dict[str, object]]: Aktif oyunların meta veri sözlükleri listesi.
            Her sözlük JSON-benzeri `object` değerleri içerir (str/int/bool).
    """
    games: list[dict[str, object]] = []
    if not os.path.isdir(ACTIVE_DIR):
        return games

    for fname in os.listdir(ACTIVE_DIR):
        if not fname.endswith(".pid.json"):
            continue
        fpath = str(Path(ACTIVE_DIR) / fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data: dict[str, object] = json.load(f)
            data["pid_file"] = fpath
            launcher_pid = int(data.get("launcher_pid", 0))
            data["orphan"] = launcher_pid > 0 and not psutil.pid_exists(launcher_pid)

            sid = int(data.get("sid", 0))
            data["alive"] = _sid_has_processes(sid) if sid else False

            games.append(data)
        except json.JSONDecodeError as e:
            logger.warning(f"Bozuk PID dosyasi ({fpath}): {e}")
        except (OSError, ValueError, TypeError, UnicodeDecodeError) as e:
            logger.warning(f"PID dosyasi okunamadi ({fpath}): {e}")

    return games


def _sid_has_processes(sid: int) -> bool:
    """
    Belirtilen SID altında canlı (zombi olmayan) süreçlerin olup olmadığını kontrol eder.

    Args:
        sid (int): Kontrol edilecek Session ID.

    Returns:
        bool: SID altında aktif süreç varsa True, aksi halde False.
    """
    for proc in psutil.process_iter(["pid", "status"]):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            if os.getsid(proc.pid) == sid:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError) as e:
            logger.debug(f"SID kontrolunde surec erisilemedi: {e}")
    return False


def kill_game_by_pid_file(fpath: str) -> int:
    """
    Belirtilen PID dosyasına ait oyunun tüm süreçlerini ve alt Wine süreçlerini güvenle sonlandırır.

    Yalnızca hedef oyunun SID'sine, çalıştırılabilir dosyasına ve Wineprefix yoluna eşleşen süreçler öldürülür.

    Args:
        fpath (str): Hedef oyunun PID dosya yolu.

    Returns:
        int: Sonlandırılan süreç sayısı.
    """
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            data: dict[str, object] = json.load(f)
    except (OSError, json.JSONDecodeError, ValueError, TypeError, UnicodeDecodeError) as e:
        logger.warning(f"Kill icin PID dosyasi okunamadi ({fpath}): {e}")
        return 0

    sid = int(data.get("sid", 0))
    exe = str(data.get("exe", ""))
    prefix = str(data.get("prefix", ""))
    killed_pids: set[int] = set()

    if sid:
        for proc in psutil.process_iter(["pid", "status"]):
            try:
                if proc.status() == psutil.STATUS_ZOMBIE:
                    continue
                if os.getsid(proc.pid) == sid:
                    killed_pids.add(proc.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError) as e:
                logger.debug(f"SID bazli kill atlandi: {e}")

    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid in killed_pids:
                continue
            if not psutil.pid_exists(proc.pid):
                continue
            cmdline = " ".join(proc.cmdline() or []).lower()
            pname = (proc.info.get("name") or "").lower()

            if exe and exe.lower() in cmdline:
                killed_pids.add(proc.pid)
                continue
            if prefix and prefix.lower() in cmdline:
                killed_pids.add(proc.pid)
                continue
            if pname in ("wine", "wine64", "wineserver") and prefix:
                try:
                    penv = proc.environ() or {}
                    wp = penv.get("WINEPREFIX") or penv.get("STEAM_COMPAT_DATA_PATH")
                    if wp and os.path.abspath(wp).lower() == os.path.abspath(prefix).lower():
                        killed_pids.add(proc.pid)
                except (psutil.AccessDenied, psutil.ZombieProcess, OSError) as env_err:
                    logger.debug(f"Wine process env okunamadi: {env_err}")
        except (psutil.NoSuchProcess, psutil.AccessDenied) as proc_err:
            logger.debug(f"Process kill taramasinda atlandi: {proc_err}")

    # SIGKILL yerine önce SIGTERM: oyun ayarları ve DXVK/VKD3D shader
    # önbellekleri diske yazılabilsin; kalanlara reap_pids SIGKILL uygular.
    killed = 0
    if killed_pids:
        from esgo.core.download_manager import reap_pids

        killed = reap_pids(sorted(killed_pids))

    cleaned = kill_all_wine_processes()
    if cleaned:
        logger.info(f"Kill sonrasi toplu wine temizligi: {cleaned} surec.")

    try:
        os.remove(fpath)
        logger.info(f"Oyun sonlandirildi ve PID dosyasi silindi: {fpath} ({killed} surec)")
    except OSError as e:
        logger.warning(f"PID dosyasi silinemedi ({fpath}): {e}")

    return killed

