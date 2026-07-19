import os
import re
import glob
import time
import threading
import datetime
import shlex
import subprocess
import shutil
import signal
import psutil
from esgo.models.game_model import GameEntry
from esgo.core.config import EsgoConfig
from esgo.core.file_utils import safe_rmtree
from esgo.core import logger

# D3D override regex — modül düzeyinde derlenerek her oyun başlatımında yeniden derlenmesi önlenir
_D3D_OVERRIDE_RE = re.compile(r"d3d(9|10|11)=[^; ]*;?")
_DLL_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_HAS_TASKSET = shutil.which("taskset") is not None
_HAS_FIREJAIL = shutil.which("firejail") is not None
_HAS_GAMESCOPE = shutil.which("gamescope") is not None
_HAS_GAMEMODERUN = shutil.which("gamemoderun") is not None
_PE_CACHE: dict[str, bool] = {}
_DRY_RUN_ENV_KEYS = (
    "PROTONPATH", "GAMEID", "WINEPREFIX", "WINEESYNC", "WINEFSYNC",
    "STEAM_COMPAT_DATA_PATH", "STEAM_COMPAT_CLIENT_INSTALL_PATH",
    "WINEARCH", "WINEDEBUG", "WINEDLLOVERRIDES", "MANGOHUD", "GAMEMODE",
    "PROTON_USE_WINED3D", "PROTON_NO_ESYNC", "PROTON_NO_FSYNC",
    "DXVK_HUD", "DXVK_FRAME_RATE", "MANGOHUD_CONFIG",
    "WAYLAND_DISPLAY", "XDG_SESSION_TYPE", "SDL_VIDEODRIVER",
    "PROTON_ENABLE_NVAPI", "DXVK_ENABLE_NVAPI", "VKD3D_CONFIG",
    "WINE_FULLSCREEN_FSR",
)


def clean_path(p):
    return p.strip(" \n\r\t\"'") if p else ""


def _is_executable_file(path: str) -> bool:
    return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


def _is_pe_exe(path: str) -> bool:
    """Dosyanın Windows PE (Portable Executable) olup olmadığını MZ imzasıyla kontrol eder."""
    if path in _PE_CACHE:
        return _PE_CACHE[path]
    try:
        with open(path, "rb") as f:
            header = f.read(2)
            result = header == b"MZ"
        _PE_CACHE[path] = result
        return result
    except (OSError, IOError):
        _PE_CACHE[path] = False
        return False


def _apply_user_env(env: dict[str, str], env_vars: str):
    if not env_vars:
        return

    try:
        for part in shlex.split(env_vars):
            if '=' not in part:
                print(f"[UYARI] Geçersiz çevre değişkeni atlandı: {part}")
                continue

            key, value = part.split('=', 1)
            if not _DLL_NAME_RE.fullmatch(key):
                print(f"[UYARI] Geçersiz çevre değişkeni adı atlandı: {key}")
                continue

            env[key] = value
    except ValueError as e:
        print(f"[UYARI] Çevre değişkenleri okunamadı: {e}")


def _print_dry_run(game: GameEntry, cmd: list[str], env: dict[str, str], prefix_path: str, proton_path: str, log_requested: bool):
    tool_display = proton_path or "Legendary varsayılanı"
    print(f"\n[{game.name}] Önizleme modu")
    print(f"Araç    : {tool_display}")
    print(f"Prefix  : {prefix_path}")
    print(f"Log     : {'İstendi, fakat dry-run modunda oluşturulmadı' if log_requested else 'Kapalı'}")
    print(f"Komut   : {shlex.join(cmd)}")

    visible_env = [(key, env[key]) for key in _DRY_RUN_ENV_KEYS if key in env]
    if visible_env:
        print("\nOrtam değişkenleri:")
        for key, value in visible_env:
            print(f"  {key}={value}")

    print("\n[DRY-RUN] Komut çalıştırılmadı; dosya, prefix veya süreç değişikliği yapılmadı.")


_SIGTERM_RECEIVED = False


def _sigterm_handler(signum, frame):
    global _SIGTERM_RECEIVED
    _SIGTERM_RECEIVED = True


def _apply_command_wrappers(cmd: list[str], game: GameEntry) -> list[str]:
    # TEK ÇEKİRDEK MODU (taskset)
    if game.use_single_core:
        if _HAS_TASKSET:
            cmd = ["taskset", "-c", "0"] + cmd
            print("[BİLGİ] Oyun tek çekirdek modunda (CPU 0) başlatılıyor.")
        else:
            print("[UYARI] taskset komutu bulunamadı, tek çekirdek modu atlanıyor.")

    # KORUMALI ALAN (Firejail Sandbox)
    if game.use_sandbox:
        if _HAS_FIREJAIL:
            cmd = ["firejail", "--noprofile", "--caps.drop=all", "--nonewprivs"] + cmd
            print("[BİLGİ] Oyun Sandbox (Firejail İzolasyonu) modunda başlatılıyor.")
        else:
            print("[UYARI] firejail komutu bulunamadı, korumalı alan modu atlanıyor.")

    # GAMESCOPE MİKRO-GÖRÜNTÜLEYİCİSİ
    if game.use_gamescope:
        if _HAS_GAMESCOPE:
            res = game.gamescope_res
            try:
                w, h = res.lower().split('x')
                if not (w.strip().isdigit() and h.strip().isdigit()):
                    raise ValueError("Gamescope çözünürlüğü sayısal değil")
                cmd = ["gamescope", "-W", w.strip(), "-H", h.strip(), "-f", "--"] + cmd
                print(f"[BİLGİ] Oyun Gamescope ile izole tam-ekranda başlatılıyor ({res}).")
            except Exception:
                print(f"[UYARI] Geçersiz Gamescope çözünürlüğü ({res}), atlanıyor.")
        else:
            print("[UYARI] gamescope komutu bulunamadı, özellik atlanıyor.")

    # FERAL GAMEMODE
    if game.use_gamemode:
        if _HAS_GAMEMODERUN:
            cmd = ["gamemoderun"] + cmd
            print("[BİLGİ] Oyun Feral GameMode (gamemoderun) ile başlatılıyor.")
        else:
            print("[UYARI] gamemoderun komutu bulunamadı, GameMode atlanıyor.")

    return cmd


