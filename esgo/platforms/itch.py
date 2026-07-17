import subprocess
import os
from esgo.platforms.base import BasePlatform
from esgo.core.tool_manager import get_tool_path
from esgo.core.cli_utils import get_single_char
from esgo.core.i18n import _t

class ItchPlatform(BasePlatform):
    def __init__(self):
        self.bin_path = get_tool_path("butler")
        
    def is_authenticated(self) -> bool:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return False
        try:
            res = subprocess.run([self.bin_path, "login"], input="n\n", capture_output=True, text=True, timeout=10)
            combined = res.stdout + res.stderr
            return "Already logged in" in combined or "valid" in combined
        except Exception:
            return False

    def login(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print(f"\n--- Itch.io (Butler) {_t('btn_login')} ---")
        subprocess.run([self.bin_path, "login"])

    def logout(self) -> None:
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        subprocess.run([self.bin_path, "logout"])
        print(f"\n[{_t('info')}] {_t('logout_success')}")

    def get_games(self) -> list[dict]:
        from esgo.core.config import load_config
        config = load_config()
        api_key = getattr(config, 'itch_api_key', '')
        manual_requested = not bool(api_key)

        if api_key:
            print(f"\n[{_t('info')}] {_t('itch_api_detected')}")
            import urllib.request
            import json
            try:
                api_base = f"https://itch.io/api/1/{api_key}"
                req = urllib.request.Request(f"{api_base}/my-collections")
                res = urllib.request.urlopen(req, timeout=10)
                data = json.loads(res.read().decode('utf-8'))
                collections = data.get("collections", [])
                
                if not collections:
                    print(f"[{_t('warning')}] {_t('itch_no_collections')}")
                    manual_requested = True
                else:
                    print(f"\n--- {_t('itch_collections_title')} ---")
                    collection_choices = {}
                    for idx, c in enumerate(collections):
                        display_idx = idx + 1
                        if display_idx >= 2:
                            display_idx += 1
                        collection_choices[str(display_idx)] = idx
                        print(f"{display_idx}) {c.get('title', _t('itch_collection_default'))} ({c.get('games_count', 0)} {_t('platform_games_count')})")
                    print(f"2) {_t('itch_manual_url')}")
                    print(f"q) {_t('menu_back')}")
                    
                    c_choice = get_single_char("\nKoleksiyon seçin: ").strip().lower()
                    if c_choice == 'q':
                        return []
                    if c_choice == '2':
                        manual_requested = True
                    elif c_choice in collection_choices:
                        try:
                            c_idx = collection_choices[c_choice]
                            if 0 <= c_idx < len(collections):
                                col_id = collections[c_idx]["id"]
                                print(_t('itch_fetching_collection').format(title=collections[c_idx]['title']))
                                req_g = urllib.request.Request(f"{api_base}/collection/{col_id}/games")
                                res_g = urllib.request.urlopen(req_g, timeout=10)
                                data_g = json.loads(res_g.read().decode('utf-8'))
                                
                                # API yanıtında 'collection_games' veya 'games' olabilir
                                games_list = data_g.get("collection_games", data_g.get("games", []))
                                
                                result = []
                                for g_info in games_list:
                                    # collection_games formatı: {"game": {...}} veya doğrudan oyun nesnesi
                                    g = g_info.get("game", g_info) if isinstance(g_info, dict) else {}
                                    if not g: continue
                                    url = g.get("url", "")
                                    title = g.get("title", _t('itch_unknown_game'))
                                    # URL'den app_name çıkarma (https://user.itch.io/game -> user/game)
                                    import re
                                    m = re.search(r'//([^.]+)\.itch\.io/([^/]+)', url)
                                    app_name = f"{m.group(1)}/{m.group(2)}" if m else url
                                    result.append({"app_name": app_name, "title": title})
                                
                                if result:
                                    return result
                                else:
                                    print(f"[{_t('warning')}] {_t('itch_empty_collection')}")
                        except ValueError:
                            pass
                    else:
                        print(f"[{_t('error')}] {_t('error_invalid_choice')}")
                        return []
            except Exception as e:
                print(f"[{_t('error')}] {_t('itch_api_error').format(error=e)}")
                print(_t('itch_api_key_hint'))
                manual_requested = True

        if api_key and not manual_requested:
            return []

        print(f"\n[{_t('info')}] {_t('itch_url_info')}")
        print(f"        {_t('itch_url_example')}")
        
        while True:
            target = input(f"\n{_t('itch_url_prompt')}: ").strip()
            if target.lower() == 'q':
                return []
            if target:
                app_name = target
                if "itch.io" in target:
                    import re
                    m = re.search(r'//([^.]+)\.itch\.io/([^/]+)', target)
                    if m:
                        app_name = f"{m.group(1)}/{m.group(2)}"
                    else:
                        print(f"[{_t('error')}] {_t('itch_invalid_url')}")
                        continue
                elif '/' not in target:
                    print(f"[{_t('error')}] {_t('itch_url_format_error')}")
                    continue
                
                title = app_name.split('/')[-1].replace('-', ' ').title()
                return [{"app_name": app_name, "title": title}]

    def get_installed_games(self) -> list[dict]:
        return []

    def install_game(self, app_name: str, install_path: str, title: str = ""):
        if not self.bin_path: print(f"[{_t('error')}] {_t('tool_missing_update')}"); return
        print("\n" + _t('itch_download_started').format(title=title or app_name))
        cmd = [self.bin_path, "fetch", app_name]

        safe_name = app_name.split('/')[-1] if '/' in app_name else "itch_game"
        full_path = os.path.join(install_path, safe_name) if install_path else ""
        if full_path:
            cmd.append(full_path)

        def _auto_import(task):
            from esgo.core.library import load_games, save_games
            from esgo.models.game_model import GameEntry
            games = load_games()
            disp_title = title or app_name
            if any(g.name == disp_title for g in games):
                return
            target_dir = full_path or install_path or ""
            exe = ""
            if target_dir and os.path.isdir(target_dir):
                for root, _, files in os.walk(target_dir):
                    for f in files:
                        if f.endswith(".exe") and f.lower() not in ("unins000.exe", "uninstaller.exe", "setup.exe"):
                            exe = os.path.join(root, f)
                            break
                    if exe:
                        break
            if not exe:
                print(f"[{_t('warning')}] {_t('itch_exe_missing').format(path=target_dir)}")
                return
            new_game = GameEntry(
                name=disp_title,
                exe_path=exe,
                source="itch",
                platform_id=app_name,
            )
            games.append(new_game)
            save_games(games)
            print(f"[{_t('success')}] {_t('auto_added_game').format(name=new_game.name)}")

        from esgo.core.download_manager import DownloadManager
        DownloadManager().add_download(title or app_name, "Itch.io", cmd, post_install=_auto_import)
