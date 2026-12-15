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
from esgo.platforms.steam import SteamPlatform
from esgo.core.config import EsgoConfig, load_config
from esgo.core.i18n import _t, get_language
from esgo.platforms.base import BasePlatform
from esgo.core.library import load_games
from esgo.cli.installed_games import import_epic_games, import_gog_games, import_steam_games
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
        print("5) Steam (Vapor)")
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
        elif choice == '5':
            _manage_platform(SteamPlatform(), "Steam", config)
        elif choice == 'q':
            break
        else:
            print(_t('error_invalid_choice'))

def _print_platform_header(name: str, config: EsgoConfig, status: bool) -> None:
    """
    Platform yönetim başlığını ve oturum durumuna göre seçenekleri basar.

    Args:
        name: Platformun okunaklı adı.
        config: Itch API anahtarı durumu için yapılandırma.
        status: Oturum açık mı.
    """
    print(f"\n--- {name} {_format_title('Management')} ---")
    if not status:
        print(f"{_t('auth_status')}: {_t('auth_fail')}")
        print(f"1) {_t('btn_login')}")
    else:
        print(f"{_t('auth_status')}: {_t('auth_success')}")
        print(f"1) {_t('btn_logout')}")
        print(f"2) {_t('btn_list_games')}")
        if name in ("Epic Games", "GOG", "Steam"):
            print(f"3) {_t('platform_import_installed')}")
        if name == "Itch.io":
            api_state = _t('platform_api_key_set') if getattr(config, 'itch_api_key', '') else _t('platform_api_key_unset')
            print(f"3) {_t('platform_api_key')}: {api_state}")
        if name == "Steam":
            print(f"4) {_t('steam_menu_achievements')}")
            print(f"5) {_t('steam_menu_cloud')}")
            print(f"6) {_t('steam_menu_friends')}")
            print(f"7) {_t('steam_menu_search')}")
            print(f"8) {_t('steam_menu_send')}")
            print(f"9) {_t('steam_menu_activate')}")


def _handle_platform_list(plat: BasePlatform, name: str, config: EsgoConfig) -> None:
    """
    Platform oyunlarını listeler ve seçilen oyunu indirmeye bırakır.

    Args:
        plat: Platform adaptörü.
        name: Platformun okunaklı adı (başlıklar için).
        config: İndirme dizini için yapılandırma.
    """
    games = plat.get_games()
    if not games:
        print(_t('no_games'))
        return

    print(f"\n--- {name} {_t('platform_library_title')} ({len(games)} {_t('platform_games_count')}) ---")
    for i, g in enumerate(games):
        print(f"{i+1}) {g.get('title', 'No Name')} ({g.get('app_name', '')})")

    g_ans = get_number_or_q(f"\n{_t('game_actions')} (q: {_t('cancel')}): ").strip()
    if g_ans == 'q': return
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


def _handle_platform_import(name: str) -> None:
    """
    Kurulu oyunları ESGO kütüphanesine aktarır (Epic/GOG/Steam).

    Args:
        name: Platformun okunaklı adı.
    """
    library = load_games()
    if name == "Epic Games":
        import_epic_games(library)
    elif name == "Steam":
        import_steam_games(library)
    else:
        import_gog_games(library)


def _handle_itch_api_key(config: EsgoConfig) -> None:
    """
    Itch.io API anahtarını sorup yapılandırmaya kaydeder.

    Args:
        config: Anahtarın yazılacağı yapılandırma.
    """
    from esgo.core.config import save_config
    new_key = input(f"\n{_t('itch_api_key_prompt')}\n> ").strip()
    config.itch_api_key = new_key
    save_config(config)
    print(f"[{_t('info')}] {_t('itch_api_key_updated')}")


def _handle_steam_achievements(plat: SteamPlatform) -> None:
    """
    Steam başarım listesini oyun adına göre gösterip basar.

    Args:
        plat: Steam platform adaptörü.
    """
    ref = input(f"{_t('steam_app_ref_prompt')}: ").strip()
    if ref:
        data = plat.achievements(ref)
        if data:
            print(f"\n--- {data.get('name')} — {data.get('unlocked')}/{data.get('total')} {_t('steam_menu_achievements')} ---")
            for a in data.get("achievements", []):
                mark = "[x]" if a.get("unlocked") else "[ ]"
                desc = a.get("description") or ""
                suffix = f" - {desc}" if desc else ""
                print(f"{mark} {a.get('name', '')}{suffix} (%{a.get('global_percent', 0):.1f})")
        else:
            print(_t('steam_no_data'))


