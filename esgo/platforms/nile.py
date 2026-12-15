# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Amazon Games Platform Entegrasyonu Modülü.

`nile` CLI aracı üzerinden Amazon Games kütüphanesine erişim, oturum açma/kapatma,
oyun listeleme ve indirme işlemlerini yürütür.
"""

import json
import subprocess
from typing import List

from esgo.core import logger
from esgo.core.i18n import _t
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform


class NilePlatform(BasePlatform):
    """
    Amazon Games kütüphanesini yönetmek için Nile CLI adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        NilePlatform örneğini başlatır ve nile ikili dosya yolunu belirler.
        """
        self.bin_path: str = get_tool_path("nile")

    def is_authenticated(self) -> bool:
        """
        Kullanıcının Amazon Games hesabında oturum açmış olup olmadığını kontrol eder.

        Returns:
            bool: Giriş yapılmışsa True, aksi halde False.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return False
        try:
            res = subprocess.run([self.bin_path, "auth", "--status"], capture_output=True, text=True, timeout=10)
            return "true" in res.stdout.lower() and "loggedin" in res.stdout.lower()
        except Exception as e:
            logger.debug(f"Nile auth status kontrol hatasi: {e}")
            return False

    def login(self) -> None:
        """
        Amazon Games hesabı için Nile tarayıcı oturum açma arayüzünü başlatır.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('nile_login_title')} ---")
        print(_t("nile_login_hint"))
        try:
            subprocess.run([self.bin_path, "auth", "--login"])
            print(_t("nile_login_done"))
            logger.info("Amazon Games giris islemi tamamlandi.")
        except Exception as e:
            logger.error(f"Nile login hatasi: {e}")

    def logout(self) -> None:
        """
        Amazon Games oturumunu kapatır ve kimlik bilgilerini siler.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('nile_logout_title')} ---")
        try:
            subprocess.run([self.bin_path, "auth", "--logout"])
            print(_t("logout_success"))
            logger.info("Amazon Games oturumu kapatildi.")
        except Exception as e:
            logger.error(f"Nile logout hatasi: {e}")

    def get_games(self) -> list[dict[str, object]]:
        """
        Amazon Games hesabındaki tüm oyunları JSON olarak çeker.

        Returns:
            list[dict[str, object]]: Oyunların app_name ve title bilgilerini içeren liste.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return []

        print(f"\n{_t('nile_fetching_library')}")
        try:
            res = subprocess.run([self.bin_path, "library", "list", "--json"], capture_output=True, text=True, timeout=30)
            data = json.loads(res.stdout.strip())
            if isinstance(data, list):
                return [{"app_name": str(g.get("id")), "title": g.get("title")} for g in data if g.get("id")]
        except Exception as e:
            logger.error(f"Amazon listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Nile tarafından sisteme kurulu oyunları listeler.

        Returns:
            list[dict[str, object]]: Kurulu oyun listesi.
        """
        return []

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen Amazon oyununu indirme yöneticisine ekler ve başlatır.

        Args:
            app_name (str): Oyunun Nile ürün kimliği.
            install_path (str): Kurulum yapılacak temel dizin.
            title (str, optional): Oyunun başlığı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("nile_download_started").format(title=title or app_name))

        from esgo.core.download_manager import DownloadManager

        _existing = DownloadManager().find_task_for_app(app_name)
        if _existing is not None:
            print(f"[{_t('info')}] {_t('download_already_queued').format(status=_existing.status)}")
            return
        cmd = [self.bin_path, "install", app_name]
        if install_path:
            cmd.extend(["--base-path", install_path])

        from esgo.core.download_manager import DownloadManager

        DownloadManager().add_download(
            title or app_name,
            "Amazon Games",
            cmd,
            resume_meta={"platform": "nile", "app_name": app_name, "title": title, "install_path": install_path},
        )

    def uninstall_game(self, app_name: str) -> None:
        """
        Belirtilen Amazon oyununu kaldırır.

        Args:
            app_name (str): Kaldırılacak oyunun kimliği.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("nile_uninstalling").format(app_name=app_name))
        try:
            subprocess.run([self.bin_path, "uninstall", app_name], timeout=30)
            logger.info(f"Amazon oyunu kaldirildi: {app_name}")
        except Exception as e:
            logger.error(f"Nile kaldirma hatasi ({app_name}): {e}")

