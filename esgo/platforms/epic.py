# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Epic Games Platform Entegrasyonu Modülü.

`legendary` CLI aracını kullanarak Epic Games kütüphanesine bağlanma, oturum açma/kapatma,
oyunları listeleme, indirme, dosya doğrulama ve kurulu oyunları tespit etme işlemlerini yürütür.
"""

import configparser
import json
import os
import re
import subprocess
from typing import List, Optional

from esgo.core import logger
from esgo.core.i18n import _t
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform


class EpicPlatform(BasePlatform):
    """
    Legendary CLI aracı üzerinden Epic Games platformunu yöneten adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        EpicPlatform örneğini başlatır ve legendary aracının dosya yolunu çözümler.
        """
        self.bin_path: str = get_tool_path("legendary")

    def is_authenticated(self) -> bool:
        """
        Kullanıcının Epic Games hesabında oturum açmış olup olmadığını kontrol eder.

        Returns:
            bool: Giriş yapılmışsa True, aksi halde False.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return False
        try:
            res = subprocess.run([self.bin_path, "status"], capture_output=True, text=True, timeout=10)
            if "<not logged in>" in res.stdout:
                return False
            return "Epic account:" in res.stdout or "Logged in as" in res.stdout or "Account:" in res.stdout
        except Exception as e:
            logger.debug(f"Epic auth kontrol hatasi: {e}")
            return False

    def login(self) -> None:
        """
        Epic Games hesabına legendary aracıyla giriş yapar.

        Tarayıcı üzerinden OAuth authorization kodunu ister ve sisteme kaydeder.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('epic_login_title')} ---")
        print(_t("epic_login_hint"))
        try:
            result = subprocess.run([self.bin_path, "auth"])
            if result.returncode != 0:
                print(f"\n[{_t('error')}] Legendary auth işlemi başarısız oldu (hata kodu: {result.returncode}).")
                print("       Alternatif çözüm: Tarayıcıda Epic Games'e giriş yaptıktan sonra,")
                print("       redirect olan sayfadan 'authorizationCode' değerini kopyalayıp")
                print(f"       şu komutu çalıştırın: {self.bin_path} auth --code <KOD>")
        except FileNotFoundError:
            print(f"\n[{_t('error')}] Legendary binary bulunamadı: {self.bin_path}")
            print("       Lütfen 'esgo update-tools legendary' ile aracı yeniden indirin.")
        except Exception as e:
            print(f"\n[{_t('error')}] Legendary auth sırasında beklenmeyen bir hata oluştu: {e}")
            logger.error(f"Legendary auth hatası: {e}")

    def logout(self) -> None:
        """
        Epic Games oturumunu sonlandırır ve yerel kimlik bilgilerini siler.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('epic_logout_title')} ---")
        try:
            subprocess.run([self.bin_path, "auth", "--delete"])
            print(_t("logout_success"))
            logger.info("Epic Games oturumu kapatildi.")
        except Exception as e:
            logger.error(f"Epic logout hatasi: {e}")

    def get_games(self) -> list[dict[str, object]]:
        """
        Epic Games hesabında bulunan tüm oyunların listesini döndürür.

        Returns:
            list[dict[str, object]]: Oyunların app_name ve title bilgilerini içeren liste.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return []

        print(_t("epic_fetching_library"))
        try:
            res = subprocess.run([self.bin_path, "list", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r"\[.*\]", res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                return [{"app_name": g.get("app_name"), "title": g.get("title") or g.get("app_title")} for g in data]
        except Exception as e:
            logger.error(f"Epic listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Legendary tarafından sisteme kurulmuş oyunları ve yapılandırmalarını listeler.

        Returns:
            list[dict[str, object]]: Kurulu oyunların sözlük listesi.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return []

        try:
            res = subprocess.run([self.bin_path, "list-installed", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r"\[.*\]", res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                config_path = os.path.expanduser("~/.config/legendary/config.ini")
                leg_conf = configparser.ConfigParser()
                if os.path.exists(config_path):
                    try:
                        leg_conf.read(config_path)
                    except Exception as conf_err:
                        logger.debug(f"Legendary config.ini okunamadi: {conf_err}")

                games: list[dict[str, object]] = []
                for g in data:
                    app_name = g.get("app_name")
                    game_dict: dict[str, object] = {
                        "app_name": app_name,
                        "title": g.get("title") or g.get("app_title"),
                        "exe": g.get("executable"),
                        "path": g.get("install_path"),
                        "prefix": "",
                        "wine": "",
                    }
                    if app_name in leg_conf:
                        if "wine_prefix" in leg_conf[app_name]:
                            game_dict["prefix"] = leg_conf[app_name]["wine_prefix"]
                        if "wine_executable" in leg_conf[app_name]:
                            game_dict["wine"] = leg_conf[app_name]["wine_executable"]
                    games.append(game_dict)
                return games
        except Exception as e:
            logger.error(f"Epic kurulu oyun listesi alinamadi: {e}")
        return []

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen Epic Games oyununu arka plan indirme kuyruğuna ekler ve başlatır.

        Args:
            app_name (str): Oyunun Epic app_name tanımlayıcısı.
            install_path (str): Kurulum yapılacak temel dizin.
            title (str, optional): Oyunun başlığı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        lock_path = os.path.expanduser("~/.config/legendary/installed.json.lock")
        if os.path.exists(lock_path):
            print(f"[{_t('error')}] {_t('epic_lock_exists')}")
            print(f"       {_t('epic_lock_file')}: {lock_path}")
            print(f"       {_t('epic_lock_hint')}")
            return

        print("\n" + _t("epic_download_started").format(title=title or app_name))
        cmd = [self.bin_path, "install", app_name, "-y"]
        if install_path:
            cmd.extend(["--base-path", install_path])

        def verify_install() -> bool:
            installed_games = self.get_installed_games()
            return any(g.get("app_name") == app_name for g in installed_games)

        from esgo.core.download_manager import DownloadManager

        DownloadManager().add_download(
            title or app_name,
            "Epic Games",
            cmd,
            post_check=verify_install,
        )

    def uninstall_game(self, app_name: str) -> None:
        """
        Belirtilen Epic Games oyununu Legendary üzerinden kaldırır.

        Args:
            app_name (str): Kaldırılacak oyunun app_name tanımlayıcısı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("epic_uninstalling").format(app_name=app_name))
        try:
            subprocess.run([self.bin_path, "uninstall", app_name, "-y"], timeout=30)
            logger.info(f"Epic oyunu kaldirildi: {app_name}")
        except Exception as e:
            logger.error(f"Epic kaldirma hatasi ({app_name}): {e}")

    def verify_game(self, app_name: str) -> None:
        """
        Oyunun dosya bütünlüğünü Legendary ile doğrular ve onarır.

        Args:
            app_name (str): Doğrulanacak oyunun app_name tanımlayıcısı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("epic_verifying").format(app_name=app_name))
        cmd = [self.bin_path, "verify", app_name, "-y"]
        from esgo.core.download_manager import DownloadManager

        DownloadManager().add_download(app_name + f" ({_t('verify_suffix')})", "Epic Games", cmd)

