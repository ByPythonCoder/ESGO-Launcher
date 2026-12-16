# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Global Ayarlar Sunum Modülü.

Dil, indirme/prefix/proton yolları, verbose modu ve launch method gibi
global yapılandırma seçeneklerini kullanıcıya sunar. Okuma/yazma
`esgo.core.config.load_config/save_config` üzerinden yapılır; bu modül
yalnızca CLI sunumu ve doğrulama istemlerinden sorumludur.
"""

import os
from esgo.core import logger
from esgo.core.config import EsgoConfig, load_config, save_config
from esgo.runners.proton_finder import get_installed_protons
from esgo.core.i18n import _t, set_language
from esgo.core.cli_utils import get_single_char


def _print_settings_menu(config: EsgoConfig) -> None:
    """
    Global ayarlar menüsünün seçenek listesini basar.

    Args:
        config: Geçerli ayarlar (değerler başlık satırlarında gösterilir).
    """
    print(f"\n=== {_t('menu_settings')} ===")
    print(f"1) {_t('lang_name')}: {config.language.upper()}")
    print(f"2) {_t('settings_presets')}")
    print(f"3) {_t('settings_download')}: {config.download_path or _t('not_set')}")
    print(f"4) {_t('settings_prefix')}: {config.prefix_path or _t('not_set')}")
    print(f"5) {_t('settings_proton')}: {config.proton_path or _t('not_set')}")
    print(f"6) {_t('settings_update_tools')}")
    verbose_state = _t('enabled') if getattr(config, 'verbose_output', True) else _t('disabled')
    print(f"7) {_t('settings_verbose')}: {verbose_state}")
    launch_method_display = _t('settings_launch_method_native') if config.launch_method == "native" else _t('settings_launch_method_umurun')
    print(f"8) {_t('settings_launch_method')}: {launch_method_display}")
    cloud_display = getattr(config, 'steam_cloud_policy', '') or _t('settings_steam_cloud_ask')
    print(f"9) {_t('settings_steam_cloud')}: {cloud_display}")
    print(f"*) {_t('log_folder_auto')}: {config.get_log_dir()}")
    print(f"q) {_t('menu_back')}")


def _change_language(config: EsgoConfig) -> None:
    """
    Dil seçimini sorar; geçerli seçimde dili değiştirip kaydeder.

    Args:
        config: Dil alanı güncellenecek ayarlar.
    """
    print("\n1) Türkçe / Turkish")
    print("2) İngilizce / English")
    lang_sel = get_single_char(f"{_t('choice')}: ").strip()
    if lang_sel == '1':
        config.language = 'tr'
    elif lang_sel == '2':
        config.language = 'en'

    if lang_sel in ['1', '2']:
        set_language(config.language)
        save_config(config)
        print(_t('settings_language_changed').format(language=config.language))


def _prompt_and_save_path(config: EsgoConfig, attr: str, prompt_key: str) -> None:
    """
    Yol istemini sorar; boş olmayan girişi alana yazıp atomik kaydeder.

    Args:
        config: Güncellenecek ayarlar.
        attr: Yazılacak alan adı (`download_path` veya `prefix_path`).
        prompt_key: İstem metni çeviri anahtarı.
    """
    new_val = input(f"{_t(prompt_key)}\n> ").strip()
    if new_val:
        setattr(config, attr, new_val)
        save_config(config)


def _change_proton_path(config: EsgoConfig) -> None:
    """
    Kurulu Protonlar arasından seçim (veya manuel yol) ile proton yolunu değiştirir.

    Args:
        config: `proton_path` alanı güncellenecek ayarlar.
    """
    protons = get_installed_protons()
    print(f"\n--- {_t('settings_found_protons')} ---")
    for i, (p_name, p_path) in enumerate(protons):
        print(f"{i+1}) {p_name}")
    print(f"m) {_t('settings_manual_path')}")
    print(f"q) {_t('cancel')}")

    sel = get_single_char(f"\n{_t('choice')}: ").strip().lower()
    if sel == 'q':
        return
    elif sel == 'm':
        new_val = input(f"\n{_t('settings_proton_prompt')}: ").strip()
        if new_val:
            config.proton_path = new_val
            save_config(config)
    else:
        try:
            idx = int(sel) - 1
            if 0 <= idx < len(protons):
                config.proton_path = protons[idx][1]
                save_config(config)
            else:
                print(_t('error_invalid_choice'))
        except ValueError:
            print(_t('error_invalid_choice'))


def _update_all_tools() -> None:
    """
    Tüm platform araçlarını sırayla indirip/günceller.
    """
    from esgo.core.tool_downloader import download_tool
    print(f"\n=== {_t('settings_tool_update_title')} ===")
    tools = ["legendary", "nile", "butler", "gogdl", "soda", "proton", "vapor", "steamhost"]
    for t in tools:
        download_tool(t)
    print(f"\n[{_t('info')}] {_t('settings_tools_updated')}")


def _toggle_verbose(config: EsgoConfig) -> None:
    """
    Verbose çıktı bayrağını tersine çevirip kaydeder.

    Args:
        config: `verbose_output` alanı tersine çevrilecek ayarlar.
    """
    current = getattr(config, 'verbose_output', True)
    config.verbose_output = not current
    save_config(config)
    state = _t('enabled') if config.verbose_output else _t('disabled')
    print(f"\n[{_t('info')}] {_t('settings_verbose_changed').format(state=state)}")


def _change_launch_method(config: EsgoConfig) -> None:
    """
    Başlatma yöntemini (native/umu-run) seçtirir; umu-run yoksa uyarır.

    Args:
        config: `launch_method` alanı güncellenecek ayarlar.
    """
    print(f"\n--- {_t('settings_launch_method_prompt')} ---")
    print(f"1) {_t('settings_launch_method_native')}: {_t('settings_launch_method_native_desc')}")
    print(f"2) {_t('settings_launch_method_umurun')}: {_t('settings_launch_method_umurun_desc')}")
    print(f"q) {_t('cancel')}")
    method_sel = get_single_char(f"\n{_t('choice')}: ").strip().lower()
    if method_sel == '1':
        config.launch_method = "native"
        save_config(config)
        print(f"\n[{_t('info')}] {_t('settings_launch_method_changed').format(method=_t('settings_launch_method_native'))}")
    elif method_sel == '2':
        import shutil
        if shutil.which("umu-run"):
            config.launch_method = "umu-run"
            save_config(config)
            print(f"\n[{_t('info')}] {_t('settings_launch_method_changed').format(method=_t('settings_launch_method_umurun'))}")
        else:
            print(f"\n[{_t('warning')}] {_t('settings_umurun_not_found')}")


def _change_steam_cloud_policy(config: EsgoConfig) -> None:
    """
    Genel Steam Cloud politikasını döngüyle ilerletir: sor → keep-local → keep-cloud → no-cloud.

    Args:
        config: `steam_cloud_policy` alanı güncellenecek ayarlar.
    """
    order = ["", "keep-local", "keep-cloud", "no-cloud"]
    current = getattr(config, 'steam_cloud_policy', '') or ""
    nxt = order[(order.index(current) + 1) % len(order)] if current in order else ""
    config.steam_cloud_policy = nxt
    save_config(config)
    display = nxt or _t('settings_steam_cloud_ask')
    print(f"\n[{_t('info')}] {_t('settings_steam_cloud_changed').format(policy=display)}")


def menu_settings() -> None:
    """
    Global ayarlar menüsünü gösterir ve kullanıcı değişikliklerini kaydeder.

    `EsgoConfig` alanlarını listeler; dil değişiminde `set_language` çağrılır,
    diğer alanlarda `save_config` ile atomik kayıt yapılır. Proton seçimi
    `get_installed_protons` ile doldurulur.

    Returns:
        None: Kullanıcı geri dönene kadar döngüde kalır.
    """
    """Genel ayarların, yapılandırmaların yapılacağı alt menü."""
    config = load_config()
    
    while True:
        _print_settings_menu(config)
        
        choice = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        
        if choice == '1':
            _change_language(config)
        elif choice == '2':
            from esgo.cli.presets_menu import menu_manage_presets
            menu_manage_presets()
        elif choice == '3':
            _prompt_and_save_path(config, "download_path", "settings_download_prompt")
        elif choice == '4':
            _prompt_and_save_path(config, "prefix_path", "settings_prefix_prompt")
        elif choice == '5':
            _change_proton_path(config)
        elif choice == '6':
            _update_all_tools()
        elif choice == '7':
            _toggle_verbose(config)
        elif choice == '8':
            _change_launch_method(config)
        elif choice == '9':
            _change_steam_cloud_policy(config)

        elif choice == 'q':
            break
        else:
            print(f"{_t('error_invalid_choice')}")
