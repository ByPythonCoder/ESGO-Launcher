import os
import re
import sys
import subprocess
from copy import copy
from esgo.core import logger
from esgo.core.library import load_games, save_games
from esgo.models.game_model import GameEntry
from esgo.runners.executor import launch_game
from esgo.core.config import load_config
from esgo.core.file_utils import safe_rmtree
from esgo.runners.proton_finder import get_installed_protons
from esgo.core.i18n import _t
from esgo.core.cli_utils import get_single_char, get_number_or_q


def _is_safe_install_path(install_path: str) -> bool:
    """Platform araçlarından gelen kurulum yolunun güvenli olduğunu doğrular."""
    if not install_path:
        return True
    real = os.path.realpath(install_path)
    home = os.path.realpath(os.path.expanduser("~"))
    return real.startswith(home) or real.startswith("/mnt") or real.startswith("/media")

def menu_installed_games():
    """Yüklü oyunların listeleneceği, çalıştırılacağı veya ekleneceği alt menü."""
    # Oyun listesini bir kez yükle; ekle/sil sonrasında tekrar yükle
    games = load_games()
    while True:
        print(f"\n=== {_t('menu_installed_games')} ===")
        print(f"1) {_t('list_and_manage')}")
        print(f"2) {_t('btn_add_manual')}")
        print(f"3) {_t('btn_import_epic')}")
        print("4) GOG oyunlarını içe aktar")
        print(f"q) {_t('menu_back')}")
        
        choice = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        
        if choice == '1':
            _list_and_manage_games(games)
        elif choice == '2':
            menu_add_game_manual(games)
            games = load_games()  # Manuel ekleme sonrası yenile
        elif choice == '3':
            import_epic_games(games)
            games = load_games()  # Epic import sonrası yenile
        elif choice == '4':
            import_gog_games(games)
            games = load_games()  # GOG import sonrası yenile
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

def _game_actions_menu(games: list[GameEntry], idx: int):
    game = games[idx]
    config = load_config()
    while True:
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
            from esgo.runners.winetricks_mgr import is_winetricks_available, run_winetricks
            if not is_winetricks_available():
                print("\n[HATA] Winetricks sistemde bulunamadı.")
                continue
                
            prefix = game.custom_prefix or (os.path.join(config.prefix_path, game.safe_name()) if config.prefix_path else "")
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
        elif choice == '4':
            logger.info(f"Menu: harici exe (installation) — {game.name}")
            try:
                print(f"\n[BİLGİ] Çalıştırılacak EXE'yi seçin...")
                res = subprocess.run(["zenity", "--file-selection", "--title=Çalıştırılacak EXE'yi seç"], capture_output=True, text=True)
                if res.returncode == 0:
                    ext_exe = res.stdout.strip()
                    if ext_exe:
                        from esgo.runners.executor import run_in_installation_prefix
                        run_in_installation_prefix(ext_exe, config)
            except Exception:
                path = input("EXE yolu: ").strip().strip("\"'")
                if path:
                    from esgo.runners.executor import run_in_installation_prefix
                    run_in_installation_prefix(path, config)
        elif choice == '5':
            logger.info(f"Menu: oyun prefix'inde exe calistir — {game.name}")
            try:
                print(f"\n[BİLGİ] Çalıştırılacak EXE'yi seçin...")
                res = subprocess.run(["zenity", "--file-selection", "--title=Çalıştırılacak EXE'yi seç"], capture_output=True, text=True)
                if res.returncode == 0:
                    ext_exe = res.stdout.strip()
                    if ext_exe:
                        from esgo.runners.executor import run_in_game_prefix
                        run_in_game_prefix(game, ext_exe, config)
            except Exception:
                path = input("EXE yolu: ").strip().strip("\"'")
                if path:
                    from esgo.runners.executor import run_in_game_prefix
                    run_in_game_prefix(game, path, config)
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
    apps_dir = os.path.expanduser("~/.local/share/applications")
    os.makedirs(apps_dir, exist_ok=True)
    
    desktop_file_path = os.path.join(apps_dir, f"esgo_{game.safe_name()}.desktop")
    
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
    
    # Prefix silme (force varsa veya kullanıcı 'e' derse)
    rm_prefix = 'e' if force else input("Oyunun Prefix (Wine ortamı) klasörü silinsin mi? (e/h): ").strip().lower()
    if rm_prefix == 'e':
        if game.custom_prefix and os.path.exists(game.custom_prefix):
            safe_rmtree(game.custom_prefix)
        elif config.prefix_path:
            p_path = os.path.join(config.prefix_path, game.safe_name())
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
            pass
    print("Geçersiz seçim.")
    return ""

