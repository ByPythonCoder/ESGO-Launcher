# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Itch.io Platform Entegrasyonu Modülü.

`butler` CLI aracı ve Itch.io REST API anahtarı (`itch_api_key`) üzerinden
koleksiyonları ve oyun URL'lerini sorgulama, indirme ve kütüphaneye otomatik ekleme işlemlerini yürütür.
"""

import json
import os
from pathlib import Path
import re
import urllib.request
from typing import List, Optional

from esgo.core import logger
from esgo.core.cli_utils import get_single_char
from esgo.core.config import load_config
from esgo.core.i18n import _t
from esgo.core.process_runner import run_capture, run_inherit
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform


class ItchPlatform(BasePlatform):
    """
    Butler CLI ve Itch.io REST API aracılığıyla Itch.io oyunlarını yöneten adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        ItchPlatform örneğini başlatır ve butler aracının dosya yolunu belirler.
        """
        self.bin_path: str = get_tool_path("butler")

    def is_authenticated(self) -> bool:
        """
        Butler CLI ile Itch.io oturumunun geçerli olup olmadığını doğrular.

        Returns:
            bool: Oturum açıksa True, aksi halde False.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return False
        try:
            res = run_capture([self.bin_path, "login"], timeout=10, input_text="n\n")
            combined = res.stdout + res.stderr
            return "Already logged in" in combined or "valid" in combined
        except Exception as e:
            logger.debug(f"Itch is_authenticated kontrol hatasi: {e}")
            return False

    def login(self) -> None:
        """
        Butler CLI login arayüzünü interaktif olarak başlatır.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- Itch.io (Butler) {_t('btn_login')} ---")
        try:
            run_inherit([self.bin_path, "login"])
            logger.info("Itch.io login islemi tamamlandi.")
        except Exception as e:
            logger.error(f"Itch login hatasi: {e}")

    def logout(self) -> None:
        """
        Butler oturumunu sonlandırır ve yerel kimlik bilgilerini temizler.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        try:
            run_inherit([self.bin_path, "logout"])
            print(f"\n[{_t('info')}] {_t('logout_success')}")
            logger.info("Itch.io oturumu kapatildi.")
        except Exception as e:
            logger.error(f"Itch logout hatasi: {e}")

    def get_games(self) -> list[dict[str, object]]:
        """
        Itch.io API anahtarı üzerinden kullanıcı koleksiyonlarını veya doğrudan oyun URL'sini sorgular.

        Returns:
            list[dict[str, object]]: Oyunların app_name ve title bilgilerini içeren liste.
        """
        config = load_config()
        api_key: str = getattr(config, "itch_api_key", "")
        manual_requested: bool = not bool(api_key)

        if api_key:
            print(f"\n[{_t('info')}] {_t('itch_api_detected')}")
            try:
                api_base = f"https://itch.io/api/1/{api_key}"
                req = urllib.request.Request(f"{api_base}/my-collections")
                with urllib.request.urlopen(req, timeout=10) as res:
                    data: dict[str, object] = json.loads(res.read().decode("utf-8"))
                collections = data.get("collections", [])

                if not collections:
                    print(f"[{_t('warning')}] {_t('itch_no_collections')}")
                    manual_requested = True
                else:
                    print(f"\n--- {_t('itch_collections_title')} ---")
                    collection_choices: dict[str, int] = {}
                    for idx, c in enumerate(collections):
                        display_idx = idx + 1
                        if display_idx >= 2:
                            display_idx += 1
                        collection_choices[str(display_idx)] = idx
                        print(
                            f"{display_idx}) {c.get('title', _t('itch_collection_default'))} ({c.get('games_count', 0)} {_t('platform_games_count')})"
                        )
                    print(f"2) {_t('itch_manual_url')}")
                    print(f"q) {_t('menu_back')}")

                    c_choice = get_single_char("\nKoleksiyon seçin: ").strip().lower()
                    if c_choice == "q":
                        return []
                    if c_choice == "2":
                        manual_requested = True
                    elif c_choice in collection_choices:
                        try:
                            c_idx = collection_choices[c_choice]
                            if 0 <= c_idx < len(collections):
                                col_id = collections[c_idx]["id"]
                                print(_t("itch_fetching_collection").format(title=collections[c_idx]["title"]))
                                req_g = urllib.request.Request(f"{api_base}/collection/{col_id}/games")
                                with urllib.request.urlopen(req_g, timeout=10) as res_g:
                                    data_g: dict[str, object] = json.loads(res_g.read().decode("utf-8"))

                                games_list = data_g.get("collection_games", data_g.get("games", []))
                                result: list[dict[str, object]] = []
                                for g_info in games_list:
                                    g = g_info.get("game", g_info) if isinstance(g_info, dict) else {}
                                    if not g:
                                        continue
                                    url = g.get("url", "")
                                    title = g.get("title", _t("itch_unknown_game"))
                                    m = re.search(r"//([^.]+)\.itch\.io/([^/]+)", url)
                                    app_name = f"{m.group(1)}/{m.group(2)}" if m else url
                                    result.append({"app_name": app_name, "title": title})

                                if result:
                                    return result
                                print(f"[{_t('warning')}] {_t('itch_empty_collection')}")
                        except (ValueError, KeyError, IndexError) as parse_err:
                            logger.debug(f"Itch koleksiyon ayrıştırma hatası: {parse_err}")
                    else:
                        print(f"[{_t('error')}] {_t('error_invalid_choice')}")
                        return []
            except Exception as e:
                print(f"[{_t('error')}] {_t('itch_api_error').format(error=e)}")
                print(_t("itch_api_key_hint"))
                manual_requested = True

        if api_key and not manual_requested:
            return []

        print(f"\n[{_t('info')}] {_t('itch_url_info')}")
        print(f"        {_t('itch_url_example')}")

        while True:
            target = input(f"\n{_t('itch_url_prompt')}: ").strip()
            if target.lower() == "q":
                return []
            if target:
                app_name = target
                if "itch.io" in target:
                    m = re.search(r"//([^.]+)\.itch\.io/([^/]+)", target)
                    if m:
                        app_name = f"{m.group(1)}/{m.group(2)}"
                    else:
                        print(f"[{_t('error')}] {_t('itch_invalid_url')}")
                        continue
                elif "/" not in target:
                    print(f"[{_t('error')}] {_t('itch_url_format_error')}")
                    continue

                title = app_name.split("/")[-1].replace("-", " ").title()
                return [{"app_name": app_name, "title": title}]

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Itch.io tarafından sisteme kurulu oyunları listeler.

        Returns:
            list[dict[str, object]]: Kurulu oyun listesi.
        """
        return []

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen Itch.io oyununu butler fetch ile indirir ve kütüphaneye otomatik aktarır.

        Args:
            app_name (str): Oyunun Itch.io adresi veya user/game formatı.
            install_path (str): Kurulum yapılacak temel dizin.
            title (str, optional): Oyunun başlığı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("itch_download_started").format(title=title or app_name))

        from esgo.core.download_manager import DownloadManager

        _existing = DownloadManager().find_task_for_app(app_name)
        if _existing is not None:
            print(f"[{_t('info')}] {_t('download_already_queued').format(status=_existing.status)}")
            return
        cmd = [self.bin_path, "fetch", app_name]

        safe_name = app_name.split("/")[-1] if "/" in app_name else "itch_game"
        full_path = str(Path(install_path) / safe_name) if install_path else ""
        if full_path:
            cmd.append(full_path)

        def _auto_import(task: object) -> None:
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
                            exe = str(Path(root) / f)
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

        DownloadManager().add_download(
            title or app_name,
            "Itch.io",
            cmd,
            post_install=_auto_import,
            resume_meta={"platform": "itch", "app_name": app_name, "title": title, "install_path": install_path, "full_path": full_path},
        )