def launch_game(game: GameEntry, config: EsgoConfig, use_logging: bool = False, clear_prefix: bool = False, dry_run: bool = False, is_patch: bool = False):
    global _SIGTERM_RECEIVED
    _SIGTERM_RECEIVED = False
    signal.signal(signal.SIGTERM, _sigterm_handler)
    logger.info(f"Oyun calistirma tetiklendi: {game.name}")
    exe = clean_path(game.exe_path)
    is_epic_launch = game.source == "epic" and bool(game.platform_id) and not is_patch

    if (not exe or not os.path.isfile(exe)) and not is_epic_launch:
        msg = f"[HATA] Çalıştırılabilir dosya bulunamadı: {exe}"
        print(msg)
        logger.error(msg)
        return

    if exe and os.path.isfile(exe) and not _is_pe_exe(exe):
        msg = f"[UYARI] '{exe}' bir Windows PE dosyası (MZ imzası) olarak tanınmadı. Yine de başlatılıyor..."
        print(msg)
        logger.warning(msg)

    # Proton ve Prefix yollarını belirle
    proton_path = clean_path(game.custom_wine or config.proton_path)
    prefix_path = clean_path(game.custom_prefix)

    # Harici EXE (yama/kurulum) çalıştırmalarında: ortak "installation" prefix'i ve soda wine kullan
    if is_patch:
        if config.prefix_path:
            prefix_path = os.path.join(config.prefix_path, "installation")
        # Patcher/Kurulum işlemlerinde soda wine kullan (kullanıcının seçimini ezmez,
        # çünkü bu işlemler oyunun kendisi değil, harici araçlardır)
        from esgo.core.tool_manager import get_tool_path, find_any_wine_in_esgo_bin
        auto_wine = get_tool_path("soda") or get_tool_path("proton") or find_any_wine_in_esgo_bin()
        if auto_wine:
            if os.path.isfile(auto_wine) and os.access(auto_wine, os.X_OK):
                proton_path = auto_wine
            elif os.path.isdir(auto_wine):
                proton_path = auto_wine

    # Prefix belirleme: özel prefix yoksa oyun adına göre otomatik oluştur
    if not prefix_path and config.prefix_path:
        prefix_path = os.path.join(config.prefix_path, game.safe_name())

    # Prefix Temizleme
    if clear_prefix and prefix_path and os.path.exists(prefix_path):
        if dry_run:
            if config.verbose_output: print(f"[DRY-RUN] Prefix temizlenecekti: {prefix_path}")
        else:
            if config.verbose_output: print(f"[BİLGİ] Prefix temizleniyor: {prefix_path}")
            if not safe_rmtree(prefix_path):
                return
            os.makedirs(prefix_path, exist_ok=True)

    if not proton_path or proton_path.lower() == 'q':
        if is_epic_launch:
            proton_path = ""
            if config.verbose_output: print("[BİLGİ] ESGO Proton/Wine yolu seçili değil; Legendary'nin kendi başlatma ayarları kullanılacak.")
        else:
            msg = "[HATA] Herhangi bir Proton/Wine sürümü seçili değil veya geçersiz ('q')! Ayarlardan geçerli bir yol seçin."
            print(msg)
            logger.error(msg)
            return

    env = os.environ.copy()
    cmd = []
    is_proton = False
    legendary = ""

    if is_epic_launch:
        from esgo.core.tool_manager import get_tool_path
        legendary = get_tool_path("legendary")
        if not legendary:
            msg = "[HATA] Epic oyunu başlatılamıyor: legendary aracı bulunamadı. 'esgo_cli.py update-tools legendary' komutunu çalıştırın."
            print(msg)
            logger.error(msg)
            return

    # proton_path bir klasörse içindeki 'proton' veya 'wine' executable'ını seç
    act_proton_path = proton_path
    if proton_path:
        if os.path.isdir(proton_path):
            if os.path.exists(os.path.join(proton_path, "proton")):
                act_proton_path = os.path.join(proton_path, "proton")
                is_proton = True
            elif os.path.exists(os.path.join(proton_path, "wine")):
                act_proton_path = os.path.join(proton_path, "wine")
            elif os.path.exists(os.path.join(proton_path, "bin", "wine")):
                act_proton_path = os.path.join(proton_path, "bin", "wine")
            else:
                msg = f"[HATA] Seçilen Proton/Wine dizininde çalıştırılabilir bulunamadı: {proton_path}"
                print(msg)
                logger.error(msg)
                return
        else:
            is_proton = "proton" in os.path.basename(act_proton_path).lower()

    if proton_path and not _is_executable_file(act_proton_path):
        msg = f"[HATA] Seçilen Proton/Wine çalıştırılabilir değil veya bulunamadı: {act_proton_path}"
        print(msg)
        logger.error(msg)
        return

    if not proton_path:
        cmd = []
    elif is_proton:
        # umu-run iptal edildi, Native Proton kullanılıyor
        cmd = [act_proton_path, "run"]
        if config.verbose_output: print("[BİLGİ] Native Proton başlatıcısı kullanılıyor (umu-run devreden çıkarıldı).")
        
        if prefix_path:
            if not dry_run:
                os.makedirs(prefix_path, exist_ok=True)
            env["STEAM_COMPAT_DATA_PATH"] = prefix_path
            
        # Eğer Steam yüklü değilse Proton'un hata vermemesi için sahte (boş) bir klasör oluşturuyoruz
        steam_path = os.path.expanduser("~/.local/share/Steam")
        if not dry_run and not os.path.exists(steam_path):
            try:
                os.makedirs(steam_path, exist_ok=True)
                if config.verbose_output: print("[BİLGİ] Steam klasörü bulunamadı, Proton için sahte bir dizin oluşturuldu.")
            except Exception as e:
                logger.warning(f"Proton icin Steam klasoru olusturulamadi: {e}")
                
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = steam_path
        
        if game.umu_id:
            env["STEAM_COMPAT_APP_ID"] = game.umu_id
            if config.verbose_output: print(f"[BİLGİ] Oyun ID'si (STEAM_COMPAT_APP_ID) kullanılıyor: {game.umu_id}")
        else:
            env["STEAM_COMPAT_APP_ID"] = "0"

    else:
        # Sistem Wine
        logger.info("Sistem wine'i ile calistiriliyor.")
        cmd = [act_proton_path]
        if prefix_path:
            if not dry_run:
                os.makedirs(prefix_path, exist_ok=True)
            env["WINEPREFIX"] = prefix_path

    # --- ORTAK UYUMLULUK VE PERFORMANS AYARLARI ---

    # 1. Mimari (Modern Wine 10+ wow64 modunda WINEARCH=win32 desteklemez)
    if game.use_win32_prefix:
        env["WINEARCH"] = "win32"
        if config.verbose_output: print("[BİLGİ] 32-bit uyumluluk modu (WINEARCH=win32) kullanılıyor.")

    # 2. Performans Flagleri
    if game.use_mangohud:
        env["MANGOHUD"] = "1"
    if game.use_gamemode:
        env["GAMEMODE"] = "1"
    if game.use_wined3d:
        env["PROTON_USE_WINED3D"] = "1"
    if game.disable_esync:
        env["PROTON_NO_ESYNC"] = "1"
        env["PROTON_NO_FSYNC"] = "1"
    else:
        if proton_path and not is_proton:
            env["WINEESYNC"] = "1"
            env["WINEFSYNC"] = "1"

    # 3. DLL Overrides (Wined3D Zorlaması Dahil)
    final_overrides = game.dll_overrides
    if game.use_wined3d:
        env["VK_ICD_FILENAMES"] = "/dev/null"
        env["VK_DRIVER_FILES"] = "/dev/null"
        if config.verbose_output: print("[BİLGİ] Wined3D aktif: Vulkan sürücüleri gizlendi (OpenGL zorlanıyor).")

        if not is_proton:
            final_overrides = _D3D_OVERRIDE_RE.sub("", final_overrides).strip("; ")
            wined3d_rules = "d3d9=b;d3d10=b;d3d11=b"
            final_overrides = f"{wined3d_rules};{final_overrides}" if final_overrides else wined3d_rules
            if config.verbose_output: print("[BİLGİ] Sistem Wine için Wined3D DLL kuralları eklendi.")

    if final_overrides:
        clean_overrides = final_overrides.strip("; ").replace(";;", ";")
        env["WINEDLLOVERRIDES"] = clean_overrides
        if config.verbose_output: print(f"[BİLGİ] DLL Overrides uygulanıyor: {clean_overrides}")

    # 4. X11 / Wayland Kontrolü
    if game.force_x11:
        env.pop("WAYLAND_DISPLAY", None)
        env["XDG_SESSION_TYPE"] = "x11"
        env["SDL_VIDEODRIVER"] = "x11"
        if config.verbose_output: print("[BİLGİ] Wayland devre dışı bırakıldı, X11 zorlanıyor.")

    env["WINEDEBUG"] = "-all"  # Log kirliliğini önle

    # 5. Windows Sürümü (XP Modu)
    if game.force_winxp:
        env["WINE_WINDOWS_VERSION"] = "winxp"
        if config.verbose_output: print("[BİLGİ] Windows XP uyumluluk modu zorlanıyor.")

    # 6. DLSS / FSR / NVAPI Upscaling
    if game.use_upscaling:
        env["PROTON_ENABLE_NVAPI"] = "1"
        env["DXVK_ENABLE_NVAPI"] = "1"
        env["VKD3D_CONFIG"] = "dxr"
        env["WINE_FULLSCREEN_FSR"] = "1"
        if config.verbose_output: print("[BİLGİ] Yükseltme ve RT (DLSS/FSR/NVAPI) özellikleri aktif edildi.")

    # 7. DXVK HUD ve FPS Sınırlandırıcı
    if game.use_dxvk_hud:
        env["DXVK_HUD"] = "full"
        if config.verbose_output: print("[BİLGİ] DXVK Ekran Göstergesi (HUD) aktif edildi.")
        
    fps_limit = game.fps_limit
    if fps_limit and fps_limit.isdigit():
        env["DXVK_FRAME_RATE"] = fps_limit
        # Mangohud için de FPS limitini eşzamanlı olarak ayarla
        if game.use_mangohud:
            env["MANGOHUD_CONFIG"] = f"fps_limit={fps_limit},gl_vsync=0"
        if config.verbose_output: print(f"[BİLGİ] Oyunun FPS'i {fps_limit} olarak sınırlandırıldı.")

    # Özel env varlar varsa ekle
    _apply_user_env(env, game.env_vars)

    # DLL override veri temizliği
    if game.dll_overrides:
        game.dll_overrides = game.dll_overrides.strip("; ").replace(";;", ";")

    if game.use_virtual_desktop:
        cmd.append("explorer")
        cmd.append(f"/desktop=ESGO,{game.virtual_desktop_res}")

    if not is_epic_launch:
        cmd.append(exe)

    if game.arguments:
        try:
            parsed_args = shlex.split(game.arguments)
        except ValueError as e:
            msg = f"[HATA] Başlatma parametreleri okunamadı: {e}"
            print(msg)
            logger.error(msg)
            return
        if not is_epic_launch:
            cmd.extend(parsed_args)

    game_dir = os.path.dirname(exe) if exe and os.path.isfile(exe) else os.path.expanduser("~")


    # Log dosyası ayarları
    log_file = None
    if use_logging and not dry_run:
        log_dir = config.get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = game.safe_name()
        log_file = os.path.join(log_dir, f"{safe_name}_{ts}.log")

        try:
            # --- Log Rotasyonu (Sadece en yeni 5 log dosyasını tut) ---
            existing_logs = glob.glob(os.path.join(log_dir, f"{safe_name}_*.log"))
            existing_logs.sort(key=os.path.getmtime)
            # Eğer 5'ten fazla log varsa en eskileri sil
            if len(existing_logs) >= 5:
                for old_log in existing_logs[:-4]: # Sadece son 4 taneyi bırak (şimdikiyle 5 olacak)
                    try:
                        os.remove(old_log)
                    except OSError:
                        pass

            with open(log_file, "w", encoding="utf-8") as f:
                f.write("=== ESGO Launcher Oyun Baslatma Logu ===\n")
                f.write(f"Oyun        : {game.name}\n")
                f.write(f"UMU ID      : {game.umu_id or 'Otomatik'}\n")
                f.write(f"Mangohud    : {'AKTIF' if game.use_mangohud else 'KAPALI'}\n")
                f.write(f"Gamemode    : {'AKTIF' if game.use_gamemode else 'KAPALI'}\n")
                f.write(f"Wined3D     : {'AKTIF' if game.use_wined3d else 'KAPALI'}\n")
                f.write(f"Esync/Fsync : {'KAPALI' if game.disable_esync else 'VARSAYILAN'}\n")
                f.write(f"Tek Cekirdek: {'AKTIF' if game.use_single_core else 'KAPALI'}\n")
                f.write(f"Sanal Masaustu: {'AKTIF' if game.use_virtual_desktop else 'KAPALI'} ({game.virtual_desktop_res})\n")
                f.write(f"X11 Zorla   : {'AKTIF' if game.force_x11 else 'KAPALI'}\n")
                f.write(f"Mimari      : {'WoW64 (Auto)' if game.use_win32_prefix else '64-bit (Standard)'}\n")
                f.write(f"Windows Modu: {'Windows XP' if game.force_winxp else 'Varsayilan'}\n")
                f.write(f"Overrides   : {env.get('WINEDLLOVERRIDES', 'Yok')}\n")
                f.write("------------------------------------------\n\n")
            # Detaylı loglama (Disk şişmesini engellemek için fixme'leri gizle, sadece kritik hataları tut)
            env["UMU_LOG"] = "1"
            env["WINEDEBUG"] = "err+seh,err+module,fixme-all"
        except Exception as e:
            logger.warning(f"Log dosyasi yazilamadi, loglama devre disi birakiliyor: {e}")
            log_file = None  # Loglama başarısız → temiz çalıştırmaya geri dön

        print(f"\n[{game.name}] Başlatılıyor... (Log Kaydı: {'AKTİF' if log_file else 'BAŞARISIZ'})")
    elif dry_run:
        pass
    else:
        print(f"\n[{game.name}] Başlatılıyor...")

    # Platform spesifik başlatma (Epic/GOG vb.)
    if is_epic_launch:
        cmd = [legendary, "launch", game.platform_id]
        if game.epic_offline:
            cmd.append("--offline")

        if act_proton_path:
            if is_proton:
                # Native Proton wrapper (umu-run yerine)
                env["STEAM_COMPAT_DATA_PATH"] = prefix_path if prefix_path else os.path.expanduser("~/.steam/root/steamapps/compatdata/" + game.platform_id)
                env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = os.path.expanduser("~/.local/share/Steam")
                env["GAMEID"] = game.platform_id

                wrapper_cmd = shlex.join([act_proton_path, "run"])
                cmd.extend(["--no-wine", "--wrapper", wrapper_cmd])
                if config.verbose_output: print("[BİLGİ] Legendary, Native Proton wrapper sistemi ile başlatılıyor.")
            else:
                wine_bin = act_proton_path
                cmd.extend(["--wine", wine_bin])
                if prefix_path:
                    cmd.extend(["--wine-prefix", prefix_path])

        if game.arguments:
            cmd.extend(["--args", game.arguments])

    cmd = _apply_command_wrappers(cmd, game)

    # Winetricks: oyun başlamadan önce gerekli paketleri prefix'e kur
    if game.winetricks and not dry_run and not is_epic_launch:
        from esgo.runners.winetricks_mgr import is_winetricks_available, run_winetricks
        if is_winetricks_available():
            wt_packages = game.winetricks.split()
            print(f"[Winetricks] Paketler kuruluyor: {game.winetricks}")
            prefix_for_wt = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or prefix_path
            proton_for_wt = proton_path
            success, msg = run_winetricks(prefix_for_wt, proton_for_wt, packages=wt_packages)
            if not success:
                print(f"[UYARI] Winetricks başarısız: {msg}")
            else:
                print(f"[Winetricks] Tamamlandı.")
        else:
            print(f"[UYARI] winetricks sistemde bulunamadı, paketler atlanıyor.")

    env["_ESGO_PREFIX_PATH"] = prefix_path
    env["_ESGO_PROTON_PATH"] = act_proton_path

    if dry_run:
        _print_dry_run(game, cmd, env, prefix_path, proton_path, use_logging)
        return

    if config.verbose_output:
        print(f"Araç    : {proton_path or 'Legendary varsayılanı'}")
        print(f"Prefix  : {prefix_path}")
        print(f"Komut   : {shlex.join(cmd)}\n")
        print("Oyundan çıkmak veya zorla kapatmak için Ctrl+C'ye basabilirsiniz.")

    _run_process(cmd, env, game_dir, log_file, game.name, exe, game.safe_name(), config)


