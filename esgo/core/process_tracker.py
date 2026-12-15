# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Süreç Takibi ve Oynanma Süresi Hesaplama Modülü.

Oyunların başlatılmasını ve kapanmasını PID, SID ve çalıştırılabilir dosya
adı üzerinden izleyerek oturum başlangıç ve bitiş zamanlarını hesaplar.
"""

import datetime
import os
import signal
import time
from typing import List, Optional, Set

import psutil

from esgo.core import logger

# Oyun başlatılmadan önce bekleme süresi (saniye)
_DETECT_TIMEOUT: int = 60
# Oyun kapandıktan sonraki maksimum izleme süresi (saniye) — sonsuz döngü önlemi
_TRACK_TIMEOUT: int = 12 * 3600  # 12 saat

# Hızlı eşleştirme için bilinen Wine/Proton süreç adları
_WINE_PROCESS_NAMES: frozenset[str] = frozenset({
    "wine", "wine64", "wineserver", "wineserver64", "winedbg",
    "wineboot", "winecfg", "umu-run",
    "winedevice.exe", "plugplay.exe", "services.exe",
})

# Cmdline taramasını atlamak için sistem/kabuk süreç adları
_SKIP_CMDLINE_NAMES: frozenset[str] = frozenset({
    "systemd", "dbus-daemon", "kthreadd", "python", "python3",
    "bash", "zsh", "sh", "init", "kernel", "kworker",
})


def _get_session_pids(session_id: Optional[int]) -> Set[int]:
    """
    Belirtilen oturum kimliği (SID) altındaki tüm etkin süreç PID'lerini döndürür.

    Args:
        session_id (Optional[int]): Hedef Session ID (SID).

    Returns:
        Set[int]: Oturuma ait PID'lerin kümesi.
    """
    if not session_id:
        return set()

    pids: Set[int] = set()
    for proc in psutil.process_iter(["pid", "status"]):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            if os.getsid(proc.pid) == session_id:
                pids.add(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, ProcessLookupError, PermissionError, OSError):
            continue
    return pids


def _has_context(proc: psutil.Process, cwd: str = "", prefix_path: str = "") -> bool:
    """
    Sürecin komut satırının hedef çalışma dizini veya Wineprefix ile ilişkili olup olmadığını doğrular.

    Args:
        proc (psutil.Process): Denetlenen psutil süreç nesnesi.
        cwd (str, optional): Oyun çalışma dizini.
        prefix_path (str, optional): Hedef Wineprefix dizini.

    Returns:
        bool: Süreç verilen bağlama aitse True, değilse False.
    """
    try:
        cmdline = " ".join(proc.cmdline() or []).lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        cmdline = ""

    cwd_clean = os.path.abspath(cwd).lower() if cwd else ""
    prefix_clean = os.path.abspath(prefix_path).lower() if prefix_path else ""
    return bool((cwd_clean and cwd_clean in cmdline) or (prefix_clean and prefix_clean in cmdline))


def get_pids_by_exe(
    exe_path: str,
    session_id: Optional[int] = None,
    cwd: str = "",
    prefix_path: str = "",
) -> Set[int]:
    """
    Belirtilen EXE yoluna, oturum kimliğine veya Wineprefix bağlamına sahip tüm süreç PID'lerini döndürür.

    Args:
        exe_path (str): Çalıştırılabilir dosyanın yolu veya adı.
        session_id (Optional[int], optional): Hedef Session ID.
        cwd (str, optional): Çalışma dizini.
        prefix_path (str, optional): Wineprefix yolu.

    Returns:
        Set[int]: Eşleşen tüm süreç PID'lerinin kümesi.
    """
    session_pids = _get_session_pids(session_id)
    if not exe_path:
        return session_pids

    exe_name = os.path.basename(exe_path.strip()).lower()
    exe_dir = os.path.dirname(os.path.abspath(exe_path)) if exe_path else ""
    cwd = cwd or exe_dir
    pids: Set[int] = set()

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            p_info = proc.info
            p_name = (p_info.get("name") or "").lower()
            p_pid = p_info.get("pid")

            if p_pid is None:
                continue

            if session_pids and p_pid in session_pids:
                pids.add(p_pid)
                continue

            # 1. İsim tam eşleşmesi (en ucuz kontrol — önce yap)
            if exe_name == p_name:
                pids.add(p_pid)
                continue

            if p_name in _WINE_PROCESS_NAMES:
                if _has_context(proc, cwd=cwd, prefix_path=prefix_path):
                    pids.add(p_pid)
                continue

            # 2. Sistem/kabuk süreçlerini atla
            if p_name in _SKIP_CMDLINE_NAMES:
                continue

            # 3. Sadece gerekirse cmdline'a bak (pahalı, aday süreçlerde)
            try:
                cmdline = proc.cmdline() or []
                if cmdline and exe_name in " ".join(cmdline).lower():
                    pids.add(p_pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
                # Süreç tarama sırasında ölmüş olabilir; beklenen yarış durumu.
                logger.debug(f"cmdline okunamadi (pid={p_pid}): {exc}")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return pids


def is_wine_related(name: str, cmdline: List[str]) -> bool:
    """
    Sürecin Wine/Proton ailesinden olup olmadığını ad ve komut satırına bakarak belirler.

    Yorumlayıcı öneki toleranslıdır (`python3 .../proton run` eşleşir).
    Argüman içindeki "wine" geçişleri (örn. `nvim winecfg.txt`) eşleşmez;
    yalnızca çalıştırılabilir konumuna (ilk parça + proton betiği) bakılır.

    Args:
        name (str): Süreç adı.
        cmdline (List[str]): Komut satırı parçaları.

    Returns:
        bool: Wine/Proton ailesindense True.
    """
    if (name or "").lower() in _WINE_PROCESS_NAMES:
        return True
    parts: List[str] = [str(c) for c in (cmdline or [])]
    if not parts:
        return False
    if "wine" in os.path.basename(parts[0]).lower() or os.path.basename(parts[0]).lower() == "umu-run":
        return True
    if len(parts) > 1 and os.path.basename(parts[1]).lower() in ("proton", "umu-run"):
        return True
    return False


def find_wine_pids() -> Set[int]:
    """
    Çalışan tüm Wine/Proton ailesi süreçlerinin PID'lerini döndürür.

    Zombiler ve çağıran sürecin kendisi hariçtir.

    Returns:
        Set[int]: Eşleşen PID kümesi.
    """
    found: Set[int] = set()
    me: int = os.getpid()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            info = proc.info
            pid = info.get("pid")
            if pid is None or pid == me:
                continue
            if not is_wine_related(str(info.get("name") or ""), info.get("cmdline") or []):
                continue
            try:
                if proc.status() == psutil.STATUS_ZOMBIE:
                    continue
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                continue
            found.add(pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
    return found


def kill_all_wine_processes() -> int:
    """
    Tüm Wine/Proton süreçlerini SIGTERM ile, kalanları SIGKILL ile sonlandırır.

    Bilinçli olarak geniştir: prefix/SID ayrımı yapmaz. Eşzamanlı çalışan
    başka wine oyunları veya wine uygulamaları da sonlanır.

    Returns:
        int: Sinyal gönderilen süreç sayısı.
    """
    from esgo.core.download_manager import reap_pids

    pids: Set[int] = find_wine_pids()
    if not pids:
        return 0
    logger.warning(f"Toplu wine temizligi: {len(pids)} surec sonlandiriliyor.")
    return reap_pids(sorted(pids))


def track_process(    exe_path: str,
    poll_interval: int = 2,
    session_id: Optional[int] = None,
    cwd: str = "",
    prefix_path: str = "",
) -> tuple[Optional[datetime.datetime], Optional[datetime.datetime]]:
    """
    Oyun sürecinin başlatılmasını ve kapanmasını döngüsel olarak izler.

    Args:
        exe_path (str): İzlenecek çalıştırılabilir dosya yolu.
        poll_interval (int, optional): Kontrol aralığı (saniye). Varsayılan: 2.
        session_id (Optional[int], optional): Oyun oturumunun Session ID (SID) değeri.
        cwd (str, optional): Çalışma dizini.
        prefix_path (str, optional): Wineprefix dizini.

    Returns:
        tuple[Optional[datetime.datetime], Optional[datetime.datetime]]:
        (Başlangıç zamanı, Bitiş zamanı). Oyun başlamazsa (None, None) döner.
    """
    start_time: Optional[datetime.datetime] = None
    baseline = get_pids_by_exe(exe_path, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
    detect_deadline = time.time() + _DETECT_TIMEOUT

    logger.info(f"[Tracker] İzleme başladı (Baseline: {len(baseline)}): {exe_path or 'session'}")

    # --- Oyunun başlamasını bekle ---
    game_pids: Set[int] = set()
    while time.time() < detect_deadline:
        current_pids = get_pids_by_exe(exe_path, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
        new_pids = current_pids if session_id else current_pids - baseline
        if new_pids:
            start_time = datetime.datetime.now()
            game_pids = new_pids
            logger.info(f"[Tracker] İşlem algılandı! PIDs: {game_pids} ({start_time})")
            break
        time.sleep(poll_interval)

    if not start_time:
        logger.warning("[Tracker] İşlem bulunamadı. İzleme zaman aşımına uğradı.")
        return None, None

    # --- Oyunun kapanmasını bekle ---
    track_deadline = time.time() + _TRACK_TIMEOUT
    while time.time() < track_deadline:
        still_alive = {pid for pid in game_pids if psutil.pid_exists(pid)}
        if not still_alive:
            current_pids = get_pids_by_exe(exe_path, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
            extra_pids = current_pids if session_id else current_pids - baseline
            if not extra_pids:
                end_time = datetime.datetime.now()
                logger.info(f"[Tracker] İşlem kapandı. ({end_time})")
                return start_time, end_time
            game_pids = extra_pids
        else:
            game_pids = still_alive
        time.sleep(poll_interval)

    # Zaman aşımı — 12 saati aşan oturumları geçerli say
    end_time = datetime.datetime.now()
    logger.warning("[Tracker] Maksimum izleme süresi aşıldı, oturum sonlandırılıyor.")
    return start_time, end_time

