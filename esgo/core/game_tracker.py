import os
import json
import datetime
import psutil
from esgo.core import logger
from esgo.core.file_utils import safe_json_save

ACTIVE_DIR = os.path.expanduser("~/.config/esgo/active")


def _path(safe_name: str) -> str:
    return os.path.join(ACTIVE_DIR, f"{safe_name}.pid.json")


def write_pid_file(name: str, safe_name: str, exe: str, prefix: str, sid: int):
    os.makedirs(ACTIVE_DIR, exist_ok=True)
    data = {
        "name": name,
        "exe": exe,
        "prefix": prefix,
        "sid": sid,
        "launcher_pid": os.getpid(),
        "started_at": datetime.datetime.now().isoformat(),
    }
    safe_json_save(_path(safe_name), data, indent=2)


def remove_pid_file(safe_name: str):
    path = _path(safe_name)
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError as e:
        logger.warning(f"PID dosyasi silinemedi: {path} — {e}")


def list_active_games() -> list[dict]:
    games = []
    if not os.path.isdir(ACTIVE_DIR):
        return games
    for fname in os.listdir(ACTIVE_DIR):
        if not fname.endswith(".pid.json"):
            continue
        fpath = os.path.join(ACTIVE_DIR, fname)
        try:
            with open(fpath) as f:
                data = json.load(f)
            data["pid_file"] = fpath
            launcher_pid = data.get("launcher_pid", 0)
            data["orphan"] = launcher_pid > 0 and not psutil.pid_exists(launcher_pid)

            sid = data.get("sid", 0)
            data["alive"] = _sid_has_processes(sid) if sid else False

            games.append(data)
        except Exception:
            pass
    return games


def _sid_has_processes(sid: int) -> bool:
    for proc in psutil.process_iter(["pid", "status"]):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            if os.getsid(proc.pid) == sid:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            pass
    return False


def kill_game_by_pid_file(fpath: str) -> int:
    try:
        with open(fpath) as f:
            data = json.load(f)
    except Exception:
        return 0

    sid = data.get("sid", 0)
    exe = data.get("exe", "")
    prefix = data.get("prefix", "")
    killed = 0

    killed_pids = set()

    if sid:
        for proc in psutil.process_iter(["pid", "status"]):
            try:
                if proc.status() == psutil.STATUS_ZOMBIE:
                    continue
                if os.getsid(proc.pid) == sid:
                    proc.kill()
                    killed_pids.add(proc.pid)
                    killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                pass

    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.pid in killed_pids:
                continue
            if not psutil.pid_exists(proc.pid):
                continue
            cmdline = " ".join(proc.cmdline() or []).lower()
            pname = (proc.info.get("name") or "").lower()

            if exe and exe.lower() in cmdline:
                proc.kill()
                killed += 1
                continue
            if prefix and prefix.lower() in cmdline:
                proc.kill()
                killed += 1
                continue
            if pname in ("wine", "wine64", "wineserver") and prefix:
                try:
                    penv = proc.environ() or {}
                    wp = penv.get("WINEPREFIX") or penv.get("STEAM_COMPAT_DATA_PATH")
                    if wp and os.path.abspath(wp).lower() == os.path.abspath(prefix).lower():
                        proc.kill()
                        killed += 1
                except (psutil.AccessDenied, psutil.ZombieProcess, OSError):
                    pass
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    try:
        os.remove(fpath)
    except OSError:
        pass

    return killed
