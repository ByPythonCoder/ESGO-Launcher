# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Platform Soyut Temel Sınıfı (BasePlatform).

Tüm oyun platformu adaptörlerinin (Epic, GOG, Amazon, Itch, Steam) uygulaması gereken
ortak arayüz metodlarını (kimlik doğrulama, oyun listeleme, kurma, kaldırma, doğrulama) tanımlar.
"""

from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from esgo.core.download_manager import DownloadTask


class BasePlatform:
    """
    Oyun platformları için soyut taban sınıf.
    """

    def is_authenticated(self) -> bool:
        """
        Kullanıcının platformda oturum açıp açmadığını doğrular.

        Returns:
            bool: Oturum açıksa True, aksi halde False.
        """
        raise NotImplementedError

    def login(self) -> None:
        """
        Platform için interaktif kimlik doğrulama sürecini başlatır.
        """
        raise NotImplementedError

    def logout(self) -> None:
        """
        Platformdaki aktif kullanıcı oturumunu sonlandırır ve kimlik bilgilerini temizler.
        """
        raise NotImplementedError

    def get_games(self) -> list[dict[str, object]]:
        """
        Kullanıcının platform kütüphanesindeki tüm oyunları listeler.

        Returns:
            list[dict[str, object]]: Oyunların sözlük listesi `[{'app_name': '...', 'title': '...'}, ...]`.
        """
        raise NotImplementedError

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Platform kütüphanesindeki bir oyunu belirtilen dizine indirir ve kurar.

        Args:
            app_name (str): Oyunun platform tanımlayıcısı (ID).
            install_path (str): Kurulumun yapılacağı hedef dizin.
            title (str, optional): Oyunun okunaklı adı.
        """
        raise NotImplementedError

    def uninstall_game(self, app_name: str) -> None:
        """
        Belirtilen oyunu platform yönetiminden kaldırır.

        Args:
            app_name (str): Kaldırılacak oyunun platform tanımlayıcısı.
        """
        raise NotImplementedError

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Sistemde bu platform aracılığıyla kurulu olan oyunların listesini döndürür.

        Returns:
            list[dict[str, object]]: Kurulu oyunların meta veri listesi.
        """
        raise NotImplementedError

    def verify_game(self, app_name: str) -> Optional["DownloadTask"]:
        """
        Oyun dosyalarının bütünlüğünü doğrular ve eksik/bozuk dosyaları onarır.

        Args:
            app_name (str): Doğrulanacak oyunun platform tanımlayıcısı.

        Returns:
            Optional[DownloadTask]: Kuyruğa eklenen doğrulama görevi;
                platform desteklemiyorsa None.
        """
        raise NotImplementedError