def _cleanup_orphans(game_exe, cwd, env):
    """Arka planda asılı kalan oyun ve Wine süreçlerini bulup zorla kapatır."""
    try:
        game_exe_base = os.path.basename(game_exe).lower() if game_exe else ""
        game_exe_name_no_ext = os.path.splitext(game_exe_base)[0] if game_exe_base else ""
        game_dir_lower = os.path.abspath(cwd).lower() if cwd else ""
        target_prefix = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH")
        target_prefix_abs = os.path.abspath(target_prefix) if target_prefix else None
        target_prefix_clean = target_prefix_abs.lower() if target_prefix_abs else None
        
        killed_count = 0
        self_pid = os.getpid()
        self_pgid = os.getpgid(self_pid)

        for proc in psutil.process_iter(['pid', 'name']):
            try:
                p_info = proc.info
                p_pid = p_info.get('pid')
                
                # 1. Launcher veya parent süreçleri kapatmayı engelle
                if p_pid == self_pid or p_pid == os.getppid():
                    continue

                # Aynı process grubundakileri öldürme (launcher'in alt süreçleri)
                try:
                    if os.getpgid(p_pid) == self_pgid:
                        continue
                except (OSError, ProcessLookupError):
                    pass

                p_name = (p_info.get('name') or "").lower()
                
                # Aday süreç filtreleme (sistem ve kabuk süreçleri hariç)
                is_candidate = False
                # Oyun exe adı veya wine/proton ilgili süreçler aday olabilir
                if game_exe_name_no_ext and len(game_exe_name_no_ext) >= 3:
                    if game_exe_name_no_ext == p_name or (game_exe_name_no_ext + ".exe") == p_name:
                        is_candidate = True

                if p_name in ('wineserver', 'wine', 'wine64', 'winedbg'):
                    is_candidate = True

                if not is_candidate:
                    continue

                # Ağır nitelikleri (cmdline, exe, environ) aday süreçler için tembelce çek
                try:
                    p_cmdline = proc.cmdline() or []
                except Exception:
                    p_cmdline = []
                try:
                    p_exe = (proc.exe() or "").lower()
                except Exception:
                    p_exe = ""
                full_cmd = " ".join(p_cmdline).lower()
                
                is_target = False
                
                # 1. İsim veya komut satırı eşleşmesi (Güvenli filtreler ile)
                if game_exe_name_no_ext and len(game_exe_name_no_ext) >= 3:
                    if game_exe_name_no_ext == p_name or (game_exe_name_no_ext + ".exe") == p_name:
                        is_target = True
                    elif game_exe_name_no_ext in full_cmd:
                        # Komut satırında geçiyorsa bağlam doğrulayalım
                        if game_dir_lower and game_dir_lower in full_cmd:
                            is_target = True
                        elif target_prefix_clean and target_prefix_clean in full_cmd:
                            is_target = True
                        elif any(w in p_name or w in full_cmd for w in ('wine', 'wineserver')):
                            is_target = True

                # 2. Oyun dizini veya Prefix yolu komut satırında geçiyorsa
                if not is_target:
                    if target_prefix_clean and target_prefix_clean in full_cmd:
                        if p_name not in ('python', 'python3', 'bash', 'zsh', 'sh', 'systemd'):
                            is_target = True
                    elif game_dir_lower and (game_dir_lower in p_exe or game_dir_lower in full_cmd):
                        if p_name not in ('python', 'python3', 'bash', 'zsh', 'sh', 'systemd'):
                            is_target = True

                # 3. Wine süreçleri ve Prefix kontrolü
                if not is_target:
                    if p_name in ('wineserver', 'wine', 'wine64', 'winedbg'):
                        if target_prefix_clean:
                            try:
                                p_env = proc.environ() or {}
                                proc_p = p_env.get('WINEPREFIX') or p_env.get('STEAM_COMPAT_DATA_PATH')
                                if proc_p and os.path.abspath(proc_p).lower() == target_prefix_clean:
                                    is_target = True
                            except: pass
                        
                if is_target:
                    proc.kill()
                    killed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            except Exception:
                pass
                
        if killed_count > 0:
            if env.get('_ESGO_VERBOSE', '1') == '1': print(f"[TEMİZLİK] Arka planda asılı kalan {killed_count} süreç (oyun/wine/bwrap) sonlandırıldı.")
                
        # wineserver -k ile prefix'i temizle
        try:
            proton_bin = env.get("_ESGO_PROTON_PATH")
            kill_env = env.copy()
            if target_prefix_abs:
                kill_env["WINEPREFIX"] = target_prefix_abs
            kill_cmd = []

            if proton_bin and "proton" in proton_bin.lower():
                kill_cmd = [proton_bin, "run", "wineserver", "-k"]
            else:
                ws_path = shutil.which("wineserver")
                if not ws_path and proton_bin:
                    ws_path = os.path.join(os.path.dirname(proton_bin), "wineserver")
                if ws_path and os.path.exists(ws_path):
                    kill_cmd = [ws_path, "-k"]

            if kill_cmd:
                try:
                    res = subprocess.run(kill_cmd, env=kill_env, capture_output=True, text=True, timeout=3)
                    if res.returncode == 0:
                        if env.get('_ESGO_VERBOSE', '1') == '1': print("[TEMİZLİK] wineserver -k ile başarıyla kapatıldı.")
                except subprocess.TimeoutExpired:
                    pass
                except Exception:
                    pass
        except Exception:
            pass
            
    except Exception as track_err:
        logger.error(f"Yetim surec temizligi sirasinda hata: {track_err}")


