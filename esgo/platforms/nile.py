import json
import subprocess
from esgo.platforms.base import BasePlatform
from esgo.core.tool_manager import get_tool_path
from esgo.core import logger
from esgo.core.i18n import _t

class NilePlatform(BasePlatform):
    def __init__(self):
        self.bin_path = get_tool_path("nile")
        
    def is_authenticated(self) -> bool:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return False
        try:
            res = subprocess.run([self.bin_path, "auth", "--status"], capture_output=True, text=True, timeout=10)
            return "true" in res.stdout.lower() and "loggedin" in res.stdout.lower()
        except Exception:
            return False

    def login(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print(f"\n--- {_t('nile_login_title')} ---")
        print(_t('nile_login_hint'))
        subprocess.run([self.bin_path, "auth", "--login"])
        print(_t('nile_login_done'))

    def logout(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print(f"\n--- {_t('nile_logout_title')} ---")
        subprocess.run([self.bin_path, "auth", "--logout"])
        print(_t('logout_success'))

    def get_games(self) -> list[dict]:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return []
        print(f"\n{_t('nile_fetching_library')}")
        try:
            res = subprocess.run([self.bin_path, "library", "list", "--json"], capture_output=True, text=True, timeout=30)
            data = json.loads(res.stdout.strip())
            return [{"app_name": str(g.get("id")), "title": g.get("title")} for g in data if g.get("id")]
        except Exception as e:
            logger.error(f"Amazon listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict]:
        return []

    def install_game(self, app_name: str, install_path: str, title: str = ""):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print("\n" + _t('nile_download_started').format(title=title or app_name))
        cmd = [self.bin_path, "install", app_name]
        if install_path:
            cmd.extend(["--base-path", install_path])
            
        from esgo.core.download_manager import DownloadManager
        DownloadManager().add_download(title or app_name, "Amazon Games", cmd)

    def uninstall_game(self, app_name: str):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print("\n" + _t('nile_uninstalling').format(app_name=app_name))
        subprocess.run([self.bin_path, "uninstall", app_name], timeout=30)
