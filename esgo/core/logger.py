import logging
import os
import datetime
import sys
import threading

_LOG_DIR_CACHE = None

def _get_log_dir() -> str:
    """config.get_log_dir() ile aynı mantık — logger.py bağımsız çalışabilmeli."""
    global _LOG_DIR_CACHE
    if _LOG_DIR_CACHE:
        return _LOG_DIR_CACHE

    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    log_dir = os.path.join(base_dir, ".logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
        test_file = os.path.join(log_dir, ".write_test")
        with open(test_file, "w") as f:
            f.write("")
        os.remove(test_file)
        _LOG_DIR_CACHE = log_dir
        return log_dir
    except (OSError, IOError):
        fallback = os.path.join(os.path.expanduser("~/.config/esgo"), "logs")
        _LOG_DIR_CACHE = fallback
        return fallback

_logger = logging.getLogger("ESGO")
_logger.setLevel(logging.DEBUG)
_logger_lock = threading.Lock()

_SESSION_STARTED = False

def _profile_trace(frame, event, arg):
    """
    Tüm CLI ve ESGO içi fonksiyonları yakalayarak (profiling),
    hangi kodun çalıştığını ve ne döndürdüğünü günlüğe kaydeder.
    Hassas verileri (şifre, token vb.) filtreler.
    """
    SENSITIVE_KEYS = {'pass', 'pwd', 'token', 'secret', 'auth', 'key', 'license'}

    if event == 'call':
        module_name = frame.f_globals.get('__name__') or ''
        if module_name.startswith('esgo') or module_name.startswith('cli'):
            func_name = frame.f_code.co_name
            if not func_name.startswith('<'):
                safe_locals = {}
                for k, v in frame.f_locals.items():
                    if k.startswith('__'): continue
                    is_sensitive = any(sk in k.lower() for sk in SENSITIVE_KEYS)
                    if is_sensitive:
                        safe_locals[k] = "[GİZLENDİ]"
                    else:
                        val_repr = repr(v)
                        if len(val_repr) > 100:
                            val_repr = val_repr[:100] + "..."
                        safe_locals[k] = val_repr
                _logger.debug(f"[CALL] {module_name}.{func_name}() | {safe_locals}")
    elif event == 'return':
        module_name = frame.f_globals.get('__name__') or ''
        if module_name.startswith('esgo') or module_name.startswith('cli'):
            func_name = frame.f_code.co_name
            if not func_name.startswith('<'):
                str_arg = repr(arg)
                if len(str_arg) > 150: str_arg = str_arg[:150] + "..."
                _logger.debug(f"[RET]  {module_name}.{func_name}() -> {str_arg}")
    return _profile_trace

def setup_logger():
    """Logger'ı başlatır. Thread-safe. Tekrar çağrılırsa erken döner."""
    global _SESSION_STARTED
    if getattr(_logger, '_is_setup', False):
        return _logger

    with _logger_lock:
        if getattr(_logger, '_is_setup', False):
            return _logger

        log_dir = _get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, "esgo_session.log")

        fh = logging.FileHandler(log_file, mode='a', encoding='utf-8')
        fh.setLevel(logging.DEBUG)

        ch = logging.StreamHandler()
        ch.setLevel(logging.WARNING)

        formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s - %(message)s',
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        fh.setFormatter(formatter)
        ch.setFormatter(formatter)

        _logger.addHandler(fh)
        _logger.addHandler(ch)
        _logger._is_setup = True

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

def info(msg):
    setup_logger().info(msg)

def warning(msg):
    setup_logger().warning(msg)

def error(msg):
    setup_logger().error(msg)

def debug(msg):
    setup_logger().debug(msg)
