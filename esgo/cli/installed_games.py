# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Yüklü Oyun Yönetim Arayüzü Modülü.

Kullanıcının ESGO kütüphanesindeki oyunları listeleme, çalıştırma, düzenleme,
kaldırma ve içe aktarma (Epic Games / GOG) işlemlerini yöneten CLI menüsü.

İş mantığı bu modüle dahil edilmez; tüm hesaplamalar esgo.core ve esgo.runners
katmanlarına devredilir. Bu modülün tek sorumluluğu sunum ve kullanıcı etkileşimidir.
"""

import os
import re
import sys
import subprocess
from pathlib import Path
from typing import Optional
from copy import copy
from esgo.core import logger
from esgo.core.library import load_games, save_games
from esgo.core.process_runner import run_capture
from esgo.core.xdg import applications_dir
from esgo.models.game_model import GameEntry
from esgo.runners.executor import launch_game
from esgo.core.config import load_config, EsgoConfig
from esgo.core.file_utils import safe_rmtree
from esgo.runners.proton_finder import get_installed_protons
from esgo.core.i18n import _t
from esgo.core.cli_utils import get_single_char, get_number_or_q


def _is_safe_install_path(install_path: str) -> bool:
    """
    Platform araçlarından gelen kurulum yolunun güvenli olduğunu doğrular.

    Kullanıcının ev dizini, harici disk bağlama noktaları (/mnt, /media) dışındaki
    yolları güvenli kabul etmez ve içe aktarma işlemini reddeder.

    Args:
        install_path (str): Doğrulanacak kurulum dizini yolu.

    Returns:
        bool: Yol güvenli kabul ediliyorsa True, aksi hâlde False.
              Boş yol gönderildiğinde True döner (kontrol atlanır).
    """
    if not install_path:
        return True
    real = os.path.realpath(install_path)
    home = os.path.realpath(os.path.expanduser("~"))
    return real.startswith(home) or real.startswith("/mnt") or real.startswith("/media")


def _resolve_case_insensitive_exe(candidate: str) -> Optional[str]:
    """
    Legendary manifestindeki exe yolunu diskteki gerçek dosyayla eşleştirir.

    Windows kaynaklı manifestler exe adını farklı harf büyüklüğüyle yazabilir
    (örn. `redprelauncher.exe` / `REDprelauncher.exe`). Linux dosya sistemi
    harf duyarlı olduğundan doğrudan `os.path.exists` kontrolü başarısız olur.
    Bu yardımcı önce tam yolu dener, bulamazsa yalnızca aynı dizin içinde
    dosya adına göre harf duyarsız eşleşme arar.

    Args:
        candidate (str): `install_path / executable` birleşiminden oluşan aday yol.

    Returns:
        Optional[str]: Dosya bulunduysa kullanılacak gerçek yol (tam eşleşmede
            normalize edilmiş aday, harf duyarsız eşleşmede diskteki gerçek ad),
            bulunamadıysa None.
    """
    normalized: str = os.path.normpath(candidate)
    if os.path.exists(normalized):
        return normalized
    parent: str = os.path.dirname(normalized)
    wanted: str = os.path.basename(normalized)
    if not parent or not wanted or not os.path.isdir(parent):
        return None
    try:
        for entry in os.listdir(parent):
            if entry.lower() == wanted.lower():
                resolved: str = str(Path(parent) / entry)
                if os.path.isfile(resolved):
                    logger.info(f"Exe harf duyarsız eşleşti: {normalized} -> {resolved}")
                    return resolved
                return None
    except OSError as e:
        logger.warning(f"Exe dizini listelenemedi ({parent}): {e}")
    return None

def menu_installed_games() -> None:
    """
    Yüklü oyunlar ana alt menüsünü başlatır.

    Kullanıcıya oyun listeleme/yönetme, manuel oyun ekleme ve toplu platform
    içe aktarma (Epic Games + GOG) seçeneklerini sunar. Seçim sonrası ilgili
    alt fonksiyona yönlendirir. Her ekleme/silme sonrasında oyun listesi
    diskten yeniden yüklenir.
    """
    # Oyun listesini bir kez yükle; ekle/sil sonrasında tekrar yükle
    games = load_games()
    while True:
        print(f"\n=== {_t('menu_installed_games')} ===")
        print(f"1) {_t('list_and_manage')}")
        print(f"2) {_t('btn_add_manual')}")
        print(f"3) {_t('btn_import_all')}")
        print(f"q) {_t('menu_back')}")
        
        choice = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        
        if choice == '1':
            _list_and_manage_games(games)
        elif choice == '2':
            menu_add_game_manual(games)
            games = load_games()  # Manuel ekleme sonrası yenile
        elif choice == '3':
            import_all_games(games)
            games = load_games()  # İçe aktarma sonrası yenile
        elif choice == 'q':
            break
        else:
            print("Geçersiz seçim.")

def _list_and_manage_games(games: list[GameEntry]):
    # Alfabetik sıralama yapalım
    games.sort(key=lambda x: x.name.lower())
    
    while True:
        if not games:
            print(_t('no_games'))
            return

        print(f"\n--- {_t('menu_installed_games')} ---")
        for idx, game in enumerate(games):
            print(f"{idx + 1}) {game.name} [{game.source}]")
        
        choice = get_number_or_q(f"\n{_t('game_actions')} ({_t('cancel')}: 'q'): ").strip()
        if choice.lower() == 'q':
            break
            
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(games):
                _game_actions_menu(games, idx)
                # Eğer oyun silindiyse listeyi tazeleyelim (pop işlemi _game_actions_menu içinde yapılıyor)
                # Ancak games listesi mutable olduğu için değişiklik buraya yansır.
            else:
                print(_t('error_invalid_choice'))
        except ValueError:
            print(_t('error_invalid_choice'))

def _print_game_actions_header(game: GameEntry) -> None:
    """
    Oyun aksiyon menüsünün seçenek listesini basar.

    Args:
        game: Menüdeki oyun (başlıkta adı gösterilir).
    """
    print(f"\nSeçili Oyun: {game.name}")
    print(f"1) {_t('game_start')}")
    print(f"L) Log ile Başlat (Hata Ayıklama)")
    print(f"2) {_t('game_edit')}")
    print(f"3) {_t('game_winetricks')}")
    print(f"4) Harici exe çalıştır (Soda + Installation)")
    print(f"5) Bu Oyunun Prefix'inde Çalıştır (Oyunun wine/proton'u ile)")
    print(f"6) Masaüstü/Menü Kısayolu Oluştur")
    print(f"7) {_t('game_delete')}")
    print(f"q) {_t('menu_back')}")


def _run_game_winetricks_menu(game: GameEntry, config: EsgoConfig) -> None:
    """
    Oyun prefix'i için winetricks alt menüsünü işletir (GUI/hızlı/manuel).

    Args:
        game: Hedef oyun (prefix ve proton önceliği için).
        config: Varsayılan prefix/proton yolları için yapılandırma.
    """
    from esgo.runners.winetricks_mgr import is_winetricks_available, run_winetricks
    if not is_winetricks_available():
        print("\n[HATA] Winetricks sistemde bulunamadı.")
        return

    prefix = game.custom_prefix or (str(Path(config.prefix_path) / game.safe_name()) if config.prefix_path else "")
    proton = game.custom_wine or config.proton_path

    print(f"\n--- {game.name} Winetricks Yönetimi ---")
    print("1) Winetricks Arayüzünü (GUI) Aç [Zenity/YAD Gerekir]")
    print("2) Popüler Paketleri Hızlı Kur (Önerilen)")
    print("3) Manuel Paket Gir (Örn: dxvk corefonts)")
    print("q) İptal")
    act = input("Seçim: ").strip().lower()
    if act == '1':
        print("Arayüz açılıyor...")
        run_winetricks(prefix, proton, use_gui=True)
    elif act == '2':
        common_verbs = [
            ("vcrun2005", "Visual C++ 2005 (Eski oyunlar için)"),
            ("vcrun2008", "Visual C++ 2008"),
            ("vcrun2010", "Visual C++ 2010"),
            ("vcrun2015", "Visual C++ 2015-2022"),
            ("d3dx9", "DirectX 9 Ek Kütüphaneleri"),
            ("corefonts", "Microsoft Temel Yazı Tipleri"),
            ("physx", "NVIDIA PhysX"),
            ("directplay", "DirectPlay (Çok eski multiplayer oyunlar)")
        ]
        print("\n--- Popüler Paketler ---")
        for i, (v, desc) in enumerate(common_verbs, 1):
            print(f"{i}) {v} - {desc}")

        sel = input("\nKurmak istediğiniz paketin numarasını girin (İptal için Enter): ").strip()
        if sel.isdigit() and 1 <= int(sel) <= len(common_verbs):
            verb = common_verbs[int(sel)-1][0]
            print(f"\n[SİSTEM] {verb} kuruluyor...")
            run_winetricks(prefix, proton, packages=[verb])
    elif act == '3':
        pkgs_raw = input("Paketleri boşlukla girin: ").strip().lower()
        pkgs = []
        for p in pkgs_raw.split():
            if p.startswith("vcredist"):
                p = p.replace("vcredist", "vcrun")
                print(f"[BİLGİ] '{p}' olarak düzeltildi.")
            pkgs.append(p)

        if pkgs: run_winetricks(prefix, proton, packages=pkgs)


def _run_external_exe_in_installation(game: GameEntry, config: EsgoConfig) -> None:
    """
    Harici EXE'yi installation prefix'inde çalıştırır (zenity, yoksa metin yolu).

    Args:
        game: Bağlam oyun kaydı (log mesajları için).
        config: Yapılandırma (installation başlatıcısına devredilir).
    """
    logger.info(f"Menu: harici exe (installation) — {game.name}")
    try:
        print(f"\n[BİLGİ] Çalıştırılacak EXE'yi seçin...")
        res = run_capture(["zenity", "--file-selection", "--title=Çalıştırılacak EXE'yi seç"])
        if res.returncode == 0:
            ext_exe = res.stdout.strip()
            if ext_exe:
                from esgo.runners.executor import run_in_installation_prefix
                run_in_installation_prefix(ext_exe, config)
    except (FileNotFoundError, OSError) as zenity_err:
        logger.debug(f"Zenity dosya secici baslatilmadi (choice 4): {zenity_err}")
        path = input("EXE yolu: ").strip().strip("\"'")
        if path:
            from esgo.runners.executor import run_in_installation_prefix
            run_in_installation_prefix(path, config)


def _run_external_exe_in_game_prefix(game: GameEntry, config: EsgoConfig) -> None:
    """
    Harici EXE'yi oyunun kendi prefix'inde çalıştırır (zenity, yoksa metin yolu).

    Args:
        game: Hedef oyun (prefix ve wine buradan çözülür).
        config: Yapılandırma (başlatıcıya devredilir).
    """
    logger.info(f"Menu: oyun prefix'inde exe calistir — {game.name}")
    try:
        print(f"\n[BİLGİ] Çalıştırılacak EXE'yi seçin...")
        res = run_capture(["zenity", "--file-selection", "--title=Çalıştırılacak EXE'yi seç"])
        if res.returncode == 0:
            ext_exe = res.stdout.strip()
            if ext_exe:
                from esgo.runners.executor import run_in_game_prefix
                run_in_game_prefix(game, ext_exe, config)
    except (FileNotFoundError, OSError, subprocess.SubprocessError) as e:
        logger.warning(f"Zenity dosya secici baslatilamadi (choice 5, oyun prefix): {e}")
        print(f"[UYARI] Grafik dosya seçici açılamadı: {e}")
        path = input("EXE yolu: ").strip().strip("\"'")
        if path:
            from esgo.runners.executor import run_in_game_prefix
            run_in_game_prefix(game, path, config)


def _game_actions_menu(games: list[GameEntry], idx: int):
    game = games[idx]
    config = load_config()
    while True:
        _print_game_actions_header(game)
        
        choice = get_single_char(f"{_t('action_prompt')}: ").strip().lower()
        if choice == '1':
            logger.info(f"Menu: oyun baslatiliyor (log kapali) — {game.name}")
            launch_game(game, config, use_logging=False)
        elif choice == 'l':
            logger.info(f"Menu: oyun baslatiliyor (log aktif) — {game.name}")
            launch_game(game, config, use_logging=True)
        elif choice == '2':
            logger.info(f"Menu: oyun ayarlari duzenleniyor — {game.name}")
            edit_game_ui(game)
            save_games(games)
        elif choice == '3':
            _run_game_winetricks_menu(game, config)
        elif choice == '4':
            _run_external_exe_in_installation(game, config)
        elif choice == '5':
            _run_external_exe_in_game_prefix(game, config)
        elif choice == '6':
            _create_desktop_shortcut(game)
        elif choice == '7':
            logger.info(f"Menu: oyun kaldiriliyor — {game.name}")
            if uninstall_game(games, idx):
                break
        elif choice == 'q':
            break

def _create_desktop_shortcut(game: GameEntry):
    import sys
    # sys.argv[0] gives the script path (esgo_cli.py) when run from terminal
    cli_path = os.path.abspath(sys.argv[0])
    
    # Kısayol dizini: Linux standardı ~/.local/share/applications
    apps_dir = str(applications_dir())
    Path(apps_dir).mkdir(parents=True, exist_ok=True)
    
    desktop_file_path = str(Path(apps_dir) / f"esgo_{game.safe_name()}.desktop")
    
    # İkon seçimi (epic veya gog ise kendi ikonları, değilse wine)
    icon = "wine"
    if game.source == "epic":
        icon = "epic-games" # Sistemde varsa çalışır

    def desktop_value(value: str) -> str:
        return str(value).replace("\r", " ").replace("\n", " ").strip()

    def desktop_exec_arg(value: str) -> str:
        cleaned = desktop_value(value)
        return '"' + cleaned.replace("\\", "\\\\").replace('"', '\\"') + '"'
    
    desktop_content = f"""[Desktop Entry]
