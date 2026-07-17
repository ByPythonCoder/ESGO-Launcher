import json
import os
import re
import configparser
import subprocess
from esgo.platforms.base import BasePlatform
from esgo.core.tool_manager import get_tool_path
from esgo.core import logger
from esgo.core.i18n import _t

class EpicPlatform(BasePlatform):
    def __init__(self):
        self.bin_path = get_tool_path("legendary")
        
    def is_authenticated(self) -> bool:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return False
        try:
            res = subprocess.run([self.bin_path, "status"], capture_output=True, text=True, timeout=10)
            if "<not logged in>" in res.stdout:
                return False
            return "Epic account:" in res.stdout or "Logged in as" in res.stdout or "Account:" in res.stdout
        except Exception:
            return False

    def login(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print(f"\n--- {_t('epic_login_title')} ---")
        print(_t('epic_login_hint'))
        subprocess.run([self.bin_path, "auth"])

    def logout(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print(f"\n--- {_t('epic_logout_title')} ---")
        subprocess.run([self.bin_path, "auth", "--delete"])
        print(_t('logout_success'))

    def get_games(self) -> list[dict]:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return []
        print(_t('epic_fetching_library'))
        try:
            res = subprocess.run([self.bin_path, "list", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r'\[.*\]', res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                # standardize output
                return [{"app_name": g.get("app_name"), "title": g.get("title") or g.get("app_title")} for g in data]
        except Exception as e:
            logger.error(f"Epic listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict]:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return []
        try:
            res = subprocess.run([self.bin_path, "list-installed", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r'\[.*\]', res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                
                # Legendary config.ini okuması (Varsa Wine Prefix ve Executable çekme)
                config_path = os.path.expanduser("~/.config/legendary/config.ini")
                leg_conf = configparser.ConfigParser()
                if os.path.exists(config_path):
                    try: leg_conf.read(config_path)
                    except Exception: pass
                
                games = []
                for g in data:
                    app_name = g.get("app_name")
                    game_dict = {
                        "app_name": app_name, 
                        "title": g.get("title") or g.get("app_title"), 
                        "exe": g.get("executable"), 
                        "path": g.get("install_path"),
                        "prefix": "",
                        "wine": ""
                    }
                    if app_name in leg_conf:
                        if 'wine_prefix' in leg_conf[app_name]:
                            game_dict['prefix'] = leg_conf[app_name]['wine_prefix']
                        if 'wine_executable' in leg_conf[app_name]:
                            game_dict['wine'] = leg_conf[app_name]['wine_executable']
                    games.append(game_dict)
                return games
        except Exception as e:
            logger.error(f"Epic kurulu oyun listesi alinamadi: {e}")
        return []

    def install_game(self, app_name: str, install_path: str, title: str = ""):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        lock_path = os.path.expanduser("~/.config/legendary/installed.json.lock")
        if os.path.exists(lock_path):
            print(f"[{_t('error')}] {_t('epic_lock_exists')}")
            print(f"       {_t('epic_lock_file')}: {lock_path}")
            print(f"       {_t('epic_lock_hint')}")
            return

        print("\n" + _t('epic_download_started').format(title=title or app_name))
        cmd = [self.bin_path, "install", app_name, "-y"]
        if install_path:
            cmd.extend(["--base-path", install_path])

        def verify_install():
            installed_games = self.get_installed_games()
            return any(g.get("app_name") == app_name for g in installed_games)
            
        from esgo.core.download_manager import DownloadManager
        DownloadManager().add_download(
            title or app_name,
            "Epic Games",
            cmd,
            post_check=verify_install,
        )

    def uninstall_game(self, app_name: str):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print("\n" + _t('epic_uninstalling').format(app_name=app_name))
        subprocess.run([self.bin_path, "uninstall", app_name, "-y"], timeout=30)

    def verify_game(self, app_name: str):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print("\n" + _t('epic_verifying').format(app_name=app_name))
        cmd = [self.bin_path, "verify", app_name, "-y"]
        from esgo.core.download_manager import DownloadManager
        # Doğrulama işlemi de bir indirme/tarama görevi gibi izlenebilir
        DownloadManager().add_download(app_name + f" ({_t('verify_suffix')})", "Epic Games", cmd)
