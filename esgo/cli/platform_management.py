# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Platform Yönetimi Sunum Modülü.

Epic Games, GOG, Amazon (Nile) ve Itch.io platformlarının kimlik doğrulama,
oyun listeleme, kurulum ve içe aktarma akışlarını kullanıcıya sunar.
Tüm platform mantığı `esgo.platforms.*` katmanında kalır; bu modül yalnızca
CLI sunumu ve kullanıcı girdisi yönlendirmesinden sorumludur.

Sorumluluk: Platform `is_authenticated/login/logout/get_games/install_game`
çağrılarını sıralama ve `load_config/load_games` ile yapılandırma/kitaplık
katmanları arasında köprü kurma.
"""

from esgo.core import logger
from esgo.platforms.epic import EpicPlatform
from esgo.platforms.nile import NilePlatform
from esgo.platforms.gog import GogPlatform
from esgo.platforms.itch import ItchPlatform
from esgo.core.config import load_config
from esgo.core.i18n import _t, get_language
from esgo.core.library import load_games
from esgo.cli.installed_games import import_epic_games, import_gog_games
from esgo.core.cli_utils import get_single_char, get_number_or_q


def menu_platform_management() -> None:
    """
    Desteklenen tüm platformlar için üst yönetim menüsünü gösterir.

    Kullanıcıdan platform seçimi alır ve `NilePlatform`, `EpicPlatform`,
    `GogPlatform`, `ItchPlatform` örnekleriyle `_manage_platform` akışını
    başlatır. Dil ve konfigürasyon `load_config` üzerinden okunur.

    Returns:
        None: Kullanıcı geri dönene kadar döngüde kalır.
    """
    """Epic, GOG, Itch, Amazon gibi platformlara giriş/çıkış ve yönetim işlemlerinin yapılacağı alt menü."""
    config = load_config()

    while True:
        print(f"\n=== {_t('menu_platform_mgmt')} ===")
        print("1) Amazon Games (Nile)")
        print("2) Epic Games (Legendary)")
        print("3) GOG (gogdl)")
        print("4) Itch.io (Butler)")
        print(f"q) {_t('menu_back')}")
        
        choice = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        if choice == '1':
            _manage_platform(NilePlatform(), "Amazon Games", config)
        elif choice == '2':
            _manage_platform(EpicPlatform(), "Epic Games", config)
        elif choice == '3':
            _manage_platform(GogPlatform(), "GOG", config)
        elif choice == '4':
            _manage_platform(ItchPlatform(), "Itch.io", config)
        elif choice == 'q':
            break
        else:
            print(_t('error_invalid_choice'))

def _manage_platform(plat, name, config):
    while True:
        status = plat.is_authenticated()
        print(f"\n--- {name} {_format_title('Management')} ---")
        if not status:
            print(f"{_t('auth_status')}: {_t('auth_fail')}")
            print(f"1) {_t('btn_login')}")
        else:
            print(f"{_t('auth_status')}: {_t('auth_success')}")
            print(f"1) {_t('btn_logout')}")
            print(f"2) {_t('btn_list_games')}")
            if name in ("Epic Games", "GOG"):
                print(f"3) {_t('platform_import_installed')}")
            if name == "Itch.io":
                api_state = _t('platform_api_key_set') if getattr(config, 'itch_api_key', '') else _t('platform_api_key_unset')
                print(f"3) {_t('platform_api_key')}: {api_state}")
            
        print(f"q) {_t('cancel')}")
        ans = get_single_char(f"\n{_t('action_prompt')}: ").strip().lower()
        
        if ans == '1':
            if not status:
                logger.info(f"Platform giris: {name}")
                plat.login()
            else:
                logger.info(f"Platform cikis: {name}")
                plat.logout()
        elif ans == '2' and status:
            games = plat.get_games()
            if not games: 
                print(_t('no_games'))
                continue
                
            print(f"\n--- {name} {_t('platform_library_title')} ({len(games)} {_t('platform_games_count')}) ---")
            for i, g in enumerate(games):
                print(f"{i+1}) {g.get('title', 'No Name')} ({g.get('app_name', '')})")
                
            g_ans = get_number_or_q(f"\n{_t('game_actions')} (q: {_t('cancel')}): ").strip()
            if g_ans == 'q': continue
            try:
                idx = int(g_ans) - 1
                if 0 <= idx < len(games):
                    selected = games[idx]
                    path = config.download_path
                    if not path:
                        path_ans = input(f"{_t('download_path_missing')}\n{_t('download_path_prompt')}: ")
                        path = path_ans.strip()
                    if path:
                        plat.install_game(selected['app_name'], path, selected.get('title', ''))
                    else:
                        print(_t('path_required'))
                else:
                    print(_t('error_invalid_choice'))
            except ValueError:
                print(_t('error_invalid_choice'))
        elif ans == '3' and status and name in ("Epic Games", "GOG"):
            library = load_games()
            if name == "Epic Games":
                import_epic_games(library)
            else:
                import_gog_games(library)
        elif ans == '3' and name == "Itch.io":
            from esgo.core.config import save_config
            new_key = input(f"\n{_t('itch_api_key_prompt')}\n> ").strip()
            config.itch_api_key = new_key
            save_config(config)
            print(f"[{_t('info')}] {_t('itch_api_key_updated')}")
        elif ans == 'q':
            break
        else:
            print(_t('error_invalid_choice'))

def _format_title(english_suffix):
    if get_language() == "tr":
        return "Yönetimi"
    return english_suffix