Name={desktop_value(game.name)}
Comment=ESGO Launcher ile başlatılan oyun
Exec=python3 {desktop_exec_arg(cli_path)} run {desktop_exec_arg(game.name)}
Icon={icon}
Terminal=false
Type=Application
Categories=Game;
Keywords=esgo;game;wine;proton;
"""
    try:
        with open(desktop_file_path, "w", encoding="utf-8") as f:
            f.write(desktop_content)
        # Çalıştırılabilir yap
        os.chmod(desktop_file_path, 0o755)
        print(f"\n[BAŞARILI] Masaüstü kısayolu oluşturuldu!")
        print(f"Yol: {desktop_file_path}")
        print("Artık bu oyunu sisteminizin başlat menüsünden veya uygulama çekmecesinden bulabilirsiniz.")
    except Exception as e:
        print(f"\n[HATA] Kısayol oluşturulamadı: {e}")

def uninstall_game(games: list[GameEntry], idx: int, force: bool = False, delete_files: bool = False) -> bool:
    """Bir oyunu kütüphaneden ve isteğe bağlı olarak diskten siler."""
    if not (0 <= idx < len(games)):
        print("[HATA] Geçersiz oyun numarası.")
        return False
        
    game = games[idx]
    config = load_config()
    
    if not force:
        confirm = input(f"'{game.name}' oyunu kütüphaneden kaldırılacak. Emin misin? (e/H): ").strip().lower()
        if confirm != 'e':
            return False

    # Platform silme desteği (Epic/Amazon vb.)
    if game.source == "epic":
        from esgo.platforms.epic import EpicPlatform
        try:
            EpicPlatform().uninstall_game(game.platform_id)
        except Exception as e:
            print(f"[UYARI] Platform üzerinden kaldırılamadı: {e}")
    elif game.source == "nile":
        from esgo.platforms.nile import NilePlatform
        try:
            NilePlatform().uninstall_game(game.platform_id)
        except Exception as e:
            print(f"[UYARI] Amazon (Nile) üzerinden kaldırılamadı: {e}")
    elif game.source == "steam":
        from esgo.platforms.steam import SteamPlatform
        try:
            SteamPlatform().uninstall_game(game.platform_id)
        except Exception as e:
            print(f"[UYARI] Steam (Vapor) üzerinden kaldırılamadı: {e}")
    
    # Prefix silme (force varsa veya kullanıcı 'e' derse)
    rm_prefix = 'e' if force else input("Oyunun Prefix (Wine ortamı) klasörü silinsin mi? (e/h): ").strip().lower()
    if rm_prefix == 'e':
        if game.custom_prefix and os.path.exists(game.custom_prefix):
            safe_rmtree(game.custom_prefix)
        elif config.prefix_path:
            p_path = str(Path(config.prefix_path) / game.safe_name())
            if os.path.exists(p_path): 
                safe_rmtree(p_path)
    
    # Oyun Dosyalarını Silme (delete_files True ise veya kullanıcı 'e' derse)
    def clean_str(s): return s.strip(" \n\r\t\"'")
    exe = clean_str(game.exe_path)
    if exe and os.path.exists(exe):
        p_dir = os.path.dirname(exe)
        rm_f = 'h' # Varsayılan
        if delete_files:
            rm_f = 'e'
        elif not force:
            # Sadece etkileşimli modda sor
            rm_f = input(f"Oyun klasörü '{p_dir}' diskten tamamen silinsin mi? (e/h): ").strip().lower()
            
        if rm_f == 'e':
            print(f"[TEMİZLİK] Oyun dosyaları siliniyor: {p_dir}")
            safe_rmtree(p_dir)
        else:
            print(f"[BİLGİ] Oyun dosyaları korundu: {p_dir}")

    games.pop(idx)
    save_games(games)
    print(f"\n[BİLGİ] '{game.name}' başarıyla kütüphaneden kaldırıldı.")
    return True

def _prompt_proton_selection() -> str:
    protons = get_installed_protons()
    print("\n--- Bulunan Proton Sürümleri ---")
    for i, (p_name, p_path) in enumerate(protons):
        print(f"{i+1}) {p_name}")
    print("m) Manuel bir yol gir")
    print("q) Değiştirmeden Çık")
    
    sel = input("\nSeçiminiz: ").strip().lower()
    if sel == 'q':
        return ""
    elif sel == 'm':
        return input("\nYeni Proton Sürüm Yolu: ").strip()
    else:
        try:
            idx = int(sel) - 1
            if 0 <= idx < len(protons):
                return protons[idx][1]
        except ValueError:
            # Sayı değilse de aynı geçersiz-seçim mesajına düşülür.
            pass
    print("Geçersiz seçim.")
    return ""

def _apply_preset_to_game(game: GameEntry) -> None:
    """
    Kullanıcıdan preset seçimi alarak oyuna uygular.

    Preset yoksa bilgi mesajı gösterir; seçilen preset'in env_vars,
    winetricks ve arguments alanları oyunun mevcut değerlerine eklenir.

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.
    """
    from esgo.core.presets_manager import PresetsManager

    pm = PresetsManager()
    presets = pm.get_all()
    if not presets:
        print("\n[BİLGİ] Ayarlar menüsünden öncelikle bir 'Hazır Ayar' profili oluşturmanız gerekiyor.")
        return
    print("\n--- Kayıtlı Hazır Ayarlar ---")
    preset_list = list(presets.items())
    for i, (p_name, _) in enumerate(preset_list, 1):
        print(f"{i}) {p_name}")
    sel = input("Uygulamak istediğiniz şablonun numarasını girin (İptal için Enter): ").strip()
    if sel.isdigit() and 1 <= int(sel) <= len(preset_list):
        selected_preset = preset_list[int(sel) - 1][1]
        if selected_preset.get("env_vars"):
            game.env_vars = (game.env_vars + " " + selected_preset["env_vars"]).strip() if game.env_vars else selected_preset["env_vars"]
            print(f" -> Çevre değişkenleri eklendi: {selected_preset['env_vars']}")
        if selected_preset.get("winetricks"):
            game.winetricks = (game.winetricks + " " + selected_preset["winetricks"]).strip() if game.winetricks else selected_preset["winetricks"]
            print(f" -> Winetricks eklendi: {selected_preset['winetricks']}")
        if selected_preset.get("arguments"):
            game.arguments = (game.arguments + " " + selected_preset["arguments"]).strip() if game.arguments else selected_preset["arguments"]
            print(f" -> Argümanlar eklendi: {selected_preset['arguments']}")
        print("\n[BAŞARILI] Şablon oyun ayarlarına başarıyla uygulandı!")
    else:
        print("İşlem iptal edildi.")


def _select_launch_method(game: GameEntry) -> None:
    """
    Oyun için başlatma yöntemi (native / umu-run / global) seçimini yönetir.

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.
    """
    print(f"\n--- {_t('game_launch_method')} ---")
    print(f"1) {_t('game_launch_method_global')}")
    print(f"2) {_t('settings_launch_method_native')}")
    print(f"3) {_t('settings_launch_method_umurun')}")
    print(f"q) {_t('cancel')}")
    method_sel = input(f"\n{_t('choice')}: ").strip().lower()
    if method_sel == "1":
        game.custom_launch_method = ""
        print(f"[{_t('info')}] {_t('game_launch_method_global')}")
    elif method_sel == "2":
        game.custom_launch_method = "native"
        print(f"[{_t('info')}] {_t('settings_launch_method_changed').format(method=_t('settings_launch_method_native'))}")
    elif method_sel == "3":
        import shutil

        if shutil.which("umu-run"):
            game.custom_launch_method = "umu-run"
            print(f"[{_t('info')}] {_t('settings_launch_method_changed').format(method=_t('settings_launch_method_umurun'))}")
        else:
            print(f"[{_t('warning')}] {_t('settings_umurun_not_found')}")


def _edit_dll_overrides(game: GameEntry) -> None:
    """
    DLL override listesinin interaktif düzenlenmesini sağlar.

    Yaygın DLL'ler için (dinput8, dsound, d3d9 vb.) hazır kurallar ve
    manuel düzenleme seçenekleri sunar.

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.
    """
    while True:
        print("\n--- DLL Overrides Yönetimi ---")
        print(f"Mevcut Tam Liste: {game.dll_overrides or 'Boş'}")
        print("\nÖnerilen Kütüphaneler:")
        common_dlls = ["dinput8", "dsound", "d3d9", "d3d11", "dxgi", "xaudio2_7"]
        for i, d in enumerate(common_dlls, 1):
            status = "YOK"
            if d in game.dll_overrides:
                match = re.search(f"{d}=([^, ]+)", game.dll_overrides)
                status = match.group(1) if match else "Özel"
            print(f"{i}) {d} [{status}]")
        print("\nm) Manuel kural ekle/düzenle")
        print("c) Tüm override listesini temizle")
        print("q) Geri Dön")
        d_sel = input("\nİşlem seçin: ").strip().lower()
        if d_sel == "q":
            break
        elif d_sel == "c":
            game.dll_overrides = ""
            print("Liste temizlendi.")
        elif d_sel == "m":
            game.dll_overrides = input("Tam kuralı girin (Örn: dinput8=n,b;dsound=n): ").strip()
        elif d_sel.isdigit() and 1 <= int(d_sel) <= len(common_dlls):
            target_dll = common_dlls[int(d_sel) - 1]
            print(f"\n[{target_dll}] İçin Kural Seçin:")
            print("1) Native, Builtin (n,b) - Modlar için önerilen")
            print("2) Builtin, Native (b,n)")
            print("3) Sadece Native (n)")
            print("4) Devre Dışı Bırak (disable)")
            print("5) Kuralı Kaldır")
            r_sel = input("Seçim: ").strip()
            rule = ""
            if r_sel == "1":
                rule = "n,b"
            elif r_sel == "2":
                rule = "b,n"
            elif r_sel == "3":
                rule = "n"
            elif r_sel == "4":
                rule = "d"
            game.dll_overrides = re.sub(f"{target_dll}=[^; ]*;?", "", game.dll_overrides).strip("; ")
            if rule:
                separator = ";" if game.dll_overrides else ""
                game.dll_overrides = f"{game.dll_overrides}{separator}{target_dll}={rule}"
            print(f"[{target_dll}] kuralı güncellendi.")


def _normalize_dll_overrides(game: GameEntry) -> None:
    """
    DLL override ayraçlarını Wine standardına (`;`) normalize eder.

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.

    Returns:
        None
    """
    if game.dll_overrides:
        game.dll_overrides = re.sub(r"(?<=[nbd]),(?=[a-zA-Z0-9_]+=)", ";", game.dll_overrides)
        game.dll_overrides = game.dll_overrides.strip("; ").replace(";;", ";")


def _warn_if_missing(path: str, what: str) -> bool:
    """
    Yol diskte yoksa uyarır; işlemi engellemez (takılı olmayan disk toleransı).

    Args:
        path (str): Kontrol edilecek yol.
        what (str): Uyarıda görünecek alan adı.

    Returns:
        bool: Yol mevcutsa (veya boşsa) True, eksikse False.
    """
    if path and not os.path.exists(path):
        print(f"[UYARI] {what} bulunamadı: {path}")
        print("        (Disk takılı değilse görmezden gelin.)")
        return False
    return True


def _compat_display_menu(game: GameEntry) -> None:
    """
    Görüntü grubu ayarlarını yönetir (sanal masaüstü, Gamescope, HUD).

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.

    Returns:
        None: Kullanıcı 'q' ile dönene kadar döngüde kalır.
    """
    while True:
        print(f"\n--- {game.name} Görüntü ---")
        print(f"1) Sanal Masaüstü: {'[AÇIK]' if game.use_virtual_desktop else '[KAPALI]'}")
        print(f"2) Masaüstü Çözünürlüğü: {game.virtual_desktop_res}")
        print(f"3) Gamescope (Gelişmiş Çözünürlük/FSR): {'[AÇIK]' if getattr(game, 'use_gamescope', False) else '[KAPALI]'}")
        print(f"4) Gamescope Çözünürlüğü: {getattr(game, 'gamescope_res', '1920x1080')}")
        print(f"5) DXVK Ekran Göstergesi (HUD): {'[AÇIK]' if getattr(game, 'use_dxvk_hud', False) else '[KAPALI]'}")
        print(f"6) DLSS / FSR / NVAPI Upscaling: {'[AÇIK]' if getattr(game, 'use_upscaling', False) else '[KAPALI]'}")
        print(f"7) DXVK Kapat (Wined3D): {'[AÇIK]' if game.use_wined3d else '[KAPALI]'}")
        print(f"8) X11 Zorla (Wayland Kapat): {'[AÇIK]' if game.force_x11 else '[KAPALI]'}")
        print("q) Geri Dön")
        print(f"({_t('help_hint')}: esgo help sanal-masaustu, esgo help gamescope)")
        sub = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        if sub == '1':
            game.use_virtual_desktop = not game.use_virtual_desktop
        elif sub == '2':
            game.virtual_desktop_res = input("Masaüstü çözünürlüğü (Örn: 1024x768): ").strip() or "1280x720"
        elif sub == '3':
            game.use_gamescope = not getattr(game, "use_gamescope", False)
        elif sub == '4':
            game.gamescope_res = input("Gamescope çözünürlüğü (Örn: 1920x1080): ").strip() or "1920x1080"
        elif sub == '5':
            game.use_dxvk_hud = not getattr(game, "use_dxvk_hud", False)
        elif sub == '6':
            game.use_upscaling = not getattr(game, "use_upscaling", False)
        elif sub == '7':
            game.use_wined3d = not game.use_wined3d
        elif sub == '8':
            game.force_x11 = not game.force_x11
        elif sub == 'q':
            break
        else:
            print("Geçersiz seçim.")


def _compat_wine_menu(game: GameEntry, config: EsgoConfig) -> None:
    """
    Wine uyumluluk grubu ayarlarını yönetir (prefix, DLL, Winetricks).

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.
        config (EsgoConfig): Global ayarlar (winecfg için prefix çözümlemede).

    Returns:
        None: Kullanıcı 'q' ile dönene kadar döngüde kalır.
    """
    while True:
        print(f"\n--- {game.name} Uyumluluk (Wine) ---")
        print(f"1) 32-bit Prefix Zorla (Sadece Çok Eski Oyunlar İçin): {'[AÇIK]' if game.use_win32_prefix else '[KAPALI]'}")
        print(f"2) DLL Overrides: {game.dll_overrides.strip(', ') or 'Yok'}")
        print(f"3) Winetricks: {game.winetricks or 'Yok (Sürekli kurulum)'}")
        print("4) Winecfg Aç")
        print(f"5) Esync/Fsync Kapat: {'[AÇIK]' if game.disable_esync else '[KAPALI]'}")
        print(f"6) Windows XP Modu: {'[AÇIK]' if game.force_winxp else '[KAPALI]'}")
        print("q) Geri Dön")
        print(f"({_t('help_hint')}: esgo help dll, esgo help winetricks)")
        sub = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        if sub == '1':
            game.use_win32_prefix = not game.use_win32_prefix
            if game.use_win32_prefix:
                print("\n[ÖNEMLİ] 32-bit moduna geçildi. Değişikliğin etkili olması için")
                print("bir sonraki çalıştırmada '--prefixclear' kullanmalısınız!")
                input("Devam etmek için Enter...")
        elif sub == '2':
            _edit_dll_overrides(game)
        elif sub == '3':
            game.winetricks = input("Oyun ile başlatılacak kalıcı paketler (Zorunlu değilse boş bırakın): ").strip() or game.winetricks
        elif sub == '4':
            from esgo.runners.executor import run_in_game_prefix

            print("\n[BİLGİ] Winecfg başlatılıyor...")
            run_in_game_prefix(game, "winecfg", config)
        elif sub == '5':
            game.disable_esync = not game.disable_esync
        elif sub == '6':
            game.force_winxp = not game.force_winxp
            if game.force_winxp:
                print("\n[BİLGİ] Windows XP uyumluluk modu aktif. Temiz başlangıç için")
                print("'--prefixclear' kullanılması önerilir.")
                input("Devam etmek için Enter...")
        elif sub == 'q':
            break
        else:
            print("Geçersiz seçim.")


def _compat_perf_menu(game: GameEntry) -> None:
    """
    Performans grubu ayarlarını yönetir (FPS, Gamemode, ortam değişkenleri).

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.

    Returns:
        None: Kullanıcı 'q' ile dönene kadar döngüde kalır.
    """
    while True:
        print(f"\n--- {game.name} Performans ---")
        print(f"1) FPS Sınırlandırıcı: {getattr(game, 'fps_limit', '') or 'Yok'}")
        print(f"2) Gamemode: {'[AÇIK]' if game.use_gamemode else '[KAPALI]'}")
        print(f"3) Mangohud: {'[AÇIK]' if game.use_mangohud else '[KAPALI]'}")
        print(f"4) Tek Çekirdek Modu (CPU 0): {'[AÇIK]' if game.use_single_core else '[KAPALI]'}")
        print(f"5) Çevre Değişkenleri: {game.env_vars or 'Yok'}")
        print(f"6) Parametreler: {game.arguments or 'Yok'}")
        print("q) Geri Dön")
        print(f"({_t('help_hint')}: esgo help gamemode, esgo help arguments)")
        sub = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        if sub == '1':
            game.fps_limit = input("Maksimum FPS Sınırı (Kapatmak için boş bırakın, Örn: 60): ").strip()
        elif sub == '2':
            game.use_gamemode = not game.use_gamemode
        elif sub == '3':
            game.use_mangohud = not game.use_mangohud
        elif sub == '4':
            game.use_single_core = not game.use_single_core
        elif sub == '5':
            print(f"Mevcut Değişkenler: {game.env_vars or 'Yok'}")
            print("Örnek kullanım: DXVK_HUD=1 MANGOHUD=1")
            game.env_vars = input("Yeni çevre değişkenleri (Temizlemek için Enter): ").strip()
        elif sub == '6':
            print(f"Mevcut Argümanlar: {game.arguments or 'Yok'}")
            game.arguments = input("Yeni argümanlar (Temizlemek için Enter): ").strip()
        elif sub == 'q':
            break
        else:
            print("Geçersiz seçim.")


def _edit_compat_menu(game: GameEntry, config: EsgoConfig) -> None:
    """
    Uyumluluk ve performans grup menüsünü yönetir.

    Görüntü, Wine uyumluluk ve Performans alt menülerine yönlendirir;
    kayıt dışarıda (`edit_game_ui` dönüşünde) yapılır.

    Args:
        game (GameEntry): Güncellenecek oyun nesnesi.
        config (EsgoConfig): Global ayarlar (wine alt menüsüne devredilir).

    Returns:
        None: Kullanıcı 'q' ile dönene kadar döngüde kalır.
    """
    while True:
        _normalize_dll_overrides(game)
        print(f"\n--- {game.name} Uyumluluk ve Performans ---")
        print("[UYARI] Ayarları kaydetmek için 'q' ile geri dönmelisiniz!")
        print(f"1) {_t('compat_group_display')}")
        print(f"2) {_t('compat_group_wine')}")
        print(f"3) {_t('compat_group_perf')}")
        print("q) Geri Dön")
        sub_ans = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        if sub_ans == '1':
            _compat_display_menu(game)
        elif sub_ans == '2':
            _compat_wine_menu(game, config)
        elif sub_ans == '3':
            _compat_perf_menu(game)
        elif sub_ans == 'q':
            break
        else:
            print("Geçersiz seçim.")


def edit_game_ui(game: GameEntry) -> None:
    """
    Oyun düzenleme ana menüsünü yönetir.

    Temel alanları (EXE, isim, prefix, proton, launch method) doğrudan işler;
    preset ve uyumluluk alt menülerini yardımcı fonksiyonlara devreder
    (`_apply_preset_to_game`, `_select_launch_method`, `_edit_compat_menu`).

    Args:
        game (GameEntry): Düzenlenecek oyun nesnesi (yerinde güncellenir).

    Returns:
        None: Kullanıcı 'q' ile çıkana kadar döngüde kalır.
    """
    while True:
        print(f"\n--- {game.name} Ayarlarını Düzenle ---")
        if game.source == "manual":
            print(f"1) EXE Yolu: {game.exe_path}")
        else:
            print(f"1) İzlenecek EXE Yolu: {game.exe_path}")
            print(f"P) Platform ID ({game.source.upper()}): {game.platform_id}")
            if game.source == "epic":
                print(f"O) Çevrimdışı (Offline) Mod: {'[AÇIK]' if getattr(game, 'epic_offline', False) else '[KAPALI]'}")
        print("2) Hazır Ayar (Profil) Uygula")
        print(f"3) İsim: {game.name}")
        config = load_config()
        effective_prefix = game.custom_prefix
        if not effective_prefix and config.prefix_path:
            effective_prefix = str(Path(config.prefix_path) / game.safe_name())
        display_prefix = effective_prefix
        if not display_prefix:
            display_prefix = "Platform Yönetiminde (Legendary/Heroic vb.)" if game.source != "manual" else "Sistem Varsayılanı"
        print(f"4) Prefix Yolu: {display_prefix}")
        print(f"5) Proton Sürümü: {game.custom_wine or 'ESGO / Sistem Varsayılanı'}")
        print(f"6) UMU ID: {game.umu_id or 'Otomatik'}")
        launch_method_display = game.custom_launch_method or _t("game_launch_method_global")
        if game.custom_launch_method == "native":
            launch_method_display = _t("settings_launch_method_native")
        elif game.custom_launch_method == "umu-run":
            launch_method_display = _t("settings_launch_method_umurun")
        print(f"B) {_t('game_launch_method')}: {launch_method_display}")
        print("7) Uyumluluk ve Performans Ayarları")
        print("q) Kaydet ve Geri Dön")
        
        ans = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        
        if ans == 'p' and game.source != "manual":
            print(f"Mevcut Platform ID: {game.platform_id}")
            game.platform_id = input("Yeni Platform ID (Değiştirmemek için Enter): ").strip() or game.platform_id
        elif ans == 'o' and game.source == "epic":
            game.epic_offline = not getattr(game, 'epic_offline', False)

        if ans == '1':
            old_exe = game.exe_path
            val = input("Yeni EXE yolu (Seçmek için 'sec'): ").strip().strip("\"'")
            if val.lower() == 'sec':
                 try:
                     res = run_capture(["zenity", "--file-selection"])
                     if res.returncode == 0: game.exe_path = res.stdout.strip()
                 except (FileNotFoundError, OSError, subprocess.SubprocessError) as e:
                     logger.warning(f"Zenity dosya secici baslatilamadi (edit EXE): {e}")
                     print(f"[UYARI] Grafik dosya seçici açılamadı: {e}")
            elif val:
                 game.exe_path = val
            if game.exe_path and game.exe_path != old_exe:
                _warn_if_missing(game.exe_path, "EXE yolu")
        elif ans == '2':
            _apply_preset_to_game(game)
        elif ans == '3':
            game.name = input("Yeni isim: ").strip() or game.name
        elif ans == '4':
            print(f"Mevcut Prefix: {game.custom_prefix or 'Varsayılan'}")
            new_val = input("Yeni Prefix Yolu (Temizlemek için 'temizle' veya boş bırakın): ").strip().strip("\"'")
            if new_val.lower() == 'temizle':
                game.custom_prefix = ""
                print("Prefix temizlendi.")
            elif new_val:
                game.custom_prefix = new_val
                _warn_if_missing(game.custom_prefix, "Prefix yolu")
        elif ans == '5':
            new_p = _prompt_proton_selection()
            if new_p: 
                game.custom_wine = new_p
            elif new_p == "CLEAR":
                game.custom_wine = ""
        elif ans == '6':
            print(f"Mevcut UMU ID: {game.umu_id or 'Yok'}")
            game.umu_id = input("Yeni UMU ID (Steam AppID veya UMU-DB ID): ").strip()
        elif ans == 'b':
            _select_launch_method(game)
        elif ans == '7':
            _edit_compat_menu(game, config)
        elif ans == 'q':
            break
        else:
            print("Geçersiz seçim.")

def menu_add_game_manual(games: list[GameEntry]):
    print(f"\n--- {_t('setup_wizard_title')} ---")
    name = input(f"{_t('setup_name_prompt')}: ").strip()
    if not name:
        print(_t('setup_name_error'))
        return
        
    # 1. AŞAMA: GENEL ORTAM AYARLARI (Önce Prefix ve Wine belirlenmeli)
    print(f"\n{_t('setup_stage_1')}")

    custom_wine = _prompt_proton_selection()
        
    custom_prefix = input("Özel Prefix Yolu (Oyunun tüm dosyaları burada tutulacak. Boşsa otomatik): ").strip().strip("\"'")
    winetricks_pre = input("Kurulum/Başlatma öncesi çalıştırılacak Winetricks paketleri (Örn: d3d11 vcrun2015): ").strip()

    config = load_config()

    # 2. AŞAMA: KURULUM (OPSİYONEL)
    print(f"\n{_t('setup_stage_2_full')}")
    setup_input = input(f"{_t('setup_path_prompt')} (sec/s, {_t('cancel')}: Enter): ").strip().strip("\"'")
    
    setup_path = ""
    if setup_input.lower() in ['sec', 's']:
        try:
            res = run_capture(["zenity", "--file-selection", "--title=Kurulum Dosyasını Seç"])
            if res.returncode == 0: setup_path = res.stdout.strip()
        except (FileNotFoundError, OSError, subprocess.SubprocessError) as e:
            logger.warning(f"Zenity dosya secici baslatilamadi (setup): {e}")
            print(f"[UYARI] Grafik dosya seçici açılamadı: {e}")
            setup_path = input("Dosya Yolu: ").strip().strip("\"'")
    else:
        setup_path = setup_input

    if setup_path:
        _warn_if_missing(setup_path, "Kurulum dosyası")
        print(f"\n[SİSTEM] Kurulum belirlenen ortamda başlatılıyor: {setup_path}")
        from esgo.runners.executor import launch_game
        temp_game = GameEntry(name=name, exe_path=setup_path, custom_wine=custom_wine, custom_prefix=custom_prefix, winetricks=winetricks_pre)
        
        if winetricks_pre:
            from esgo.runners.winetricks_mgr import run_winetricks
            pre_p = custom_prefix or (str(Path(config.prefix_path) / temp_game.safe_name()) if config.prefix_path else "")
            pre_w = custom_wine or config.proton_path
            print(f"[Winetricks] Ön hazırlık yapılıyor: {winetricks_pre}")
            run_winetricks(pre_p, pre_w, packages=winetricks_pre.split())

        launch_game(temp_game, config, is_patch=True)
        print("\n--- Kurulum İşlemi Tamamlandı ---")

    # 3. AŞAMA: ASIL OYUN EXE (MANDATORY)
    print(f"\n{_t('setup_stage_3_full')}")
    exe_input = input(f"{_t('setup_path_prompt')}: ").strip().strip("\"'")
    
    final_exe = ""
    if exe_input.lower() in ['sec', 's']:
        try:
            res = run_capture(["zenity", "--file-selection", "--title=Asıl Oyun EXE Dosyasını Seç"])
            if res.returncode == 0: final_exe = res.stdout.strip()
            else: final_exe = setup_path # İptal edilirse setup yolunu kalsın (hata için)
        except (FileNotFoundError, OSError, subprocess.SubprocessError) as e:
            logger.warning(f"Zenity dosya secici baslatilamadi (final EXE): {e}")
            print(f"[UYARI] Grafik dosya seçici açılamadı: {e}")
            final_exe = input("Dosya Yolu: ").strip().strip("\"'")
    else:
        final_exe = exe_input

    if not final_exe:
        print("[HATA] Oyun .exe yolu belirtilmedi. İşlem iptal ediliyor.")
        return

    _warn_if_missing(final_exe, "Oyun EXE")

    new_game = GameEntry(
        name=name,
        exe_path=final_exe,
        custom_wine=custom_wine,
        custom_prefix=custom_prefix,
        winetricks=winetricks_pre,
        source="manual"
    )
    games.append(new_game)
    save_games(games)
    print(f"\n[MÜKEMMEL] '{name}' {_t('manual_add_success')}")

def import_all_games(games: list[GameEntry]) -> None:
    """
    Kurulu Epic Games ve GOG oyunlarını tek adımda ESGO kütüphanesine aktarır.

    Önce Legendary taraması (`import_epic_games`), ardından gogdl taraması
    (`import_gog_games`) çalışır; her ikisi de verilen listeyi yerinde günceller
    ve sonucu diske yazar.

    Args:
        games (list[GameEntry]): Mevcut ESGO oyun listesi (yerinde güncellenir).

    Returns:
        None
    """
    import_epic_games(games)
    import_gog_games(games)
    import_steam_games(games)


def import_epic_games(games: list[GameEntry]) -> None:
    """
    Legendary üzerinden kurulu Epic Games oyunlarını ESGO kütüphanesine aktarır.

    Her kayıt için `install_path / executable` yolunun diskte gerçekten var
    olduğu doğrulanır; bulunamayan kayıtlar uyarıyla atlanır. Windows manifest
    kaynaklı harf büyüklüğü farkları (`redprelauncher.exe` / `REDprelauncher.exe`)
    `_resolve_case_insensitive_exe` ile tolere edilir.

    Args:
        games (list[GameEntry]): Mevcut ESGO oyun listesi (yerinde güncellenir).

    Returns:
        None: Sonuçlar `save_games` ile diske yazılır, ekrana özet basılır.
    """
    from esgo.platforms.epic import EpicPlatform
    epic = EpicPlatform()
    logger.info("Epic oyunlari iceri aktariliyor...")
    print(_t('scanning_epic'))
    installed_list = epic.get_installed_games()
    
    if not installed_list:
        print("Legendary uzerinden kurulmus herhangi bir oyun bulunamadi.")
        return
        
    count = 0
    skipped_missing = 0
    existing_paths = [g.exe_path for g in games]
    
    for g in installed_list:
        title = g.get('title')
        app_name = g.get('app_name')
        install_path = g.get('path')
        exe = g.get('exe')
        
        if not exe or not install_path: 
            continue
            
        if not _is_safe_install_path(install_path):
            print(f"[UYARI] Güvenli olmayan kurulum yolu atlandı: {install_path}")
            continue

        candidate_exe = os.path.normpath(str(Path(install_path) / exe))

        full_exe = _resolve_case_insensitive_exe(candidate_exe)
        if full_exe is None:
            skipped_missing += 1
            print(f"[UYARI] Dosya bulunamadığı için atlandı: {title} ({candidate_exe})")
            continue
        
        # Eğer aynı path ekliyse veya platform_id ekliyse es geç
        if full_exe in existing_paths or any(eg.platform_id == app_name for eg in games):
            continue
            
        new_game = GameEntry(
            name=title,
            exe_path=full_exe,
            source="epic",
            platform_id=app_name,
            custom_prefix=g.get('prefix', ''),
            custom_wine=g.get('wine', '')
        )
        games.append(new_game)
        count += 1
        
    if count > 0:
        save_games(games)
        print(f"\n[BAŞARILI] {count} {_t('import_success')}")
    else:
        print("\n[BİLGİ] Yeni oyun bulunamadı (Zaten eklenmiş olabilir).")
    if skipped_missing:
        print(f"[BİLGİ] {skipped_missing} Legendary kaydı dosyası bulunamadığı için içe aktarılmadı.")


def import_gog_games(games: list[GameEntry]):
    from esgo.platforms.gog import GogPlatform

    gog = GogPlatform()
    logger.info("GOG oyunlari iceri aktariliyor...")
    print("\n[GOG] Kurulu oyunlar taranıyor...")
    installed_list = gog.get_installed_games()

    if not installed_list:
        print("[BİLGİ] gogdl ile içe aktarılabilecek kurulu GOG oyunu bulunamadı.")
        return

    count = 0
    skipped_missing = 0
    existing_paths = {os.path.normpath(g.exe_path) for g in games if g.exe_path}
    existing_ids = {g.platform_id for g in games if g.source == "gog" and g.platform_id}

    for g in installed_list:
        title = g.get("title") or g.get("app_name") or "GOG Oyunu"
        app_name = str(g.get("app_name") or "")
        exe = g.get("exe") or ""
        install_path = g.get("path") or ""

        if not exe:
            skipped_missing += 1
            print(f"[UYARI] EXE bulunamadığı için atlandı: {title}")
            continue

        if not _is_safe_install_path(install_path):
            print(f"[UYARI] Güvenli olmayan kurulum yolu atlandı: {install_path}")
            continue

        full_exe = os.path.normpath(exe if os.path.isabs(exe) else str(Path(install_path) / exe))
        if not os.path.exists(full_exe):
            skipped_missing += 1
            print(f"[UYARI] Dosya bulunamadığı için atlandı: {title} ({full_exe})")
            continue

        if full_exe in existing_paths or (app_name and app_name in existing_ids):
            continue

        new_game = GameEntry(
            name=title,
            exe_path=full_exe,
            source="gog",
            platform_id=app_name,
            custom_prefix=g.get("prefix", ""),
            custom_wine=g.get("wine", ""),
        )
        games.append(new_game)
        existing_paths.add(full_exe)
        if app_name:
            existing_ids.add(app_name)
        count += 1

    if count > 0:
        save_games(games)
        print(f"\n[BAŞARILI] {count} GOG oyunu içe aktarıldı.")
    else:
        print("\n[BİLGİ] Yeni GOG oyunu bulunamadı (zaten eklenmiş olabilir).")
    if skipped_missing:
        print(f"[BİLGİ] {skipped_missing} GOG kaydı EXE dosyası bulunamadığı için içe aktarılmadı.")


def import_steam_games(games: list[GameEntry]) -> None:
    """
    Vapor üzerinden kurulu Steam oyunlarını ESGO kütüphanesine aktarır.

    Steam oyunları vapor üzerinden başlatıldığı için `exe_path` boş kalır;
    başlatma `vapor launch <appid>` ile yapılır (bkz. runners/executor).

    Args:
        games (list[GameEntry]): Mevcut ESGO oyun listesi (yerinde güncellenir).

    Returns:
        None: Sonuçlar `save_games` ile diske yazılır, ekrana özet basılır.
    """
    from esgo.platforms.steam import SteamPlatform

    steam = SteamPlatform()
    logger.info("Steam oyunlari iceri aktariliyor...")
    print(_t('scanning_steam'))
    installed_list = steam.get_installed_games()

    if not installed_list:
        print("[BİLGİ] vapor üzerinden kurulu Steam oyunu bulunamadı.")
        return

    count = 0
    existing_ids = {g.platform_id for g in games if g.source == "steam"}

    for g in installed_list:
        app_name = g.get('app_name')
        title = g.get('title')
        if not app_name or app_name in existing_ids:
            continue

        games.append(
            GameEntry(
                name=title or app_name,
                exe_path="",
                source="steam",
                platform_id=app_name,
                custom_prefix="",
                custom_wine="",
            )
        )
        existing_ids.add(app_name)
        count += 1

    if count > 0:
        save_games(games)
        print(f"\n[BAŞARILI] {count} Steam oyunu içe aktarıldı.")
    else:
        print("\n[BİLGİ] Yeni Steam oyunu bulunamadı (zaten eklenmiş olabilir).")