def _find_prefix_pids(prefix_path: str) -> set:
    """Prefix yolu ile eşleşen tüm süreç PID'lerini döndürür.
    WINEPREFIX env, STEAM_COMPAT_DATA_PATH env veya cmdline'da prefix geçenler."""
    if not prefix_path:
        return set()
    p_abs = os.path.abspath(prefix_path).lower()
    pfx_path = os.path.join(p_abs, "pfx")
    found = set()
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            # 1. Env kontrolü
            try:
                penv = proc.environ()
                wp = penv.get('WINEPREFIX', '').lower()
                scdp = penv.get('STEAM_COMPAT_DATA_PATH', '').lower()
                if wp and (os.path.abspath(wp) == p_abs or os.path.abspath(wp) == pfx_path):
                    found.add(proc.pid)
                    continue
                if scdp and os.path.abspath(scdp) == p_abs:
                    found.add(proc.pid)
                    continue
            except Exception:
                pass
            # 2. Cmdline kontrolü
            try:
                cmdline = " ".join(proc.cmdline() or []).lower()
                if p_abs in cmdline or pfx_path in cmdline:
                    found.add(proc.pid)
            except Exception:
                pass
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return found


def _kill_pids(pids: set):
    """Belirtilen PID'leri SIGTERM + SIGKILL ile öldürür."""
    if not pids:
        return
    for pid in pids:
        try:
            psutil.Process(pid).terminate()
        except Exception:
            pass
    time.sleep(0.5)
    for pid in pids:
        try:
            if psutil.pid_exists(pid):
                psutil.Process(pid).kill()
        except Exception:
            pass


