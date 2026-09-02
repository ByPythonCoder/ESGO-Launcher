# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Ana Menü Sunum Modülü.

ESGO Launcher'ın etkileşimli CLI giriş noktasıdır. Kullanıcıyı alt menülere
(yüklü oyunlar, platform yönetimi, indirmeler, istatistikler, ayarlar) yönlendirir.
Tüm iş mantığı alt modüllere devredilir; bu dosya yalnızca menü döngüsü ve
seçim yönlendirmesinden sorumludur.
"""

from esgo.core import logger
from esgo.cli.installed_games import menu_installed_games
from esgo.cli.platform_management import menu_platform_management
from esgo.cli.settings import menu_settings
from esgo.core.i18n import _t
from esgo.core.cli_utils import get_single_char


def show_main_menu() -> None:
    """
    Ana CLI döngüsünü başlatır ve kullanıcı seçimlerine göre alt menüleri çağırır.

    Sonsuz döngü içinde kullanıcı girdisini okur ve `installed_games`,
    `platform_management`, `downloads`, `stats_menu`, `settings` modüllerine
    devreder. Geçersiz seçimler loglanır ve kullanıcıya hata mesajı gösterilir.

    Returns:
        None: Kullanıcı 'q' ile çıkana kadar döner; çıkışta log kaydı oluşturur.
    """
    while True:
        print(f"\n========== {_t('menu_main_title')} ==========")
        print(f"1) {_t('menu_installed_games')}")
        print(f"2) {_t('menu_platform_mgmt')}")
        print(f"3) {_t('menu_downloads')}")
        print(f"4) {_t('menu_stats')}")
        print(f"5) {_t('menu_settings')}")
        print(f"q) {_t('menu_exit')}")
        
        choice = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        
        if choice == '1':
            menu_installed_games()
        elif choice == '2':
            menu_platform_management()
        elif choice == '3':
            from esgo.cli.downloads import menu_downloads
            menu_downloads()
        elif choice == '4':
            from esgo.cli.stats_menu import menu_stats
            menu_stats()
        elif choice == '5':
            menu_settings()
        elif choice == 'q':
            logger.info("Ana menuden cikiliyor.")
            print(f"\n{_t('menu_main_title')} {_t('exit_msg')}")
            break
        else:
            logger.warning(f"Ana menude gecersiz secim: {choice}")
            print(f"\n{_t('error_invalid_choice')}")
