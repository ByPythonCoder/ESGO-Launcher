import psutil
import os
import time
import datetime
from esgo.core import logger

# Oyun başlatılmadan önce bekleme süresi (sn)
_DETECT_TIMEOUT = 60
# Oyun kapandıktan sonraki maximum izleme süresi (sn) — sonsuz döngü önlemi
_TRACK_TIMEOUT = 12 * 3600  # 12 saat

# Hızlı eşleştirme için bilinen Wine/Proton süreç adları
_WINE_PROCESS_NAMES = frozenset({
    'wine', 'wine64', 'wineserver', 'winedbg',
    'winedevice.exe', 'plugplay.exe', 'services.exe',
})

# Cmdline taramasını atlamak için sistem/kabuk süreç adları
_SKIP_CMDLINE_NAMES = frozenset({
    'systemd', 'dbus-daemon', 'kthreadd', 'python', 'python3',
    'bash', 'zsh', 'sh', 'init', 'kernel', 'kworker',
})


def _get_session_pids(session_id: int | None) -> set:
    if not session_id:
        return set()

    pids = set()
    for proc in psutil.process_iter(['pid', 'status']):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            if os.getsid(proc.pid) == session_id:
                pids.add(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, ProcessLookupError, PermissionError, OSError):
            continue
    return pids


def _has_context(proc, cwd: str = "", prefix_path: str = "") -> bool:
    try:
        cmdline = " ".join(proc.cmdline() or []).lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        cmdline = ""

    cwd_clean = os.path.abspath(cwd).lower() if cwd else ""
    prefix_clean = os.path.abspath(prefix_path).lower() if prefix_path else ""
    return bool((cwd_clean and cwd_clean in cmdline) or (prefix_clean and prefix_clean in cmdline))


def get_pids_by_exe(exe_path: str, session_id: int | None = None, cwd: str = "", prefix_path: str = "") -> set:
    """Belirtilen EXE yoluna sahip tüm süreçlerin PID'lerini döndürür."""
    session_pids = _get_session_pids(session_id)
    if not exe_path:
        return session_pids

    exe_name = os.path.basename(exe_path.strip()).lower()
    exe_dir = os.path.dirname(os.path.abspath(exe_path)) if exe_path else ""
    cwd = cwd or exe_dir
    pids = set()
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            p_info = proc.info
            p_name = (p_info.get('name') or '').lower()
            p_pid = p_info.get('pid')

            if session_pids and p_pid in session_pids:
                pids.add(p_pid)
                continue

            # 1. İsim tam eşleşmesi (en ucuz kontrol — önce yap)
            if exe_name == p_name:
                pids.add(p_info['pid'])
                continue

            if p_name in _WINE_PROCESS_NAMES:
                if _has_context(proc, cwd=cwd, prefix_path=prefix_path):
                    pids.add(p_info['pid'])
                continue

            # 2. Sistem/kabuk süreçlerini atla
            if p_name in _SKIP_CMDLINE_NAMES:
                continue

            # 3. Sadece gerekirse cmdline'a bak (pahalı, aday süreçlerde)
            try:
                cmdline = proc.cmdline() or []
                if cmdline and exe_name in ' '.join(cmdline).lower():
                    pids.add(p_info['pid'])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return pids



def track_process(exe_path: str, poll_interval: int = 2, session_id: int | None = None, cwd: str = "", prefix_path: str = ""):
    """Oyun sürecini izler ve başlangıç/bitiş zamanlarını döndürür."""
    start_time = None
    baseline = get_pids_by_exe(exe_path, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
    detect_deadline = time.time() + _DETECT_TIMEOUT

    logger.info(f"[Tracker] İzleme başladı (Baseline: {len(baseline)}): {exe_path or 'session'}")

    # --- Oyunun başlamasını bekle ---
    game_pids: set = set()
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
    # Başlangıçta görülen oyun PID'leri referans alınır;
    # baseline PID'leri zaman içinde kaybolsa bile döngü bitmez.
    track_deadline = time.time() + _TRACK_TIMEOUT
    while time.time() < track_deadline:
        # Sadece bilinen oyun PID'lerinin durumunu kontrol et (son derece hızlı)
        still_alive = {pid for pid in game_pids if psutil.pid_exists(pid)}
        if not still_alive:
            # Yeni başlayan oyun süreçleri de kontrol et (respawn senaryosu)
            current_pids = get_pids_by_exe(exe_path, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
            extra_pids = current_pids if session_id else current_pids - baseline
            if not extra_pids:
                end_time = datetime.datetime.now()
                logger.info(f"[Tracker] İşlem kapandı. ({end_time})")
                return start_time, end_time
            else:
                game_pids = extra_pids  # yeni PID kümesini takip et
        else:
            game_pids = still_alive
        time.sleep(poll_interval)

    # Zaman aşımı — 12 saati aşan oturumları geçerli say
    end_time = datetime.datetime.now()
    logger.warning("[Tracker] Maksimum izleme süresi aşıldı, oturum sonlandırılıyor.")
    return start_time, end_time