def _kill_prefix_processes(prefix_path: str, tracked_pids: set | None = None):
    """Prefix ile ilişkili tüm süreçleri öldürür.
    tracked_pids: takip edilen PID'ler (env/cmdline taraması yedek olarak da kullanılır)."""
    kill_set = set(tracked_pids or set())
    fresh = _find_prefix_pids(prefix_path)
    kill_set |= fresh
    if not kill_set:
        return
    _kill_pids(kill_set)
    for wp_candidate in (os.path.abspath(prefix_path), os.path.join(os.path.abspath(prefix_path), "pfx")):
        try:
            subprocess.run(["wineserver", "-k"],
                           env={**os.environ, "WINEPREFIX": wp_candidate},
                           capture_output=True, timeout=3)
        except Exception:
            pass


def _fallback_track(prefix_path: str, verbose: bool = True) -> bool:
    """SID boşalınca prefix ile ilişkili süreçleri takip et.
    Döner: True=kesinti, False= normal tamamlanma."""
    if not prefix_path:
        return False
    ref_pids = _find_prefix_pids(prefix_path)
    if not ref_pids:
        return False
    if verbose:
        print("[BİLGİ] Oyun süreçleri üzerinden izleniyor...")
    interrupted = False
    deadline = time.time() + 43200
    while time.time() < deadline:
        if _SIGTERM_RECEIVED:
            interrupted = True
            break
        alive = {pid for pid in ref_pids if psutil.pid_exists(pid)}
        if not alive:
            break
        ref_pids = alive
        try:
            time.sleep(2)
        except KeyboardInterrupt:
            interrupted = True
            break
    if interrupted:
        _kill_prefix_processes(prefix_path, tracked_pids=ref_pids)
    elif verbose:
        print("[BİLGİ] Oyun tamamen kapandı.")
    return interrupted