def _handle_steam_cloud(plat: SteamPlatform) -> None:
    """
    Steam Cloud alt menüsünü işletir: listele, senkronize et veya sil.

    Args:
        plat: Steam platform adaptörü.
    """
    action = input(f"{_t('steam_cloud_action_prompt')}: ").strip()
    if action == "1":
        ref = input(f"{_t('steam_app_ref_prompt')}: ").strip()
        if ref:
            data = plat.cloud_list(ref)
            if data:
                print(f"\n--- {ref} — {data.get('cloud_files', 0)} {_t('steam_menu_cloud')} ---")
                for f in data.get("files", []):
                    print(f"  {f.get('size')}  {f.get('raw')}")
            else:
                print(_t('steam_no_data'))
    elif action == "2":
        ref = input(f"{_t('steam_app_ref_prompt')}: ").strip()
        if ref:
            keep_ans = input(f"{_t('steam_cloud_keep_prompt')}: ").strip()
            keep = {"1": "keep-local", "2": "keep-cloud"}.get(keep_ans)
            if keep:
                plat.cloud_sync(ref, keep)
    elif action == "3":
        ref = input(f"{_t('steam_app_ref_prompt')}: ").strip()
        if ref:
            raw = input(f"{_t('steam_cloud_delete_names_prompt')}: ").strip()
            names = [n.strip() for n in raw.split(",") if n.strip()]
            if names and input("Emin misin? (e/H): ").strip().lower() == "e":
                plat.cloud_delete(ref, names)


def _handle_steam_friends(plat: SteamPlatform) -> None:
    """
    Arkadaş listesini ve çevrimiçi durumlarını basar.

    Args:
        plat: Steam platform adaptörü.
    """
    friends = plat.friends()
    if friends:
        print(f"\n--- {_t('steam_menu_friends')} ({len(friends)}) ---")
        for g in friends:
            extra = f" - {g.get('game')}" if g.get("game") else ""
            print(f"{g.get('steam_id')}  {g.get('name') or '?'}  [{g.get('relationship')}] {g.get('state') or ''}{extra}")
    else:
        print(_t('steam_no_data'))


def _handle_steam_search(plat: SteamPlatform) -> None:
    """
    Mağazada isimle arama yapıp sonuçları basar.

    Args:
        plat: Steam platform adaptörü.
    """
    term = input(f"{_t('steam_search_prompt')}: ").strip()
    if term:
        items = plat.search(term)
        if items:
            print(f"\n--- {_t('steam_menu_search')}: {term} ---")
            for i, it in enumerate(items, 1):
                print(f"{i}) {it.get('name')} ({it.get('app_id')})")
        else:
            print(_t('steam_no_data'))


def _handle_steam_send(plat: SteamPlatform) -> None:
    """
    Arkadaşa tek seferlik mesaj gönderir.

    Args:
        plat: Steam platform adaptörü.
    """
    target = input(f"{_t('steam_send_target_prompt')}: ").strip()
    if target:
        text = input(f"{_t('steam_send_text_prompt')}: ").strip()
        if text:
            plat.send_message(target, text)


def _handle_steam_activate(plat: SteamPlatform) -> None:
    """
    Ürün anahtarını hesapta kullanır.

    Args:
        plat: Steam platform adaptörü.
    """
    key = input(f"{_t('steam_activate_prompt')}: ").strip()
    if key:
        plat.activate(key)


def _manage_platform(plat, name, config):
    while True:
        status = plat.is_authenticated()
        _print_platform_header(name, config, status)
            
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
            _handle_platform_list(plat, name, config)
        elif ans == '3' and status and name in ("Epic Games", "GOG", "Steam"):
            _handle_platform_import(name)
        elif ans == '3' and name == "Itch.io":
            _handle_itch_api_key(config)
        elif ans == '4' and status and name == "Steam":
            _handle_steam_achievements(plat)
        elif ans == '5' and status and name == "Steam":
            _handle_steam_cloud(plat)
        elif ans == '6' and status and name == "Steam":
            _handle_steam_friends(plat)
        elif ans == '7' and status and name == "Steam":
            _handle_steam_search(plat)
        elif ans == '8' and status and name == "Steam":
            _handle_steam_send(plat)
        elif ans == '9' and status and name == "Steam":
            _handle_steam_activate(plat)
        elif ans == 'q':
            break
        else:
            print(_t('error_invalid_choice'))

def _format_title(english_suffix):
    if get_language() == "tr":
        return "Yönetimi"
    return english_suffix
