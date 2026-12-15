# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Log Görüntüleme Sunum Modülü.

Oturum (`esgo_session.log`), oyun ve crash loglarını bilinen tüm dizinlerde
bulup listeler, kuyruk gösterir ve eski logları temizler. Log üretimi bu
dosyada yapılmaz; yalnızca sunum ve güvenli silme sorumluluğu vardır.
"""

import os
import time
from pathlib import Path
from typing import List, Tuple

from esgo.core import logger
from esgo.core.cli_utils import get_number_or_q
from esgo.core.xdg import esgo_log_dir
from esgo.core.i18n import _t

_MAX_LISTED: int = 20
_MAX_AGE_DAYS: int = 30


def _candidate_log_dirs() -> List[str]:
    """
    Taranacak log dizinlerini öncelik sırasıyla döndürür.

    XDG oturum dizini, indirilen oyun log dizini ve geriye uyumluluk için
    eski `repo/.logs` / `dist/.logs` konumları dahildir. Yalnızca mevcut
    dizinler döner.

    Returns:
        List[str]: Mevcut log dizin yolları.
    """
    dirs: List[str] = [str(esgo_log_dir())]
    try:
        from esgo.core.config import load_config

        download_path: str = load_config().download_path or ""
        if download_path:
            dirs.append(str(Path(download_path) / ".logs"))
    except (OSError, ValueError) as e:
        logger.debug(f"Log dizini icin config okunamadi: {e}")
    try:
        import sys

        if getattr(sys, "frozen", False):
            dirs.append(str(Path(sys.executable).parent / ".logs"))
        else:
            dirs.append(str(Path(__file__).resolve().parents[2] / ".logs"))
    except (OSError, ValueError) as e:
        logger.debug(f"Legacy log dizini cozulemeedi: {e}")
    seen: List[str] = []
    for d in dirs:
        if d not in seen and os.path.isdir(d):
            seen.append(d)
    return seen


def _iter_log_files() -> List[Tuple[float, str, int]]:
    """
    Bilinen dizinlerdeki log dosyalarını yeniye göre sıralı listeler.

    Returns:
        List[Tuple[float, str, int]]: (mtime, yol, bayt) kayıtları, yeni önce.
    """
    found: List[Tuple[float, str, int]] = []
    for d in _candidate_log_dirs():
        try:
            entries = os.listdir(d)
        except OSError as e:
            logger.debug(f"Log dizini listelenemedi ({d}): {e}")
            continue
        for name in entries:
            if not name.endswith(".log"):
                continue
            full: str = str(Path(d) / name)
            try:
                found.append((os.path.getmtime(full), full, os.path.getsize(full)))
            except OSError:
                continue
    found.sort(key=lambda r: r[0], reverse=True)
    return found[:100]


def _tail_lines(path: str, count: int = 40) -> List[str]:
    """
    Log dosyasının son satırlarını okur.

    Args:
        path (str): Log dosya yolu.
        count (int, optional): Satır sayısı. Varsayılan: 40.

    Returns:
        List[str]: Son satırlar (kısa dosyalarda tamamı).
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines: List[str] = f.readlines()
    except OSError as e:
        logger.warning(f"Log okunamadi ({path}): {e}")
        return [f"[HATA] Log okunamadı: {e}"]
    return [line.rstrip("\n") for line in lines[-count:]]


def _clear_old_logs() -> int:
    """
    Yaş sınırını aşan log dosyalarını bilinen dizinlerden siler.

    Returns:
        int: Silinen dosya sayısı.
    """
    cutoff: float = time.time() - _MAX_AGE_DAYS * 86400
    removed: int = 0
    for _mtime, path, _size in _iter_log_files():
        try:
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
                removed += 1
        except OSError as e:
            logger.warning(f"Eski log silinemedi ({path}): {e}")
    logger.info(f"Eski log temizligi: {removed} dosya.")
    return removed


def menu_logs() -> None:
    """
    Log görüntüleme ana menüsünü çalıştırır.

    Kayıtları yeniye göre listeler; seçimde kuyruk gösterir, `c` ile
    30 günden eski logları temizler.

    Returns:
        None: Kullanıcı geri dönene kadar döngüde kalır.
    """
    while True:
        files = _iter_log_files()
        print(f"\n=== {_t('logs_title')} ===")
        if not files:
            print(_t('logs_empty'))
        else:
            for i, (_mtime, path, size) in enumerate(files[:_MAX_LISTED], 1):
                kb: float = size / 1024.0
                print(f"{i:<3} | {kb:>8.1f} KB | {Path(path).name}")
            if len(files) > _MAX_LISTED:
                print(f"... +{len(files) - _MAX_LISTED}")
        print(f"c) {_t('logs_clear')}")
        print(f"q) {_t('menu_back')}")

        ans: str = get_number_or_q(f"\n{_t('choice')}: ").strip().lower()
        if ans == 'q':
            break
        if ans == 'c':
            removed = _clear_old_logs()
            print(f"[{_t('info')}] {_t('logs_cleared').format(count=removed)}")
            continue
        if ans.isdigit() and 1 <= int(ans) <= min(len(files), _MAX_LISTED):
            _mtime, path, _size = files[int(ans) - 1]
            print(f"\n--- {Path(path).name} ---")
            for line in _tail_lines(path):
                print(line)
            try:
                input(f"\n{_t('press_enter_continue')}")
            except (KeyboardInterrupt, EOFError):
                # Kullanıcı beklemeden menüye döner; bu bir hata değil, çıkış seçimidir.
                pass
        else:
            print(f"[{_t('error')}] {_t('error_invalid_choice')}")