def _kill_process_group(process):
    if process is None or process.poll() is not None:
        return
    try:
        pgid = os.getpgid(process.pid)
        os.killpg(pgid, signal.SIGTERM)
        try:
            process.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            os.killpg(pgid, signal.SIGKILL)
    except Exception:
        pass


def _run_process(cmd, env, cwd, log_file, game_name, game_exe, safe_name="", config=None):
    if not safe_name:
        safe_name = game_name.replace(" ", "_").replace("/", "_")
    
    if config:
        env['_ESGO_VERBOSE'] = '1' if config.verbose_output else '0'
    else:
        env['_ESGO_VERBOSE'] = '1'

    log_handle = None
    process = None
    force_cleanup = False
    sigterm_self = False
    try:
        from esgo.core.process_tracker import track_process
        from esgo.core.stats import StatsTracker
        import threading as _thr

        crash_buffer = []
        if log_file:
            logger.info(f"Islem subprocess ile baslatiliyor. Hedef log dosyasi: {log_file}")
            log_handle = open(log_file, 'a', encoding='utf-8')
            process = subprocess.Popen(
                cmd, env=env, cwd=cwd,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                start_new_session=True
            )
        else:
            process = subprocess.Popen(
                cmd, env=env, cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True
            )
            # Çıktıyı arka planda oku, sadece crash durumunda kaydet
            def _drain_output(proc, buf):
                try:
                    for line in proc.stdout:
                        buf.append(line.decode("utf-8", errors="replace"))
                        if len(buf) > 200:
                            buf.pop(0)
                except (ValueError, IOError):
                    pass
            _drain_thr = _thr.Thread(target=_drain_output, args=(process, crash_buffer), daemon=True)
            _drain_thr.start()

        session_id = process.pid

        from esgo.core.game_tracker import write_pid_file
        write_pid_file(game_name, safe_name, game_exe,
                       env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", ""),
                       session_id)

        class TrackerThread(threading.Thread):
            def run(self):
                prefix_path = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", "")
                start, end = track_process(game_exe, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
                if start and end:
                    StatsTracker().record_session(game_name, start, end)

        tracker_th = TrackerThread()
        tracker_th.daemon = True
        tracker_th.start()

        while True:
            if _SIGTERM_RECEIVED:
                force_cleanup = True
                sigterm_self = True
                break

            try:
                process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                pass

            pids_in_session = set()
            try:
                for p in psutil.process_iter(['pid', 'status']):
                    try:
                        if p.status() == psutil.STATUS_ZOMBIE:
                            continue
                        if os.getsid(p.pid) == session_id:
                            pids_in_session.add(p.pid)
                    except (psutil.NoSuchProcess, ProcessLookupError, PermissionError, OSError, AttributeError, KeyboardInterrupt):
                        pass
            except Exception:
                pass

            if not pids_in_session:
                break

        if not sigterm_self and not force_cleanup:
            if _fallback_track(
                env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", ""),
                verbose=config.verbose_output if config else True
            ):
                sigterm_self = True
                force_cleanup = True

        if sigterm_self:
            try:
                if env.get('_ESGO_VERBOSE', '1') == '1': print("\n\n[BİLGİ] SIGTERM alındı! Oyun sonlandırılıyor...")
            except BaseException:
                pass
            logger.warning("SIGTERM sinyali alindi. Tum surec grubu sonlandiriliyor.")
            _kill_process_group(process)
            try:
                if env.get('_ESGO_VERBOSE', '1') == '1': print("[KAPATILDI] SIGTERM ile oyun sonlandırıldı.")
            except BaseException:
                pass
        elif not force_cleanup:
            exit_info = f"CikisKodu: {process.returncode}"
            if log_file:
                logger.info(f"Oyun ve tum bagli surecler kapandi ({exit_info})")
                print(f"[KAPANDI] Oyun başarıyla kapandı. İstatistikler kaydedildi. (Log: {log_file})")
            else:
                logger.info(f"Oyun ve tum bagli surecler kapandi ({exit_info})")
                if process.returncode != 0 and crash_buffer:
                    crash_log = config.get_log_dir() if config else None
                    if crash_log:
                        os.makedirs(crash_log, exist_ok=True)
                        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        crash_file = os.path.join(crash_log, f"crash_{safe_name}_{ts}.log")
                        try:
                            with open(crash_file, 'w', encoding='utf-8') as cf:
                                cf.write(f"Oyun: {game_name}\n")
                                cf.write(f"Exit: {process.returncode}\n")
                                cf.write(f"Komut: {shlex.join(cmd)}\n\n")
                                cf.writelines(crash_buffer)
                            logger.warning(f"Crash log kaydedildi: {crash_file} [{process.returncode}]")
                            print(f"[UYARI] Oyun beklenmedik sekilde kapandi (kod: {process.returncode}).")
                            print(f"       Crash log: {crash_file}")
                        except OSError as e:
                            logger.error(f"Crash log yazilamadi: {e}")
                else:
                    print("[KAPANDI] Oyun başarıyla kapandı. İstatistikler kaydedildi.")

    except KeyboardInterrupt:
        force_cleanup = True
        try:
            print("\n\n[BİLGİ] Zorla kapatma sinyali (Ctrl+C) alındı! Oyun kapatılıyor...")
        except BaseException:
            pass
        logger.warning("Zorla kapatma (Ctrl+C) sinyali alindi. Tum surec grubu sonlandiriliyor.")
        _kill_process_group(process)
        prefix_to_kill = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", "")
        _kill_prefix_processes(prefix_to_kill)
        try:
            print("[KAPATILDI] Zorla kapatma işlemi tamamlandı.")
        except BaseException:
            pass

    except Exception as e:
        force_cleanup = True
        logger.error(f"Calistirilirken bir sorun olustu: {e}")
        print(f"\n[HATA] Çalıştırılırken bir sorun oluştu: {e}")

    finally:
        from esgo.core.game_tracker import remove_pid_file
        remove_pid_file(safe_name)

        if force_cleanup:
            _cleanup_orphans(game_exe, cwd, env)

        if log_handle is not None:
            try:
                log_handle.close()
            except Exception:
                pass


def run_in_installation_prefix(executable_path: str, config: EsgoConfig, dry_run: bool = False):
    """Bir EXE'yi doğrudan 'installation' prefix'inde soda wine ile çalıştırır.
    Legendary/Proton kullanmaz, oyun ayarlarını uygulamaz. Sadece temiz bir wine çalıştırmasıdır."""
    from esgo.core.tool_manager import get_tool_path, find_any_wine_in_esgo_bin
    soda_wine = get_tool_path("soda") or get_tool_path("proton") or find_any_wine_in_esgo_bin()
    if not soda_wine or not os.path.isfile(soda_wine):
        print("[HATA] Soda wine bulunamadı. 'esgo update-tools soda' komutunu çalıştırın.")
        return

    prefix_path = ""
    if config.prefix_path:
        prefix_path = os.path.join(config.prefix_path, "installation")

    prefix_newly_created = False
    if not os.path.exists(prefix_path):
        if dry_run:
            print(f"[DRY-RUN] Prefix oluşturulacak: {prefix_path}")
        else:
            os.makedirs(prefix_path, exist_ok=True)
            prefix_newly_created = True

    env = os.environ.copy()
    env["WINEPREFIX"] = prefix_path
    env["WINEDEBUG"] = "-all"
    env["WINEESYNC"] = "1"
    env["WINEFSYNC"] = "1"

    # Yeni prefix'i wineboot ile başlat (kernel32.dll ve temel bileşenler için)
    if prefix_newly_created and not dry_run:
        wineboot_path = os.path.join(os.path.dirname(soda_wine), "wineboot")
        if not os.path.exists(wineboot_path):
            wineboot_path = "wineboot"
        print("[BİLGİ] Yeni prefix başlatılıyor (wineboot)...")
        subprocess.run([wineboot_path, "-u"], env=env, capture_output=True, timeout=120)
        print("[BİLGİ] Prefix hazır.")

    cmd = [soda_wine, executable_path]

    if dry_run:
        print(f"\n[Önizleme] Installation prefix'inde çalıştır:")
        print(f"  Prefix: {prefix_path}")
        print(f"  Wine  : {soda_wine}")
        print(f"  EXE   : {executable_path}")
        print(f"  Komut : {shlex.join(cmd)}")
        return

    print(f"\n[SİSTEM] '{os.path.basename(executable_path)}' installation prefix'inde başlatılıyor...")
    log_file = None
    try:
        log_dir = config.get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = os.path.join(log_dir, f"installation_{ts}.log")
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"EXE: {executable_path}\n")
            f.write(f"Prefix: {prefix_path}\n")
            f.write(f"Wine: {soda_wine}\n\n")

        process = subprocess.Popen(
            cmd, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True
        )
        # Çıktıyı log'a yaz, terminale gösterme
        with open(log_file, "a", encoding="utf-8") as f:
            for line in process.stdout:
                f.write(line.decode("utf-8", errors="replace"))

        process.wait()
        print(f"[KAPANDI] İşlem tamamlandı. (Log: {log_file})")
    except KeyboardInterrupt:
        print("\n[İPTAL] Kullanıcı tarafından durduruldu.")
        if process:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
            except Exception:
                pass
    except Exception as e:
        print(f"[HATA] Çalıştırılırken sorun oluştu: {e}")
        logger.error(f"run_in_installation_prefix hatasi: {e}")


