# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Merkezi Loglama ve İzleme Modülü.

ESGO Launcher genelinde hata ayıklama, bilgi ve uyarı kayıtlarının oturum bazlı
log dosyalarına (`.logs/esgo_session.log`) ve konsola güvenli şekilde yazılmasını sağlar.
"""

import datetime
import logging
import os
import sys
import threading
from pathlib import Path
from types import FrameType
from typing import Callable, Optional

_LOG_DIR_CACHE: Optional[str] = None
_logger = logging.getLogger("ESGO")
_logger.setLevel(logging.DEBUG)
_logger_lock = threading.Lock()
_SESSION_STARTED: bool = False


def _get_log_dir() -> str:
    """
    Log dosyalarının depolanacağı dizin yolunu belirler ve önbellekler.

    Öncelikli olarak projenin `.logs` dizinini dener; yazma yetkisi yoksa
    veya PyInstaller dondurulmuş (frozen) modundaysa `~/.config/esgo/logs` dizinini kullanır.

    Returns:
        str: Log dizininin mutlak dosya yolu.
    """
    global _LOG_DIR_CACHE
    if _LOG_DIR_CACHE:
        return _LOG_DIR_CACHE

    if getattr(sys, "frozen", False):
        base_dir = str(Path(sys.executable).parent)
    else:
        base_dir = str(Path(__file__).resolve().parents[2])

    log_dir = str(Path(base_dir) / ".logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
        test_file = str(Path(log_dir) / ".write_test")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("")
        os.remove(test_file)
        _LOG_DIR_CACHE = log_dir
        return log_dir
    except (OSError, IOError):
        fallback = str(Path.home() / ".config" / "esgo" / "logs")
        _LOG_DIR_CACHE = fallback
        return fallback


def _profile_trace(frame: FrameType, event: str, arg: object) -> Optional[Callable[[FrameType, str, object], object]]:
    """
    ESGO ve CLI modülleri içindeki fonksiyon çağrılarını ve dönüşlerini yakalar.

    Hassas anahtar kelimeleri (şifre, token, lisans vb.) maskeleyerek güvenli bir
    şekilde log dosyasına kaydeder. `ESGO_TRACE=1` ortam değişkeniyle aktif edilir.

    Args:
        frame (FrameType): Çağrının gerçekleştiği Python yığın çerçevesi.
        event (str): Olay tipi ('call', 'return', 'exception' vb.).
        arg (object): Olayla ilişkili dönüş değeri veya argüman.

    Returns:
        Optional[Callable]: Profil izleme fonksiyonunun kendisi.
    """
    sensitive_keys = {"pass", "pwd", "token", "secret", "auth", "key", "license"}

    if event == "call":
        module_name = frame.f_globals.get("__name__") or ""
        if module_name.startswith("esgo") or module_name.startswith("cli"):
            func_name = frame.f_code.co_name
            if not func_name.startswith("<"):
                safe_locals: dict[str, str] = {}
                for k, v in frame.f_locals.items():
                    if k.startswith("__"):
                        continue
                    if any(sk in k.lower() for sk in sensitive_keys):
                        safe_locals[k] = "[GİZLENDİ]"
                    else:
                        val_repr = repr(v)
                        if len(val_repr) > 100:
                            val_repr = val_repr[:100] + "..."
                        safe_locals[k] = val_repr
                _logger.debug(f"[CALL] {module_name}.{func_name}() | {safe_locals}")
    elif event == "return":
        module_name = frame.f_globals.get("__name__") or ""
        if module_name.startswith("esgo") or module_name.startswith("cli"):
            func_name = frame.f_code.co_name
            if not func_name.startswith("<"):
                str_arg = repr(arg)
                if len(str_arg) > 150:
                    str_arg = str_arg[:150] + "..."
                _logger.debug(f"[RET]  {module_name}.{func_name}() -> {str_arg}")
    return _profile_trace


def setup_logger() -> logging.Logger:
    """
    Merkezi logger nesnesini yapılandırır ve dosya/konsol işleyicilerini (handlers) ekler.

    İşlem thread-safe'tir ve birden fazla çağrıldığında aynı logger nesnesini güvenle döndürür.

    Returns:
        logging.Logger: Yapılandırılmış 'ESGO' logger nesnesi.
    """
    global _SESSION_STARTED
    if getattr(_logger, "_is_setup", False):
        return _logger

    with _logger_lock:
        if getattr(_logger, "_is_setup", False):
            return _logger

        log_dir = _get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        log_file = str(Path(log_dir) / "esgo_session.log")

        fh = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        fh.setLevel(logging.DEBUG)

        ch = logging.StreamHandler()
        ch.setLevel(logging.WARNING)

        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        fh.setFormatter(formatter)
        ch.setFormatter(formatter)

        _logger.addHandler(fh)
        _logger.addHandler(ch)
        _logger._is_setup = True  # type: ignore[attr-defined]

        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _logger.info(f"{'='*60}")
        _logger.info(f"ESGO oturumu basladi [{ts}]")
        _logger.info(f"PID: {os.getpid()}  Log dosyasi: {log_file}")
        _logger.info(f"{'='*60}")
        _SESSION_STARTED = True

    if os.environ.get("ESGO_TRACE") == "1":
        print("[UYARI] ESGO_TRACE=1 etkin! Tüm fonksiyon çağrıları loglanacak. Performans düşebilir.")
        sys.setprofile(_profile_trace)

    return _logger


def info(msg: str) -> None:
    """
    Bilgi seviyesinde log kaydı yazar.

    Args:
        msg (str): Kaydedilecek bilgi mesajı.
    """
    setup_logger().info(msg)


def warning(msg: str) -> None:
    """
    Uyarı seviyesinde log kaydı yazar.

    Args:
        msg (str): Kaydedilecek uyarı mesajı.
    """
    setup_logger().warning(msg)


def error(msg: str) -> None:
    """
    Hata seviyesinde log kaydı yazar.

    Args:
        msg (str): Kaydedilecek hata mesajı.
    """
    setup_logger().error(msg)


def debug(msg: str) -> None:
    """
    Hata ayıklama (debug) seviyesinde log kaydı yazar.

    Args:
        msg (str): Kaydedilecek hata ayıklama mesajı.
    """
    setup_logger().debug(msg)

