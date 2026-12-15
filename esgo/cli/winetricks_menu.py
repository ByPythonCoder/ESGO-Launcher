# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Winetricks Yönetimi Sunum Modülü.

Farklı prefix türleri (varsayılan, oyun-özel, manuel) için Winetricks
GUI veya paket kurulum akışlarını kullanıcıya sunar. Çalıştırma
`esgo.runners.winetricks_mgr` tarafından yapılır; bu modül yalnızca
prefix seçimi ve parametre toplama sorumluluğunu taşır.
"""

import os
from pathlib import Path
from esgo.core.library import load_games
from esgo.core.config import load_config
from esgo.core.i18n import _t
from esgo.runners.winetricks_mgr import is_winetricks_available, run_winetricks


def menu_winetricks() -> None:
    """
    Winetricks prefix seçim ve paket kurulum menüsünü yönetir.

    Önce `is_winetricks_available` ile araç varlığını doğrular; ardından
    kullanıcıdan prefix türü ve eylem (GUI/paket) seçimi alır ve
    `run_winetricks` çağrısına devreder.

    Returns:
        None: Kullanıcı 'q' ile çıkana kadar döngüde kalır; araç yoksa erken döner.
    """
    config = load_config()
    
    if not is_winetricks_available():
        print(f"\n[{_t('error')}] {_t('winetricks_missing')}")
        print(_t('winetricks_install_hint'))
        input(f"\n{_t('press_enter_continue')}")
        return

    while True:
        print(f"\n=== {_t('winetricks_title')} ===")
        print(_t('winetricks_choose_prefix'))
        print(f"1) {_t('winetricks_default_prefix')}")
        print(f"2) {_t('winetricks_game_prefix')}")
        print(f"3) {_t('winetricks_manual_prefix')}")
        print(f"q) {_t('menu_back')}")
        
        choice = input(f"\n{_t('choice')}: ").strip().lower()
        
        prefix = ""
        proton = config.proton_path
        game_name = _t('winetricks_unknown')
        
        if choice == '1':
            prefix = config.prefix_path
            game_name = _t('winetricks_default_name')
            if not prefix:
                print(f"[{_t('warning')}] {_t('winetricks_no_default_prefix')}")
                continue
        elif choice == '2':
            games = load_games()
            if not games:
                print(_t('winetricks_no_games'))
                continue
                
            print(f"\n--- {_t('games_title')} ---")
            for idx, g in enumerate(games):
                print(f"{idx+1}) {g.name}")
                
            g_ans = input(f"{_t('game_number_prompt')}: ").strip()
            if g_ans == 'q': continue
            try:
                i = int(g_ans) - 1
                if 0 <= i < len(games):
                    selected = games[i]
                    prefix = selected.custom_prefix or (str(Path(config.prefix_path) / selected.safe_name()) if config.prefix_path else "")
                    proton = selected.custom_wine or proton
                    game_name = selected.name
                    if not prefix: 
                        print(_t('winetricks_no_game_prefix'))
                        continue
                else:
                    print(_t('invalid_number'))
                    continue
            except ValueError:
                print(_t('invalid_input'))
                continue
        elif choice == '3':
            path_ans = input(f"{_t('winetricks_prefix_prompt')}: ").strip().strip("\"'")
            if os.path.isdir(path_ans):
                prefix = path_ans
                game_name = _t('winetricks_manual_name')
            else:
                print(_t('winetricks_invalid_dir'))
                continue
        elif choice == 'q':
            break
        else:
            print(_t('error_invalid_choice'))
            continue
            
        print(f"\n[{_t('winetricks_selected_prefix')}]: {prefix}")
        print(f"[{_t('winetricks_game_profile')}]: {game_name}")
        print(f"1) {_t('winetricks_open_gui')}")
        print(f"2) {_t('winetricks_install_packages')}")
        print(f"q) {_t('cancel')}")
        
        act = input(f"\n{_t('action')}: ").strip().lower()
        if act == '1':
            print(f"\n{_t('winetricks_opening_gui')}")
            run_winetricks(prefix, proton, use_gui=True)
        elif act == '2':
            pkg_str = input(f"{_t('winetricks_packages_prompt')}: ").strip()
            if pkg_str:
                pkgs = pkg_str.split()
                print(f"\n{_t('winetricks_installing_packages')}")
                run_winetricks(prefix, proton, packages=pkgs)