def run_in_game_prefix(game: GameEntry, executable_path: str, config: EsgoConfig, dry_run: bool = False):
    """Bir EXE'yi oyunun kendi prefix'inde, oyunun seçili wine/proton'u ile çalıştırır.
    Proton oyunlarında pfx/ alt klasörünü otomatik bulup STEAM_COMPAT_DATA_PATH kullanır."""
    # Oyunun wine/proton yolunu bul
    wine_path = clean_path(game.custom_wine or config.proton_path)
    if not wine_path:
        print("[HATA] Oyun için herhangi bir Proton/Wine tanımlı değil.")
        return

    # Oyunun prefix yolunu bul
    prefix_path = clean_path(game.custom_prefix)
    if not prefix_path and config.prefix_path:
        prefix_path = os.path.join(config.prefix_path, game.safe_name())

    if not prefix_path:
        print("[HATA] Oyunun prefix yolu belirlenemedi.")
        return

    # Proton mu yoksa düz wine mı?
    is_proton = False
    act_wine = wine_path
    if os.path.isdir(wine_path):
        if os.path.exists(os.path.join(wine_path, "proton")):
            act_wine = os.path.join(wine_path, "proton")
            is_proton = True
        elif os.path.exists(os.path.join(wine_path, "bin", "wine")):
            act_wine = os.path.join(wine_path, "bin", "wine")
        elif os.path.exists(os.path.join(wine_path, "wine")):
            act_wine = os.path.join(wine_path, "wine")
    elif os.path.isfile(wine_path):
        is_proton = "proton" in os.path.basename(wine_path).lower()

    if not os.path.isfile(act_wine) or not os.access(act_wine, os.X_OK):
        print(f"[HATA] Wine/Proton çalıştırılabilir değil: {act_wine}")
        return

    env = os.environ.copy()
    env["WINEDEBUG"] = "-all"

    if is_proton:
        # Proton: STEAM_COMPAT_DATA_PATH kullan (pfx/ altını Proton kendisi oluşturur)
        if not dry_run:
            os.makedirs(prefix_path, exist_ok=True)
        env["STEAM_COMPAT_DATA_PATH"] = prefix_path
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = os.path.expanduser("~/.local/share/Steam")
        env["STEAM_COMPAT_APP_ID"] = game.umu_id or "0"
        cmd = [act_wine, "run", executable_path]
        display_path = prefix_path
    else:
        # Düz wine: WINEPREFIX kullan
        if not dry_run:
            os.makedirs(prefix_path, exist_ok=True)
        env["WINEPREFIX"] = prefix_path
        env["WINEESYNC"] = "1"
        env["WINEFSYNC"] = "1"
        cmd = [act_wine, executable_path]
        display_path = prefix_path

    if dry_run:
        print(f"\n[Önizleme] Oyun prefix'inde çalıştır:")
        print(f"  Oyun  : {game.name}")
        print(f"  Prefix: {display_path}")
        print(f"  Wine  : {act_wine}")
        print(f"  EXE   : {executable_path}")
        print(f"  Komut : {shlex.join(cmd)}")
        return

    print(f"\n[SİSTEM] '{os.path.basename(executable_path)}' {game.name} prefix'inde başlatılıyor...")
    log_file = None
    process = None
    try:
        log_dir = config.get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = game.safe_name()
        log_file = os.path.join(log_dir, f"{safe_name}_prefix_{ts}.log")
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"EXE: {executable_path}\n")
            f.write(f"Prefix: {display_path}\n")
            f.write(f"Wine: {act_wine}\n\n")

        process = subprocess.Popen(
            cmd, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True
        )
        with open(log_file, "a", encoding="utf-8") as f:
            for line in process.stdout:
                f.write(line.decode("utf-8", errors="replace"))

        process.wait()
        print(f"[KAPANDI] İşlem tamamlandı. (Log: {log_file})")
    except KeyboardInterrupt:
        print("\n[İPTAL] Kullanıcı tarafından durduruldu.")
        if process:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
            except Exception:
                pass
    except Exception as e:
        print(f"[HATA] Çalıştırılırken sorun oluştu: {e}")
        logger.error(f"run_in_game_prefix hatasi: {e}")