def edit_game_ui(game: GameEntry):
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
            effective_prefix = os.path.join(config.prefix_path, game.safe_name())
        display_prefix = effective_prefix
        if not display_prefix:
            display_prefix = 'Platform Yönetiminde (Legendary/Heroic vb.)' if game.source != "manual" else 'Sistem Varsayılanı'
            
        print(f"4) Prefix Yolu: {display_prefix}")
        print(f"5) Proton Sürümü: {game.custom_wine or 'ESGO / Sistem Varsayılanı'}")
        print(f"6) UMU ID: {game.umu_id or 'Otomatik'}")
        print("7) Uyumluluk ve Performans Ayarları")
        print("q) Kaydet ve Geri Dön")
        
        ans = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
        
        if ans == 'p' and game.source != "manual":
            print(f"Mevcut Platform ID: {game.platform_id}")
            game.platform_id = input("Yeni Platform ID (Değiştirmemek için Enter): ").strip() or game.platform_id
        elif ans == 'o' and game.source == "epic":
            game.epic_offline = not getattr(game, 'epic_offline', False)

        if ans == '1':
            val = input("Yeni EXE yolu (Seçmek için 'sec'): ").strip().strip("\"'")
            if val.lower() == 'sec':
                 try:
                     res = subprocess.run(["zenity", "--file-selection"], capture_output=True, text=True)
                     if res.returncode == 0: game.exe_path = res.stdout.strip()
                 except Exception: pass
            elif val:
                 game.exe_path = val
        elif ans == '2':
            from esgo.core.presets_manager import PresetsManager
            pm = PresetsManager()
            presets = pm.get_all()
            if not presets:
                print("\n[BİLGİ] Ayarlar menüsünden öncelikle bir 'Hazır Ayar' profili oluşturmanız gerekiyor.")
            else:
                print("\n--- Kayıtlı Hazır Ayarlar ---")
                preset_list = list(presets.items())
                for i, (p_name, p_data) in enumerate(preset_list, 1):
                    print(f"{i}) {p_name}")
                
                sel = input("Uygulamak istediğiniz şablonun numarasını girin (İptal için Enter): ").strip()
                if sel.isdigit() and 1 <= int(sel) <= len(preset_list):
                    selected_preset = preset_list[int(sel)-1][1]
                    
                    if selected_preset.get('env_vars'):
                        game.env_vars = (game.env_vars + " " + selected_preset['env_vars']).strip() if game.env_vars else selected_preset['env_vars']
                        print(f" -> Çevre değişkenleri eklendi: {selected_preset['env_vars']}")
                        
                    if selected_preset.get('winetricks'):
                        game.winetricks = (game.winetricks + " " + selected_preset['winetricks']).strip() if game.winetricks else selected_preset['winetricks']
                        print(f" -> Winetricks eklendi: {selected_preset['winetricks']}")
                        
                    if selected_preset.get('arguments'):
                        game.arguments = (game.arguments + " " + selected_preset['arguments']).strip() if game.arguments else selected_preset['arguments']
                        print(f" -> Argümanlar eklendi: {selected_preset['arguments']}")
                        
                    print("\n[BAŞARILI] Şablon oyun ayarlarına başarıyla uygulandı!")
                else:
                    print("İşlem iptal edildi.")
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
        elif ans == '5':
            new_p = _prompt_proton_selection()
            if new_p: 
                game.custom_wine = new_p
            elif new_p == "CLEAR":
                game.custom_wine = ""
        elif ans == '6':
            print(f"Mevcut UMU ID: {game.umu_id or 'Yok'}")
            game.umu_id = input("Yeni UMU ID (Steam AppID veya UMU-DB ID): ").strip()
        elif ans == '7':
            while True:
                print(f"\n--- {game.name} Uyumluluk ve Performans ---")
                print("[UYARI] Ayarları kaydetmek için 'q' ile geri dönmelisiniz!")
                print(f"1) 32-bit Prefix Zorla (Sadece Çok Eski Oyunlar İçin): {'[AÇIK]' if game.use_win32_prefix else '[KAPALI]'}")
                print(f"2) Çevre Değişkenleri: {game.env_vars or 'Yok'}")
                print(f"3) DLL Overrides: {game.dll_overrides.strip(', ') or 'Yok'}")
                print(f"4) DLSS / FSR / NVAPI Upscaling: {'[AÇIK]' if getattr(game, 'use_upscaling', False) else '[KAPALI]'}")
                print(f"5) DXVK Ekran Göstergesi (HUD): {'[AÇIK]' if getattr(game, 'use_dxvk_hud', False) else '[KAPALI]'}")
                print(f"6) DXVK Kapat (Wined3D): {'[AÇIK]' if game.use_wined3d else '[KAPALI]'}")
                print(f"7) Esync/Fsync Kapat: {'[AÇIK]' if game.disable_esync else '[KAPALI]'}")
                print(f"8) FPS Sınırlandırıcı: {getattr(game, 'fps_limit', '') or 'Yok'}")
                print(f"9) Gamemode: {'[AÇIK]' if game.use_gamemode else '[KAPALI]'}")
                print(f"10) Gamescope (Gelişmiş Çözünürlük/FSR): {'[AÇIK]' if getattr(game, 'use_gamescope', False) else '[KAPALI]'}")
                print(f"11) Gamescope Çözünürlüğü: {getattr(game, 'gamescope_res', '1920x1080')}")
                print(f"12) Mangohud: {'[AÇIK]' if game.use_mangohud else '[KAPALI]'}")
                print(f"13) Masaüstü Çözünürlüğü: {game.virtual_desktop_res}")
                print(f"14) Parametreler: {game.arguments or 'Yok'}")
                print(f"15) Sanal Masaüstü: {'[AÇIK]' if game.use_virtual_desktop else '[KAPALI]'}")
                print(f"16) Tek Çekirdek Modu (CPU 0): {'[AÇIK]' if game.use_single_core else '[KAPALI]'}")
                print(f"17) Windows XP Modu: {'[AÇIK]' if game.force_winxp else '[KAPALI]'}")
                print(f"18) Winetricks: {game.winetricks or 'Yok (Sürekli kurulum)'}")
                print(f"19) X11 Zorla (Wayland Kapat): {'[AÇIK]' if game.force_x11 else '[KAPALI]'}")
                print("20) Winecfg Aç")
                print("q) Geri Dön")
                
                # Menü her açıldığında veri temizliği yapalım
                if game.dll_overrides:
                    game.dll_overrides = re.sub(r'(?<=[nbd]),(?=[a-zA-Z0-9_]+=)', ';', game.dll_overrides)
                    game.dll_overrides = game.dll_overrides.strip("; ").replace(";;", ";")

                sub_ans = input("\nDeğiştirmek istediğiniz seçeneği girin: ").strip().lower()
                if sub_ans == '1':
                    game.use_win32_prefix = not game.use_win32_prefix
                    if game.use_win32_prefix:
                        print("\n[ÖNEMLİ] 32-bit moduna geçildi. Değişikliğin etkili olması için")
                        print("bir sonraki çalıştırmada '--prefixclear' kullanmalısınız!")
                        input("Devam etmek için Enter...")
                elif sub_ans == '2':
                    print(f"Mevcut Değişkenler: {game.env_vars or 'Yok'}")
                    print("Örnek kullanım: DXVK_HUD=1 MANGOHUD=1")
                    game.env_vars = input("Yeni çevre değişkenleri (Temizlemek için Enter): ").strip()
                elif sub_ans == '3':
                    while True:
                        print(f"\n--- DLL Overrides Yönetimi ---")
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
                        if d_sel == 'q': break
                        elif d_sel == 'c':
                            game.dll_overrides = ""
                            print("Liste temizlendi.")
                        elif d_sel == 'm':
                            game.dll_overrides = input("Tam kuralı girin (Örn: dinput8=n,b;dsound=n): ").strip()
                        elif d_sel.isdigit() and 1 <= int(d_sel) <= len(common_dlls):
                            target_dll = common_dlls[int(d_sel)-1]
                            print(f"\n[{target_dll}] İçin Kural Seçin:")
                            print("1) Native, Builtin (n,b) - Modlar için önerilen")
                            print("2) Builtin, Native (b,n)")
                            print("3) Sadece Native (n)")
                            print("4) Devre Dışı Bırak (disable)")
                            print("5) Kuralı Kaldır")
                            
                            r_sel = input("Seçim: ").strip()
                            rule = ""
                            if r_sel == '1': rule = "n,b"
                            elif r_sel == '2': rule = "b,n"
                            elif r_sel == '3': rule = "n"
                            elif r_sel == '4': rule = "d"
                            
                            game.dll_overrides = re.sub(f"{target_dll}=[^; ]*;?", "", game.dll_overrides).strip("; ")
                            if rule:
                                separator = ";" if game.dll_overrides else ""
                                game.dll_overrides = f"{game.dll_overrides}{separator}{target_dll}={rule}"
                            print(f"[{target_dll}] kuralı güncellendi.")
                elif sub_ans == '4': game.use_upscaling = not getattr(game, 'use_upscaling', False)
                elif sub_ans == '5': game.use_dxvk_hud = not getattr(game, 'use_dxvk_hud', False)
                elif sub_ans == '6': game.use_wined3d = not game.use_wined3d
                elif sub_ans == '7': game.disable_esync = not game.disable_esync
                elif sub_ans == '8': game.fps_limit = input("Maksimum FPS Sınırı (Kapatmak için boş bırakın, Örn: 60): ").strip()
                elif sub_ans == '9': game.use_gamemode = not game.use_gamemode
                elif sub_ans == '10': game.use_gamescope = not getattr(game, 'use_gamescope', False)
                elif sub_ans == '11': game.gamescope_res = input("Gamescope çözünürlüğü (Örn: 1920x1080): ").strip() or "1920x1080"
                elif sub_ans == '12': game.use_mangohud = not game.use_mangohud
                elif sub_ans == '13': game.virtual_desktop_res = input("Masaüstü çözünürlüğü (Örn: 1024x768): ").strip() or "1280x720"
                elif sub_ans == '14':
                    print(f"Mevcut Argümanlar: {game.arguments or 'Yok'}")
                    game.arguments = input("Yeni argümanlar (Temizlemek için Enter): ").strip()
                elif sub_ans == '15': game.use_virtual_desktop = not game.use_virtual_desktop
                elif sub_ans == '16': game.use_single_core = not game.use_single_core
                elif sub_ans == '17':
                    game.force_winxp = not game.force_winxp
                    if game.force_winxp:
                        print("\n[BİLGİ] Windows XP uyumluluk modu aktif. Temiz başlangıç için")
                        print("'--prefixclear' kullanılması önerilir.")
                        input("Devam etmek için Enter...")
                elif sub_ans == '18':
                    game.winetricks = input("Oyun ile başlatılacak kalıcı paketler (Zorunlu değilse boş bırakın): ").strip() or game.winetricks
                elif sub_ans == '19': game.force_x11 = not game.force_x11
                elif sub_ans == '20':
                    from esgo.runners.executor import run_in_game_prefix
                    print("\n[BİLGİ] Winecfg başlatılıyor...")
                    run_in_game_prefix(game, "winecfg", config)
                elif sub_ans == 'q': break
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
            res = subprocess.run(["zenity", "--file-selection", "--title=Kurulum Dosyasını Seç"], capture_output=True, text=True)
            if res.returncode == 0: setup_path = res.stdout.strip()
        except Exception:
            setup_path = input("Dosya Yolu: ").strip().strip("\"'")
    else:
        setup_path = setup_input

    if setup_path:
        print(f"\n[SİSTEM] Kurulum belirlenen ortamda başlatılıyor: {setup_path}")
        from esgo.runners.executor import launch_game
        temp_game = GameEntry(name=name, exe_path=setup_path, custom_wine=custom_wine, custom_prefix=custom_prefix, winetricks=winetricks_pre)
        
        if winetricks_pre:
            from esgo.runners.winetricks_mgr import run_winetricks
            pre_p = custom_prefix or (os.path.join(config.prefix_path, temp_game.safe_name()) if config.prefix_path else "")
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
            res = subprocess.run(["zenity", "--file-selection", "--title=Asıl Oyun EXE Dosyasını Seç"], capture_output=True, text=True)
            if res.returncode == 0: final_exe = res.stdout.strip()
            else: final_exe = setup_path # İptal edilirse setup yolunu kalsın (hata için)
        except Exception:
            final_exe = input("Dosya Yolu: ").strip().strip("\"'")
    else:
        final_exe = exe_input

    if not final_exe:
        print("[HATA] Oyun .exe yolu belirtilmedi. İşlem iptal ediliyor.")
        return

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

def import_epic_games(games: list[GameEntry]):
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

        full_exe = os.path.normpath(os.path.join(install_path, exe))

        if not os.path.exists(full_exe):
            skipped_missing += 1
            print(f"[UYARI] Dosya bulunamadığı için atlandı: {title} ({full_exe})")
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

        full_exe = os.path.normpath(exe if os.path.isabs(exe) else os.path.join(install_path, exe))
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
