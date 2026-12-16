# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun Başlatma ve Yürütme Motoru Modülü (GameExecutor).

Wine, Proton, UMU-Launcher ve Legendary kullanarak Windows oyunlarını başlatır;
GameScope, MangoHud, Feral GameMode, Bubblewrap sandbox, Winetricks paketleri ve
özel ortam değişkenlerini yapılandırır, süreç yaşam döngüsünü ve yetim (orphan) temizliğini yönetir.
"""

import datetime
import glob
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import threading
import time
from typing import IO, List, Optional, Set, Tuple

import psutil
from esgo.core import logger
from esgo.core.config import EsgoConfig
from esgo.core.process_runner import run_capture, spawn_bytes
from esgo.core.file_utils import safe_rmtree
from esgo.models.game_model import GameEntry

# D3D override regex — modül düzeyinde derlenerek her oyun başlatımında yeniden derlenmesi önlenir
_D3D_OVERRIDE_RE = re.compile(r"d3d(9|10|11)=[^; ]*;?")
_DLL_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_HAS_TASKSET: bool = shutil.which("taskset") is not None
_HAS_FIREJAIL: bool = shutil.which("firejail") is not None
_HAS_GAMESCOPE: bool = shutil.which("gamescope") is not None
_HAS_GAMEMODERUN: bool = shutil.which("gamemoderun") is not None
_PE_CACHE: dict[str, bool] = {}
_SIGTERM_RECEIVED: bool = False
_STOP_SIGNAL_NAME: str = ""

_DRY_RUN_ENV_KEYS: Tuple[str, ...] = (
    "PROTONPATH",
    "GAMEID",
    "WINEPREFIX",
    "WINEESYNC",
    "WINEFSYNC",
    "STEAM_COMPAT_DATA_PATH",
    "STEAM_COMPAT_CLIENT_INSTALL_PATH",
    "WINEARCH",
    "WINEDEBUG",
    "WINEDLLOVERRIDES",
    "MANGOHUD",
    "GAMEMODE",
    "PROTON_USE_WINED3D",
    "PROTON_NO_ESYNC",
    "PROTON_NO_FSYNC",
    "DXVK_HUD",
    "DXVK_FRAME_RATE",
    "MANGOHUD_CONFIG",
    "WAYLAND_DISPLAY",
    "XDG_SESSION_TYPE",
    "SDL_VIDEODRIVER",
    "PROTON_ENABLE_NVAPI",
    "DXVK_ENABLE_NVAPI",
    "VKD3D_CONFIG",
    "WINE_FULLSCREEN_FSR",
    "DXVK_STATE_CACHE_PATH",
    "__GL_SHADER_DISK_CACHE",
    "__GL_SHADER_DISK_CACHE_PATH",
    "VKD3D_SHADER_CACHE_PATH",
)


def _format_env_lines(env: dict[str, str]) -> List[str]:
    """
    ESGO yönetimindeki ortam değişkenlerini listeleme satırlarına çevirir.

    Konsol ve log dosyası aynı listeyi kullanır (çift bakım yok).

    Args:
        env (dict[str, str]): Çalıştırma ortam değişkenleri.

    Returns:
        List[str]: "  ANAHTAR=DEĞER" biçiminde satırlar.
    """
    return [f"  {key}={env[key]}" for key in _DRY_RUN_ENV_KEYS if key in env]


def _resolve_launch_method(game: GameEntry, config: EsgoConfig) -> str:
    """
    Oyun ve global ayarlardan etkin başlatma yöntemini belirler.

    Args:
        game (GameEntry): Oyun modeli nesnesi.
        config (EsgoConfig): Global ESGO yapılandırması.

    Returns:
        str: 'native' veya 'umu-run'.
    """
    custom = getattr(game, "custom_launch_method", "")
    if custom in ("native", "umu-run"):
        return custom
    return getattr(config, "launch_method", "native")


def clean_path(p: str) -> str:
    """
    Girdi dizesindeki tırnak işaretlerini ve boşlukları temizler.

    Args:
        p (str): Temizlenecek dosya yolu dizesi.

    Returns:
        str: Temizlenmiş dosya yolu.
    """
    return p.strip(" \n\r\t\"'") if p else ""


def _is_executable_file(path: str) -> bool:
    """
    Belirtilen yolun çalıştırılabilir bir dosya olup olmadığını kontrol eder.

    Args:
        path (str): Doğrulanacak dosya yolu.

    Returns:
        bool: Dosya mevcut ve çalıştırılabilirse True, aksi halde False.
    """
    return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


def _is_pe_exe(path: str) -> bool:
    """
    Dosyanın Windows PE (Portable Executable) olup olmadığını 'MZ' başlık imzasıyla kontrol eder.

    Args:
        path (str): Kontrol edilecek dosya yolu.

    Returns:
        bool: Windows PE dosyasıysa True, aksi halde False.
    """
    if path in _PE_CACHE:
        return _PE_CACHE[path]
    try:
        with open(path, "rb") as f:
            header = f.read(2)
            result = header == b"MZ"
        _PE_CACHE[path] = result
        return result
    except (OSError, IOError) as e:
        logger.debug(f"MZ PE header okunamadi ({path}): {e}")
        _PE_CACHE[path] = False
        return False


def _apply_user_env(env: dict[str, str], env_vars: str) -> None:
    """
    Kullanıcı tarafından girilen ortam değişkenleri dizgisini ayrıştırıp sözlüğe uygular.

    Args:
        env (dict[str, str]): Güncellenecek ortam değişkenleri sözlüğü.
        env_vars (str): Boşlukla ayrılmış 'KEY=VALUE' çiftleri.
    """
    if not env_vars:
        return

    try:
        for part in shlex.split(env_vars):
            if "=" not in part:
                print(f"[UYARI] Geçersiz çevre değişkeni atlandı: {part}")
                continue

            key, value = part.split("=", 1)
            if not _DLL_NAME_RE.fullmatch(key):
                print(f"[UYARI] Geçersiz çevre değişkeni adı atlandı: {key}")
                continue

            env[key] = value
    except ValueError as e:
        print(f"[UYARI] Çevre değişkenleri okunamadı: {e}")
        logger.debug(f"User env parse error: {e}")


def _print_dry_run(
    game: GameEntry,
    cmd: List[str],
    env: dict[str, str],
    prefix_path: str,
    proton_path: str,
    log_requested: bool,
) -> None:
    """
    Önizleme (Dry-run) modunda oluşturulan başlatma komutunu ve ortam değişkenlerini konsola yazdırır.

    Args:
        game (GameEntry): Oyun nesnesi.
        cmd (List[str]): Çalıştırılacak komut listesi.
        env (dict[str, str]): Ortam değişkenleri sözlüğü.
        prefix_path (str): Prefix yolu.
        proton_path (str): Proton/Wine yolu.
        log_requested (bool): Loglama talep edilip edilmediği.
    """
    tool_display = proton_path or "Legendary varsayılanı"
    print(f"\n[{game.name}] Önizleme modu")
    if game.source == "steam":
        print("Araç    : vapor (Aurora motoru)")
        print("Prefix  : Steam compatdata (vapor belirler)")
    else:
        print(f"Araç    : {tool_display}")
        print(f"Prefix  : {prefix_path}")
    print(f"Log     : {'İstendi, fakat dry-run modunda oluşturulmadı' if log_requested else 'Kapalı'}")
    print(f"Komut   : {shlex.join(cmd)}")

    visible_env = _format_env_lines(env)
    if visible_env:
        print("\nOrtam değişkenleri:")
        for line in visible_env:
            print(line)


def _sigterm_handler(signum: int, frame: object) -> None:
    """
    Sistemden gelen SIGTERM/SIGINT sinyalini yakalar ve bayrağı ayarlar.

    Sinyal işleyici minimal tutulur; ağır kapatma mantığı `launch_game`
    ve `_run_process` içindeki yaşam döngüsü bileşenlerine devredilir
    (AI_GUIDELINES Rule 22).

    Args:
        signum (int): Sinyal numarası (SIGTERM veya SIGINT).
        frame (object): Yığın çerçevesi (kullanılmıyor, uyumluluk için object).
    """
    global _SIGTERM_RECEIVED, _STOP_SIGNAL_NAME
    _SIGTERM_RECEIVED = True
    sig_name = "SIGINT" if signum == signal.SIGINT else "SIGTERM"
    _STOP_SIGNAL_NAME = sig_name
    logger.warning(f"{sig_name} alindi, sonlandirma bayragi aktif edildi.")


def _apply_command_wrappers(cmd: List[str], game: GameEntry) -> List[str]:
    """
    GameScope, MangoHud, GameMode, Taskset ve Sandbox sarmalayıcılarını komuta ekler.

    Args:
        cmd (List[str]): Ham komut listesi.
        game (GameEntry): Oyun nesnesi.

    Returns:
        List[str]: Sarmalanmış nihai komut listesi.
    """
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
            except (ValueError, AttributeError, TypeError) as e:
                logger.debug(f"Gamescope cozunurlugu parse edilemedi ({res}): {e}")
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


def _validate_exe(game: GameEntry, is_patch: bool) -> tuple[str, bool, bool]:
    """
    Çalıştırılabilir dosyanın varlığını ve PE imzasını doğrular.

    Epic oyunlarda platform_id ile legendary başlatma, Steam oyunlarında
    platform_id ile vapor başlatma geçerli sayılır; diğer durumlarda
    exe'nin dosyada bulunması gerekir. Uyarılar loglanır.

    Args:
        game (GameEntry): Doğrulanacak oyun nesnesi.
        is_patch (bool): Yama/kurulum modu bayrağı.

    Returns:
        tuple[str, bool, bool]: (temizlenmiş exe yolu, epic_launch mı?, geçerli mi?)
    """
    exe = clean_path(game.exe_path)
    is_epic_launch = game.source in ("epic", "steam") and bool(game.platform_id) and not is_patch
    if (not exe or not os.path.isfile(exe)) and not is_epic_launch:
        msg = f"[HATA] Çalıştırılabilir dosya bulunamadı: {exe}"
        print(msg)
        logger.error(msg)
        return exe, is_epic_launch, False
    if exe and os.path.isfile(exe) and not _is_pe_exe(exe):
        msg = f"[UYARI] '{exe}' bir Windows PE dosyası (MZ imzası) olarak tanınmadı. Yine de başlatılıyor..."
        print(msg)
        logger.warning(msg)
    return exe, is_epic_launch, True


def _resolve_proton_prefix(
    game: GameEntry, config: EsgoConfig, is_patch: bool, dry_run: bool, clear_prefix: bool
) -> tuple[str, str, str, bool, bool]:
    """
    Proton/Wine ve prefix yollarını çözümleyip doğrular.

    Yama modunda ortak installation prefix ve otomatik soda wine seçimi uygulanır.
    Dizinse içindeki proton/wine binary'si seçilir; prefix temizleme burada yapılır.

    Args:
        game (GameEntry): Oyun nesnesi.
        config (EsgoConfig): Global ayarlar.
        is_patch (bool): Yama modu.
        dry_run (bool): Önizleme modu.
        clear_prefix (bool): Prefix temizleme bayrağı.

    Returns:
        tuple[str, str, str, bool, bool]: (proton_path, prefix_path, act_proton_path, is_proton, ok)
    """
    # Steam oyunları vapor (Aurora motoru) üzerinden başlatılır: ESGO'nun
    # kendi Proton/prefix seçimi uygulanmaz, Steam'in compatdata'sı kullanılır.
    if game.source == "steam" and not is_patch:
        return "", "", "", False, True
    proton_path = clean_path(game.custom_wine or config.proton_path)
    prefix_path = clean_path(game.custom_prefix)
    if is_patch:
        if config.prefix_path:
            prefix_path = str(Path(config.prefix_path) / "installation")
        from esgo.core.tool_manager import find_any_wine_in_esgo_bin, get_tool_path

        auto_wine = get_tool_path("soda") or get_tool_path("proton") or find_any_wine_in_esgo_bin()
        if auto_wine:
            if os.path.isfile(auto_wine) and os.access(auto_wine, os.X_OK):
                proton_path = auto_wine
            elif os.path.isdir(auto_wine):
                proton_path = auto_wine
    if not prefix_path and config.prefix_path:
        prefix_path = str(Path(config.prefix_path) / game.safe_name())
    is_epic_launch = game.source in ("epic", "steam") and bool(game.platform_id) and not is_patch
    if not proton_path or proton_path.lower() == "q":
        if is_epic_launch:
            proton_path = ""
        else:
            msg = "[HATA] Herhangi bir Proton/Wine sürümü seçili değil veya geçersiz ('q')! Ayarlardan geçerli bir yol seçin."
            print(msg)
            logger.error(msg)
            return proton_path, prefix_path, "", False, False
    act_proton_path = proton_path
    is_proton = False
    if proton_path:
        if os.path.isdir(proton_path):
            if os.path.exists(str(Path(proton_path) / "proton")):
                act_proton_path = str(Path(proton_path) / "proton")
                is_proton = True
            elif os.path.exists(str(Path(proton_path) / "wine")):
                act_proton_path = str(Path(proton_path) / "wine")
            elif os.path.exists(str(Path(proton_path) / "bin" / "wine")):
                act_proton_path = str(Path(proton_path) / "bin" / "wine")
            else:
                msg = f"[HATA] Seçilen Proton/Wine dizininde çalıştırılabilir bulunamadı: {proton_path}"
                print(msg)
                logger.error(msg)
                return proton_path, prefix_path, "", False, False
        else:
            is_proton = "proton" in os.path.basename(act_proton_path).lower()
    if proton_path and not _is_executable_file(act_proton_path):
        msg = f"[HATA] Seçilen Proton/Wine çalıştırılabilir değil veya bulunamadı: {act_proton_path}"
        print(msg)
        logger.error(msg)
        return proton_path, prefix_path, act_proton_path, is_proton, False
    # Prefix temizleme doğrulamadan sonra: geçersiz yapılandırmada prefix silinmez.
    if clear_prefix and prefix_path and os.path.exists(prefix_path):
        if dry_run:
            if config.verbose_output:
                print(f"[DRY-RUN] Prefix temizlenecekti: {prefix_path}")
        else:
            if config.verbose_output:
                print(f"[BİLGİ] Prefix temizleniyor: {prefix_path}")
            if not safe_rmtree(prefix_path):
                return proton_path, prefix_path, "", False, False
            os.makedirs(prefix_path, exist_ok=True)
    return proton_path, prefix_path, act_proton_path, is_proton, True


def _apply_shader_cache_env(env: dict[str, str], prefix_path: str, dry_run: bool = False) -> bool:
    """
    Prefix altındaki DXVK/GL/VKD3D shader önbelleklerini hazırlar ve env'e yazar.

    Dizinler yalnızca gerçek başlatmada oluşturulur; dry-run'da sadece env
    önizlemesi yapılır. Kullanıcı/ortam değerleri `setdefault` ile korunur.

    Args:
        env (dict[str, str]): Güncellenecek ortam sözlüğü.
        prefix_path (str): Prefix (veya Steam compat data) dizini.
        dry_run (bool, optional): True ise diske dizin oluşturulmaz. Varsayılan: False.

    Returns:
        bool: Env anahtarları yazıldıysa True, prefix yoksa/disk hatasında False.
    """
    if not prefix_path:
        return False
    caches: tuple[tuple[str, str], ...] = (
        ("DXVK_STATE_CACHE_PATH", "dxvk_cache"),
        ("__GL_SHADER_DISK_CACHE_PATH", "nv_cache"),
        ("VKD3D_SHADER_CACHE_PATH", "vkd3d_cache"),
    )
    if not dry_run:
        try:
            for _, dir_name in caches:
                (Path(prefix_path) / dir_name).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            logger.debug(f"Cache dizinleri hazirlanamadi ({prefix_path}): {e}")
            return False
    for key, dir_name in caches:
        env.setdefault(key, str(Path(prefix_path) / dir_name))
    env.setdefault("__GL_SHADER_DISK_CACHE", "1")
    return True


def _configure_launch_env(
    game: GameEntry, config: EsgoConfig, proton_path: str, is_proton: bool, env: dict[str, str],
    prefix_path: str = "", dry_run: bool = False,
) -> None:
    """
    Uyumluluk ve performans ortam değişkenlerini uygular.

    MangoHud, GameMode, Wined3D, Esync/Fsync, DLL overrides, X11/Wayland,
    Windows sürümü, upscaling ve shader önbellek bayraklarını env sözlüğüne yazar.

    Args:
        game (GameEntry): Oyun ayarları.
        config (EsgoConfig): Global ayarlar (verbose için).
        proton_path (str): Seçili proton/wine yolu (is_proton kararı için).
        is_proton (bool): Proton mu wine mı?
        env (dict[str, str]): Güncellenecek ortam sözlüğü (yerinde değişir).
        prefix_path (str, optional): Shader önbelleklerinin tutulacağı prefix.
        dry_run (bool, optional): True ise önbellek dizinleri oluşturulmaz.
    """
    if game.use_win32_prefix:
        env["WINEARCH"] = "win32"
        if config.verbose_output:
            print("[BİLGİ] 32-bit uyumluluk modu (WINEARCH=win32) kullanılıyor.")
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
    final_overrides = game.dll_overrides
    if game.use_wined3d:
        env["VK_ICD_FILENAMES"] = "/dev/null"
        env["VK_DRIVER_FILES"] = "/dev/null"
        if config.verbose_output:
            print("[BİLGİ] Wined3D aktif: Vulkan sürücüleri gizlendi (OpenGL zorlanıyor).")
        if not is_proton:
            final_overrides = _D3D_OVERRIDE_RE.sub("", final_overrides).strip("; ")
            wined3d_rules = "d3d9=b;d3d10=b;d3d11=b"
            final_overrides = f"{wined3d_rules};{final_overrides}" if final_overrides else wined3d_rules
            if config.verbose_output:
                print("[BİLGİ] Sistem Wine için Wined3D DLL kuralları eklendi.")
    if final_overrides:
        clean_overrides = final_overrides.strip("; ").replace(";;", ";")
        env["WINEDLLOVERRIDES"] = clean_overrides
        if config.verbose_output:
            print(f"[BİLGİ] DLL Overrides uygulanıyor: {clean_overrides}")
    if game.force_x11:
        env.pop("WAYLAND_DISPLAY", None)
        env["XDG_SESSION_TYPE"] = "x11"
        env["SDL_VIDEODRIVER"] = "x11"
        if config.verbose_output:
            print("[BİLGİ] Wayland devre dışı bırakıldı, X11 zorlanıyor.")
    env["WINEDEBUG"] = "-all"
    if game.force_winxp:
        env["WINE_WINDOWS_VERSION"] = "winxp"
        if config.verbose_output:
            print("[BİLGİ] Windows XP uyumluluk modu zorlanıyor.")
    if game.use_upscaling:
        env["PROTON_ENABLE_NVAPI"] = "1"
        env["DXVK_ENABLE_NVAPI"] = "1"
        env["VKD3D_CONFIG"] = "dxr"
        env["WINE_FULLSCREEN_FSR"] = "1"
        if config.verbose_output:
            print("[BİLGİ] Yükseltme ve RT (DLSS/FSR/NVAPI) özellikleri aktif edildi.")
    if game.use_dxvk_hud:
        env["DXVK_HUD"] = "full"
        if config.verbose_output:
            print("[BİLGİ] DXVK Ekran Göstergesi (HUD) aktif edildi.")
    fps_limit = game.fps_limit
    if fps_limit and fps_limit.isdigit():
        env["DXVK_FRAME_RATE"] = fps_limit
        if game.use_mangohud:
            env["MANGOHUD_CONFIG"] = f"fps_limit={fps_limit},gl_vsync=0"
        if config.verbose_output:
            print(f"[BİLGİ] Oyunun FPS'i {fps_limit} olarak sınırlandırıldı.")
    cache_prefix: str = (
        prefix_path
        or env.get("WINEPREFIX", "")
        or env.get("STEAM_COMPAT_DATA_PATH", "")
    )
    if _apply_shader_cache_env(env, cache_prefix, dry_run=dry_run):
        if config.verbose_output:
            print("[BİLGİ] Shader önbellekleri prefix altında tutuluyor.")
    _apply_user_env(env, game.env_vars)
    if game.dll_overrides:
        game.dll_overrides = game.dll_overrides.strip("; ").replace(";;", ";")


def _build_base_command(
    game: GameEntry,
    config: EsgoConfig,
    proton_path: str,
    is_proton: bool,
    prefix_path: str,
    act_proton_path: str,
    env: dict[str, str],
    dry_run: bool,
) -> List[str]:
    """
    Proton/Wine/umu-run temel komutunu ve ilgili env değişkenlerini oluşturur.

    Native Proton, umu-run ve sistem Wine ayrımını yapar; prefix ve
    Steam dizinlerini oluşturur. Env sözlüğü yerinde güncellenir.

    Args:
        game (GameEntry): Oyun nesnesi.
        config (EsgoConfig): Global ayarlar.
        proton_path (str): Çözümlenmiş proton/wine yolu.
        is_proton (bool): Proton mu?
        prefix_path (str): Wineprefix yolu.
        act_proton_path (str): Gerçek çalıştırılabilir yolu.
        env (dict[str, str]): Güncellenecek ortam sözlüğü.
        dry_run (bool): Önizleme modu (dizin oluşturmayı atlar).

    Returns:
        List[str]: Temel komut listesi (wine/proton/umu-run ön eki).
    """
    cmd: List[str] = []
    if not proton_path:
        return cmd
    if is_proton:
        effective_method = _resolve_launch_method(game, config)
        if effective_method == "umu-run":
            umu_run_path = shutil.which("umu-run")
            if not umu_run_path:
                msg = "[HATA] umu-run bulunamadı! Lütfen sisteminize kurun: https://github.com/Open-Wine-Components/umu-launcher"
                print(msg)
                logger.error(msg)
                return []
            if prefix_path and not dry_run:
                os.makedirs(prefix_path, exist_ok=True)
            if prefix_path:
                env["WINEPREFIX"] = prefix_path
            env["PROTONPATH"] = os.path.dirname(act_proton_path) if os.path.isfile(act_proton_path) else act_proton_path
            env["GAMEID"] = game.umu_id if game.umu_id else "umu-default"
            cmd = [umu_run_path]
            if config.verbose_output:
                print("[BİLGİ] umu-run başlatıcısı kullanılıyor (Steam Linux Runtime konteynırı).")
        else:
            cmd = [act_proton_path, "run"]
            if config.verbose_output:
                print("[BİLGİ] Native Proton başlatıcısı kullanılıyor.")
            if prefix_path and not dry_run:
                os.makedirs(prefix_path, exist_ok=True)
            if prefix_path:
                env["STEAM_COMPAT_DATA_PATH"] = prefix_path
            steam_path = os.path.expanduser("~/.local/share/Steam")
            if not dry_run and not os.path.exists(steam_path):
                try:
                    os.makedirs(steam_path, exist_ok=True)
                    if config.verbose_output:
                        print("[BİLGİ] Steam klasörü bulunamadı, Proton için sahte bir dizin oluşturuldu.")
                except Exception as e:
                    logger.warning(f"Proton icin Steam klasoru olusturulamadi: {e}")
            env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = steam_path
            env["STEAM_COMPAT_APP_ID"] = game.umu_id if game.umu_id else "0"
            if game.umu_id and config.verbose_output:
                print(f"[BİLGİ] Oyun ID'si (STEAM_COMPAT_APP_ID) kullanılıyor: {game.umu_id}")
    else:
        logger.info("Sistem wine'i ile calistiriliyor.")
        cmd = [act_proton_path]
        if prefix_path and not dry_run:
            os.makedirs(prefix_path, exist_ok=True)
        if prefix_path:
            env["WINEPREFIX"] = prefix_path
    return cmd


def _setup_logging_file(game: GameEntry, config: EsgoConfig, env: dict[str, str]) -> str | None:
    """
    Log dizinini hazırlar, rotasyon uygular ve log başlığını yazar.

    Args:
        game (GameEntry): Oyun nesnesi.
        config (EsgoConfig): Global ayarlar.
        env (dict[str, str]): Güncellenecek ortam (UMU_LOG/WINEDEBUG eklenir).

    Returns:
        str | None: Oluşturulan log dosya yolu veya hata durumunda None.
    """
    log_dir = config.get_log_dir()
    os.makedirs(log_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = game.safe_name()
    log_file = str(Path(log_dir) / f"{safe_name}_{ts}.log")
    try:
        # Log başlığındaki env listesi gerçek değerleri göstersin diye
        # UMU_LOG/WINEDEBUG dosya yazılmadan önce ayarlanır.
        env["UMU_LOG"] = "1"
        env["WINEDEBUG"] = "err+seh,err+module,fixme-all"
        existing_logs = glob.glob(str(Path(log_dir) / f"{safe_name}_*.log"))
        existing_logs.sort(key=os.path.getmtime)
        if len(existing_logs) >= 5:
            for old_log in existing_logs[:-4]:
                try:
                    os.remove(old_log)
                except OSError as exc:
                    logger.debug(f"Eski log silinemedi ({old_log}): {exc}")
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
            f.write("Ortam değişkenleri (ESGO):\n")
            for line in _format_env_lines(env):
                f.write(f"{line}\n")
            f.write("------------------------------------------\n\n")
        return log_file
    except Exception as e:
        logger.warning(f"Log dosyasi yazilamadi, loglama devre disi birakiliyor: {e}")
        return None


def _virtual_desktop_suffix(game: GameEntry) -> str:
    """
    Sanal masaüstü açıksa wrapper komutuna eklenecek explorer parçasını üretir.

    Args:
        game (GameEntry): Oyun kaydı.

    Returns:
        str: Açıkken " explorer /desktop=ESGO,<ÇÖZÜNÜRLÜK>", kapalıyken boş string.
    """
    if not game.use_virtual_desktop:
        return ""
    res: str = game.virtual_desktop_res or "1280x720"
    return " " + shlex.join(["explorer", f"/desktop=ESGO,{res}"])


def _apply_epic_wrapper(
    game: GameEntry,
    config: EsgoConfig,
    proton_path: str,
    is_proton: bool,
    prefix_path: str,
    act_proton_path: str,
    legendary: str,
    env: dict[str, str],
) -> List[str]:
    """
    Epic (Legendary) oyunları için wrapper komutunu oluşturur.

    Umu-run veya native Proton wrapper ya da doğrudan wine ile Legendary
    launch komutunu hazırlar.

    Args:
        game (GameEntry): Epic oyunu.
        config (EsgoConfig): Global ayarlar.
        proton_path (str): Proton yolu.
        is_proton (bool): Proton mu?
        prefix_path (str): Prefix yolu.
        act_proton_path (str): Gerçek proton/wine binary.
        legendary (str): Legendary binary yolu.
        env (dict[str, str]): Güncellenecek ortam sözlüğü.

    Returns:
        List[str]: Legendary launch komutu (wrapper dahil).
    """
    cmd: List[str] = [legendary, "launch", game.platform_id]
    if game.epic_offline:
        cmd.append("--offline")
    if act_proton_path:
        if is_proton:
            effective_method = _resolve_launch_method(game, config)
            if effective_method == "umu-run":
                umu_run_path = shutil.which("umu-run")
                if umu_run_path:
                    env["PROTONPATH"] = os.path.dirname(act_proton_path) if os.path.isfile(act_proton_path) else act_proton_path
                    env["GAMEID"] = game.platform_id
                    env["STORE"] = "egs"
                    wrapper_cmd = shlex.join([umu_run_path]) + _virtual_desktop_suffix(game)
                    cmd.extend(["--no-wine", "--wrapper", wrapper_cmd])
                    if config.verbose_output:
                        print("[BİLGİ] Legendary, umu-run wrapper sistemi ile başlatılıyor.")
                else:
                    env["STEAM_COMPAT_DATA_PATH"] = prefix_path if prefix_path else os.path.expanduser("~/.steam/root/steamapps/compatdata/" + game.platform_id)
                    env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = os.path.expanduser("~/.local/share/Steam")
                    env["GAMEID"] = game.platform_id
                    wrapper_cmd = shlex.join([act_proton_path, "run"]) + _virtual_desktop_suffix(game)
                    cmd.extend(["--no-wine", "--wrapper", wrapper_cmd])
                    if config.verbose_output:
                        print("[BİLGİ] Legendary, Native Proton wrapper sistemi ile başlatılıyor (umu-run bulunamadı).")
            else:
                env["STEAM_COMPAT_DATA_PATH"] = prefix_path if prefix_path else os.path.expanduser("~/.steam/root/steamapps/compatdata/" + game.platform_id)
                env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = os.path.expanduser("~/.local/share/Steam")
                env["GAMEID"] = game.platform_id
                wrapper_cmd = shlex.join([act_proton_path, "run"]) + _virtual_desktop_suffix(game)
                cmd.extend(["--no-wine", "--wrapper", wrapper_cmd])
                if config.verbose_output:
                    print("[BİLGİ] Legendary, Native Proton wrapper sistemi ile başlatılıyor.")
        else:
            wine_bin = act_proton_path
            cmd.extend(["--wine", wine_bin])
            if prefix_path:
                cmd.extend(["--wine-prefix", prefix_path])
    if game.arguments:
        cmd.extend(["--args", game.arguments])
    return cmd


def _epic_legendary_path(game: GameEntry, is_epic_launch: bool) -> Optional[str]:
    """
    Epic başlatması için legendary ikili yolunu çözer.

    Args:
        game: Oyun kaydı.
        is_epic_launch: Epic başlatma yolu aktif mi.

    Returns:
        Legendary yolu; Epic dışı başlatmada boş dizgi; Epic oyunu olup
        araç yoksa None (çağıran başlatmayı durdurur).
    """
    if not (is_epic_launch and game.source == "epic"):
        return ""
    from esgo.core.tool_manager import get_tool_path

    legendary = get_tool_path("legendary")
    if not legendary:
        msg = "[HATA] Epic oyunu başlatılamıyor: legendary aracı bulunamadı. 'esgo_cli.py update-tools legendary' komutunu çalıştırın."
        print(msg)
        logger.error(msg)
        return None
    return legendary


def _build_steam_launch(
    game: GameEntry, env: dict[str, str], config: Optional[EsgoConfig] = None
) -> Optional[List[str]]:
    """
    Steam oyununu vapor üzerinden başlatma komutunu kurar ve ortamı temizler.

    vapor (Aurora motoru) Steam'in compatdata prefix'ini kendisi seçer;
    ESGO'nun kendi Proton/prefix ortam değişkenleri miras bırakılmaz.
    Steam Cloud/anti-cheat karar bayrakları oyun ayarı, yoksa genel
    ayardan çözülür.

    Args:
        game: Oyun kaydı.
        env: Temizlenecek ortam sözlüğü (yerinde değiştirilir).
        config: Genel Steam Cloud politikası yedeği için yapılandırma.

    Returns:
        vapor başlatma komutu; vapor bulunamazsa veya argümanlar
        ayrıştırılamazsa None (çağıran başlatmayı durdurur).
    """
    from esgo.core.tool_manager import get_tool_path

    vapor = get_tool_path("vapor")
    if not vapor:
        msg = "[HATA] Steam oyunu başlatılamıyor: vapor aracı bulunamadı. Vapor binary'sini '~/.local/share/esgo/bin/vapor' altına kopyalayın veya PATH'e ekleyin (bkz. Aurora docs/CLI.md)."
        print(msg)
        logger.error(msg)
        return None
    # ESGO'nun kendi Proton/prefix ortamını vapor'a miras bırakma:
    # vapor (Aurora motoru) Steam'in compatdata prefix'ini kendisi
    # seçer; resmi Steam rotasında da ortamı Steam kurmalıdır.
    for _key in (
        "STEAM_COMPAT_DATA_PATH",
        "STEAM_COMPAT_CLIENT_INSTALL_PATH",
        "STEAM_COMPAT_APP_ID",
        "STEAM_COMPAT_INSTALL_PATH",
        "WINEPREFIX",
        "DXVK_STATE_CACHE_PATH",
        "VKD3D_SHADER_CACHE_PATH",
        "__GL_SHADER_DISK_CACHE",
        "__GL_SHADER_DISK_CACHE_PATH",
        "WINEDEBUG",
    ):
        env.pop(_key, None)
    cmd = [vapor, "launch", game.platform_id]
    policy = (game.steam_cloud_policy or (config.steam_cloud_policy if config else "") or "").strip().lower()
    if policy in ("keep-local", "keep-cloud", "no-cloud"):
        cmd.append(f"--{policy}")
    elif policy not in ("", "ask"):
        logger.warning(f"Bilinmeyen Steam Cloud politikasi yok sayildi: {policy}")
    if game.steam_accept_anti_cheat:
        cmd.append("--accept-anti-cheat")
    proton_choice = (game.steam_proton or "").strip()
    if proton_choice:
        cmd += ["--proton", proton_choice]
    if game.arguments:
        try:
            cmd += ["--"] + shlex.split(game.arguments)
        except ValueError as e:
            msg = f"[HATA] Başlatma parametreleri okunamadı: {e}"
            print(msg)
            logger.error(msg)
            return None
    return cmd


def _append_exe_and_args(
    game: GameEntry, exe: str, is_epic_launch: bool, cmd: List[str]
) -> Optional[str]:
    """
    Sanal masaüstü, EXE ve oyun argümanlarını komuta ekler; çalışma dizinini çözer.

    Args:
        game: Oyun kaydı (sanal masaüstü ve argüman ayarları buradan okunur).
        exe: Çalıştırılabilir dosya yolu.
        is_epic_launch: Epic başlatmasında EXE/argümanlar köprüye eklenmez.
        cmd: Üzerine eklenecek komut listesi (yerinde değiştirilir).

    Returns:
        Oyunun çalışma dizini; argümanlar ayrıştırılamazsa None
        (çağıran başlatmayı durdurur).
    """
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
            return None
        if not is_epic_launch:
            cmd.extend(parsed_args)

    return os.path.dirname(exe) if exe and os.path.isfile(exe) else os.path.expanduser("~")


def _apply_prelaunch_winetricks(
    game: GameEntry, env: dict[str, str], prefix_path: str, proton_path: str
) -> None:
    """
    Oyun başlamadan önce tanımlı winetricks paketlerini prefix'e kurar.

    Args:
        game: Oyun kaydı (`winetricks` alanı paket listesini içerir).
        env: Ortam değişkenleri (prefix önceliği için okunur).
        prefix_path: Çözümlenmiş prefix yolu (env'de yoksa yedek).
        proton_path: Çözümlenmiş Proton/Wine yolu.
    """
    if not game.winetricks:
        return
    from esgo.runners.winetricks_mgr import is_winetricks_available, run_winetricks

    if is_winetricks_available():
        wt_packages = game.winetricks.split()
        print(f"[Winetricks] Paketler kuruluyor: {game.winetricks}")
        prefix_for_wt = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or prefix_path
        success, msg = run_winetricks(prefix_for_wt, proton_path, packages=wt_packages)
        if not success:
            print(f"[UYARI] Winetricks başarısız: {msg}")
        else:
            print(f"[Winetricks] Tamamlandı.")
    else:
        print(f"[UYARI] winetricks sistemde bulunamadı, paketler atlanıyor.")


def _print_verbose_launch(
    game: GameEntry,
    config: EsgoConfig,
    proton_path: str,
    prefix_path: str,
    cmd: List[str],
    env: dict[str, str],
) -> None:
    """
    Başlatma öncesi araç/prefix/komut ve ortam özetini basar (verbose ise).

    Args:
        game: Oyun kaydı (Steam rotası tespiti için).
        config: Global yapılandırma (`verbose_output` bayrağı buradan okunur).
        proton_path: Çözümlenmiş Proton/Wine yolu.
        prefix_path: Çözümlenmiş prefix yolu.
        cmd: Çalıştırılacak tam komut.
        env: Ortama uygulanacak değişkenler.
    """
    if not config.verbose_output:
        return
    if game.source == "steam":
        print("Araç    : vapor (Aurora motoru)")
        print("Prefix  : Steam compatdata (vapor belirler)")
    else:
        print(f"Araç    : {proton_path or 'Legendary varsayılanı'}")
        print(f"Prefix  : {prefix_path}")
    print(f"Komut   : {shlex.join(cmd)}")
    for line in _format_env_lines(env):
        print(line)
    print()
    print("Oyundan çıkmak veya zorla kapatmak için Ctrl+C'ye basabilirsiniz.")


def _resolve_runner_command(
    game: GameEntry,
    config: EsgoConfig,
    proton_path: str,
    act_proton_path: str,
    is_proton: bool,
    prefix_path: str,
    env: dict[str, str],
    dry_run: bool,
) -> Optional[List[str]]:
    """
    Yönteme göre temel başlatma komutunu kurar ve ortam değişkenlerini ayarlar.

    Proton yoksa boş komut döner; umu-run seçilip bulunamazsa None döner
    (çağıran başlatmayı durdurur). Prefix dizini dry-run dışında açılır.

    Args:
        game: Oyun kaydı (umu ID ve yöntem seçimi için).
        config: Global yapılandırma (verbose ve yöntem çözümü için).
        proton_path: Çözümlenmiş Proton/Wine kökü; boşsa komut kurulmaz.
        act_proton_path: Çalıştırılacak proton/wine ikili yolu.
        is_proton: Proton dalı aktif mi (değilse sistem wine dalı).
        prefix_path: Çözümlenmiş prefix yolu.
        env: Üzerine yazılacak ortam sözlüğü (yerinde değiştirilir).
        dry_run: Önizleme modunda dizin açılışı atlanır.

    Returns:
        Temel komut listesi veya durdurma işareti olarak None.
    """
    if not proton_path:
        return []
    elif is_proton:
        effective_method = _resolve_launch_method(game, config)

        if effective_method == "umu-run":
            # umu-run ile başlatma
            umu_run_path = shutil.which("umu-run")
            if not umu_run_path:
                msg = "[HATA] umu-run bulunamadı! Lütfen sisteminize kurun: https://github.com/Open-Wine-Components/umu-launcher"
                print(msg)
                logger.error(msg)
                return None

            if prefix_path:
                if not dry_run:
                    os.makedirs(prefix_path, exist_ok=True)
                env["WINEPREFIX"] = prefix_path

            env["PROTONPATH"] = os.path.dirname(act_proton_path) if os.path.isfile(act_proton_path) else act_proton_path

            if game.umu_id:
                env["GAMEID"] = game.umu_id
            else:
                env["GAMEID"] = "umu-default"

            if config.verbose_output: print("[BİLGİ] umu-run başlatıcısı kullanılıyor (Steam Linux Runtime konteynırı).")
            return [umu_run_path]
        else:
            # Native Proton ile başlatma
            if config.verbose_output: print("[BİLGİ] Native Proton başlatıcısı kullanılıyor.")

            if prefix_path:
                if not dry_run:
                    os.makedirs(prefix_path, exist_ok=True)
                env["STEAM_COMPAT_DATA_PATH"] = prefix_path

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
            return [act_proton_path, "run"]

    else:
        # Sistem Wine
        logger.info("Sistem wine'i ile calistiriliyor.")
        if prefix_path:
            if not dry_run:
                os.makedirs(prefix_path, exist_ok=True)
            env["WINEPREFIX"] = prefix_path
        return [act_proton_path]


def _install_signal_handlers() -> Tuple[object, object]:
    """
    SIGTERM/SIGINT için bayrak işleyicisini kurar ve öncekileri döndürür.

    Returns:
        (Önceki SIGTERM işleyicisi, önceki SIGINT işleyicisi) çifti;
        geri yükleme `_restore_signal_handlers` ile yapılır.
    """
    prev_term = signal.signal(signal.SIGTERM, _sigterm_handler)
    prev_int = signal.signal(signal.SIGINT, _sigterm_handler)
    return prev_term, prev_int


def _restore_signal_handlers(prev_term: object, prev_int: object) -> None:
    """
    `_install_signal_handlers` öncesi işleyicileri geri yükler.

    Args:
        prev_term: Geri yüklenecek önceki SIGTERM işleyicisi.
        prev_int: Geri yüklenecek önceki SIGINT işleyicisi.
    """
    signal.signal(signal.SIGTERM, prev_term)  # type: ignore[arg-type]
    signal.signal(signal.SIGINT, prev_int)  # type: ignore[arg-type]


def launch_game(
    game: GameEntry,
    config: EsgoConfig,
    use_logging: bool = False,
    clear_prefix: bool = False,
    dry_run: bool = False,
    is_patch: bool = False,
) -> None:
    """
    Oyunu başlatır; başlatmanın etrafındaki sinyal işleyicilerini yönetir.

    `_sigterm_handler` yalnızca oyun çalışırken kurulu kalır; `_launch_game_impl`
    dönüşünde (erken çıkış dahil) önceki işleyiciler geri yüklenir. Aksi hâlde
    sonraki menü Ctrl+C'leri bayrak işleyicisine takılıp etkisiz kalırdı.

    Args:
        game: Başlatılacak oyun kaydı.
        config: Global ESGO yapılandırması.
        use_logging: Oyun çıktısının log dosyasına yazılıp yazılmayacağı.
        clear_prefix: Başlatma öncesi prefix'in sıfırlanıp sıfırlanmayacağı.
        dry_run: Gerçek çalıştırma yapmadan önizleme yapma bayrağı.
        is_patch: Harici kurulum/yama EXE'si çalıştırma bayrağı.
    """
    prev_term, prev_int = _install_signal_handlers()
    try:
        _launch_game_impl(
            game,
            config,
            use_logging=use_logging,
            clear_prefix=clear_prefix,
            dry_run=dry_run,
            is_patch=is_patch,
        )
    finally:
        _restore_signal_handlers(prev_term, prev_int)


def _launch_game_impl(
    game: GameEntry,
    config: EsgoConfig,
    use_logging: bool = False,
    clear_prefix: bool = False,
    dry_run: bool = False,
    is_patch: bool = False,
) -> None:
    """
    Belirtilen oyunu yapılandırılmış Wine/Proton/UMU ortamında başlatır ve sürecini yönetir.

    İşlem Akışı:
    1. Çalıştırılabilir dosya (.exe) doğrulanır (Epic oyunları hariç).
    2. Proton ve Wine Prefix yolları çözümlenir (özel prefix veya otomatik oluşturulan prefix).
    3. Prefix temizleme bayrağı kontrol edilir (`clear_prefix`).
    4. Ortam değişkenleri (MangoHud, GameMode, Wined3D, Esync/Fsync, DLL overrides) uygulanır.
    5. GameScope, Taskset veya Sandbox sarmalayıcıları eklenir.
    6. Önizleme modu (`dry_run`) ise komut ve ortam ekrana yazdırılır; değilse süreç başlatılır.

    Args:
        game (GameEntry): Başlatılacak oyun meta veri modeli.
        config (EsgoConfig): ESGO global ayarlar nesnesi.
        use_logging (bool, optional): Oyun çıktısının log dosyasına yazılıp yazılmayacağı. Defaults to False.
        clear_prefix (bool, optional): Başlatma öncesi prefix'in sıfırlanıp sıfırlanmayacağı. Defaults to False.
        dry_run (bool, optional): Gerçek çalıştırma yapmadan önizleme yapma bayrağı. Defaults to False.
        is_patch (bool, optional): Harici kurulum/yama EXE'si çalıştırma bayrağı. Defaults to False.
    """
    global _SIGTERM_RECEIVED, _STOP_SIGNAL_NAME
    _SIGTERM_RECEIVED = False
    _STOP_SIGNAL_NAME = ""
    logger.info(f"Oyun calistirma tetiklendi: {game.name}")

    exe, is_epic_launch, ok = _validate_exe(game, is_patch)
    if not ok:
        return
    proton_path, prefix_path, act_proton_path, is_proton, ok = _resolve_proton_prefix(
        game, config, is_patch, dry_run, clear_prefix
    )
    if not ok:
        return
    env = os.environ.copy()
    cmd: List[str] = []
    legendary = _epic_legendary_path(game, is_epic_launch)
    if legendary is None:
        return

    resolved_cmd = _resolve_runner_command(
        game, config, proton_path, act_proton_path, is_proton, prefix_path, env, dry_run
    )
    if resolved_cmd is None:
        return
    cmd = resolved_cmd

    _configure_launch_env(game, config, proton_path, is_proton, env, prefix_path, dry_run=dry_run)

    game_dir = _append_exe_and_args(game, exe, is_epic_launch, cmd)
    if game_dir is None:
        return

    if is_epic_launch:
        if game.source == "steam":
            if config.download_path:
                from esgo.platforms.steam import ensure_library_registered

                ensure_library_registered(config.download_path)
            steam_cmd = _build_steam_launch(game, env, config)
            if steam_cmd is None:
                return
            cmd = steam_cmd
        else:
            cmd = _apply_epic_wrapper(game, config, proton_path, is_proton, prefix_path, act_proton_path, legendary, env)
            # Wrapper kendi prefix'ini (STEAM_COMPAT_DATA_PATH) atadıysa önbellekleri
            # oraya yönlendir; prefix_path boşsa bu ikinci çağrı tamamlar.
            _apply_shader_cache_env(
                env,
                prefix_path or env.get("STEAM_COMPAT_DATA_PATH", ""),
                dry_run=dry_run,
            )

    log_file: str | None = None
    if use_logging and not dry_run:
        log_file = _setup_logging_file(game, config, env)
        print(f"\n[{game.name}] Başlatılıyor... (Log Kaydı: {'AKTİF' if log_file else 'BAŞARISIZ'})")
    elif dry_run:
        pass
    else:
        print(f"\n[{game.name}] Başlatılıyor...")

    cmd = _apply_command_wrappers(cmd, game)

    # Winetricks: oyun başlamadan önce gerekli paketleri prefix'e kur
    if not dry_run and not is_epic_launch:
        _apply_prelaunch_winetricks(game, env, prefix_path, proton_path)

    env["_ESGO_PREFIX_PATH"] = prefix_path
    env["_ESGO_PROTON_PATH"] = act_proton_path

    if dry_run:
        _print_dry_run(game, cmd, env, prefix_path, proton_path, use_logging)
        return

    _print_verbose_launch(game, config, proton_path, prefix_path, cmd, env)

    _run_process(cmd, env, game_dir, log_file, game.name, exe, game.safe_name(), config)


def _cleanup_orphans(game_exe: str, cwd: str, env: dict[str, str]) -> None:
    """
    Arka planda asılı kalan oyun ve Wine/Proton süreçlerini tespit edip sonlandırır.

    Args:
        game_exe (str): Oyun çalıştırılabilir dosya yolu.
        cwd (str): Oyun çalışma dizini.
        env (dict[str, str]): Çalıştırma ortam değişkenleri.
    """
    try:
        game_exe_base = os.path.basename(game_exe).lower() if game_exe else ""
        game_exe_name_no_ext = os.path.splitext(game_exe_base)[0] if game_exe_base else ""
        game_dir_lower = os.path.abspath(cwd).lower() if cwd else ""
        target_prefix = env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH")
        target_prefix_abs = os.path.abspath(target_prefix) if target_prefix else None
        target_prefix_clean = target_prefix_abs.lower() if target_prefix_abs else None

        killed_count = 0
        target_pids: List[int] = []
        self_pid = os.getpid()
        self_pgid = os.getpgid(self_pid)

        for proc in psutil.process_iter(["pid", "name"]):
            try:
                p_info = proc.info
                p_pid = p_info.get("pid")

                # Launcher veya parent süreçleri kapatmayı engelle
                if p_pid == self_pid or p_pid == os.getppid():
                    continue

                try:
                    if os.getpgid(p_pid) == self_pgid:
                        continue
                except (OSError, ProcessLookupError) as pgid_err:
                    logger.debug(f"pgid kontrol hatasi: {pgid_err}")

                p_name = (p_info.get("name") or "").lower()

                is_candidate = False
                if game_exe_name_no_ext and len(game_exe_name_no_ext) >= 3:
                    if game_exe_name_no_ext == p_name or (game_exe_name_no_ext + ".exe") == p_name:
                        is_candidate = True

                if p_name in ("wineserver", "wine", "wine64", "winedbg"):
                    is_candidate = True

                if not is_candidate:
                    continue

                try:
                    p_cmdline = proc.cmdline() or []
                except Exception as cmdline_err:
                    logger.debug(f"cmdline alinamadi: {cmdline_err}")
                    p_cmdline = []

                try:
                    p_exe = (proc.exe() or "").lower()
                except Exception as pexe_err:
                    logger.debug(f"proc exe alinamadi: {pexe_err}")
                    p_exe = ""

                full_cmd = " ".join(p_cmdline).lower()
                is_target = False

                if game_exe_name_no_ext and len(game_exe_name_no_ext) >= 3:
                    if game_exe_name_no_ext == p_name or (game_exe_name_no_ext + ".exe") == p_name:
                        is_target = True
                    elif game_exe_name_no_ext in full_cmd:
                        if game_dir_lower and game_dir_lower in full_cmd:
                            is_target = True
                        elif target_prefix_clean and target_prefix_clean in full_cmd:
                            is_target = True
                        elif any(w in p_name or w in full_cmd for w in ("wine", "wineserver")):
                            is_target = True

                if not is_target:
                    if target_prefix_clean and target_prefix_clean in full_cmd:
                        if p_name not in ("python", "python3", "bash", "zsh", "sh", "systemd"):
                            is_target = True
                    elif game_dir_lower and (game_dir_lower in p_exe or game_dir_lower in full_cmd):
                        if p_name not in ("python", "python3", "bash", "zsh", "sh", "systemd"):
                            is_target = True

                if not is_target and p_name in ("wineserver", "wine", "wine64", "winedbg"):
                    if target_prefix_clean:
                        try:
                            p_env = proc.environ() or {}
                            proc_p = p_env.get("WINEPREFIX") or p_env.get("STEAM_COMPAT_DATA_PATH")
                            if proc_p and os.path.abspath(proc_p).lower() == target_prefix_clean:
                                is_target = True
                        except Exception as env_err:
                            logger.debug(f"proc environ okunamadi: {env_err}")

                if is_target and p_pid is not None:
                    target_pids.append(p_pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied) as proc_err:
                logger.debug(f"Surec erisimi atlandi: {proc_err}")
            except Exception as loop_err:
                logger.debug(f"Yetim surec dongu hatasi: {loop_err}")

        if target_pids:
            # Doğrudan SIGKILL yerine TERM zarfı: kayıtların diske yazılmasına
            # süre tanınır, yanıt vermeyenler reap_pids tarafından KILL'lenir.
            from esgo.core.download_manager import reap_pids

            killed_count = reap_pids(target_pids)

        if killed_count > 0:
            if env.get("_ESGO_VERBOSE", "1") == "1":
                print(f"[TEMİZLİK] Arka planda asılı kalan {killed_count} süreç (oyun/wine) sonlandırıldı.")

        # wineserver -k ile prefix'i temizle
        try:
            proton_bin = env.get("_ESGO_PROTON_PATH")
            kill_env = env.copy()
            if target_prefix_abs:
                kill_env["WINEPREFIX"] = target_prefix_abs
            kill_cmd: List[str] = []

            if proton_bin and "proton" in proton_bin.lower():
                kill_cmd = [proton_bin, "run", "wineserver", "-k"]
            else:
                ws_path = shutil.which("wineserver")
                if not ws_path and proton_bin:
                    ws_path = str(Path(os.path.dirname(proton_bin)) / "wineserver")
                if ws_path and os.path.exists(ws_path):
                    kill_cmd = [ws_path, "-k"]

            if kill_cmd:
                try:
                    res = run_capture(kill_cmd, env=kill_env, timeout=3)
                    if res.returncode == 0:
                        if env.get("_ESGO_VERBOSE", "1") == "1":
                            print("[TEMİZLİK] wineserver -k ile başarıyla kapatıldı.")
                except subprocess.TimeoutExpired:
                    logger.debug("wineserver -k zaman asimina ugradi.")
                except Exception as ws_err:
                    logger.debug(f"wineserver -k calistirma hatasi: {ws_err}")
        except Exception as ws_clean_err:
            logger.debug(f"wineserver temizlik hatasi: {ws_clean_err}")

    except Exception as track_err:
        logger.error(f"Yetim surec temizligi sirasinda hata: {track_err}")


def _find_prefix_pids(prefix_path: str) -> Set[int]:
    """
    Belirtilen Prefix yoluyla ilişkili tüm çalışan süreçlerin PID'lerini tespit eder.

    Args:
        prefix_path (str): Wine Prefix dizin yolu.

    Returns:
        Set[int]: Bulunan süreç PID'leri kümesi.
    """
    if not prefix_path:
        return set()
    p_abs = os.path.abspath(prefix_path).lower()
    pfx_path = str(Path(p_abs) / "pfx")
    found: Set[int] = set()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if proc.status() == psutil.STATUS_ZOMBIE:
                continue
            try:
                penv = proc.environ()
                wp = penv.get("WINEPREFIX", "").lower()
                scdp = penv.get("STEAM_COMPAT_DATA_PATH", "").lower()
                if wp and (os.path.abspath(wp) == p_abs or os.path.abspath(wp) == pfx_path):
                    found.add(proc.pid)
                    continue
                if scdp and os.path.abspath(scdp) == p_abs:
                    found.add(proc.pid)
                    continue
            except Exception as env_err:
                logger.debug(f"find_prefix env hatasi: {env_err}")

            try:
                cmdline = " ".join(proc.cmdline() or []).lower()
                if p_abs in cmdline or pfx_path in cmdline:
                    found.add(proc.pid)
            except Exception as cmd_err:
                logger.debug(f"find_prefix cmdline hatasi: {cmd_err}")
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess) as exc:
            # Süreç tarama sırasında ölmüş/erişilemez olmuş olabilir; beklenen yarış.
            logger.debug(f"find_prefix surec hatasi: {exc}")
    return found


def _kill_pids(pids: Set[int]) -> None:
    """
    Belirtilen PID'leri SIGTERM ve ardından SIGKILL ile zorla sonlandırır.

    Args:
        pids (Set[int]): Sonlandırılacak PID kümesi.
    """
    if not pids:
        return
    for pid in pids:
        try:
            psutil.Process(pid).terminate()
        except Exception as e:
            logger.debug(f"PID {pid} terminate hatasi: {e}")
    # Wine/DXVK'nın ayar ve shader önbelleğini diske yazabilmesi için kısa
    # ama yeterli bir bekleme; hepsi kapanırsa erken çık.
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if not any(psutil.pid_exists(pid) for pid in pids):
            return
        time.sleep(0.2)
    for pid in pids:
        try:
            if psutil.pid_exists(pid):
                psutil.Process(pid).kill()
        except Exception as e:
            logger.debug(f"PID {pid} kill hatasi: {e}")


def _kill_prefix_processes(prefix_path: str, tracked_pids: Optional[Set[int]] = None) -> None:
    """
    Wine Prefix ile ilişkili tüm süreçleri ve wineserver'ı sonlandırır.

    Args:
        prefix_path (str): Wine Prefix dizini.
        tracked_pids (Optional[Set[int]], optional): Takip edilen PID kümesi.
    """
    kill_set = set(tracked_pids or set())
    fresh = _find_prefix_pids(prefix_path)
    kill_set |= fresh
    if not kill_set:
        return
    _kill_pids(kill_set)
    for wp_candidate in (os.path.abspath(prefix_path), str(Path(os.path.abspath(prefix_path)) / "pfx")):
        try:
            run_capture(
                ["wineserver", "-k"],
                env={**os.environ, "WINEPREFIX": wp_candidate},
                timeout=3,
            )
        except Exception as e:
            logger.debug(f"kill_prefix wineserver hatasi: {e}")


def _fallback_track(prefix_path: str, verbose: bool = True) -> bool:
    """
    Ana süreç PID'si kapandığında, Prefix içinde çalışan alt süreçleri takip eder.

    Args:
        prefix_path (str): Takip edilecek Wine Prefix yolu.
        verbose (bool, optional): Bilgilendirme çıktısı verilip verilmeyeceği.

    Returns:
        bool: Süreç kullanıcı tarafından kesildiyse True, normal bittiyse False.
    """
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


def _kill_process_group(process: Optional[subprocess.Popen[bytes]]) -> None:
    """
    Çalışan alt sürecin işlem grubunu (Process Group) SIGTERM / SIGKILL ile sonlandırır.

    Args:
        process (Optional[subprocess.Popen]): Sonlandırılacak süreç nesnesi.
    """
    if process is None or process.poll() is not None:
        return
    try:
        pgid = os.getpgid(process.pid)
        os.killpg(pgid, signal.SIGTERM)
        try:
            process.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            os.killpg(pgid, signal.SIGKILL)
    except Exception as e:
        logger.debug(f"kill_process_group hatasi: {e}")


def _drain_crash_output(proc: subprocess.Popen[bytes], buf: List[str]) -> None:
    """
    Süreç çıktısını crash arabelleğine (son 200 satır) aktarır.

    Args:
        proc: Çıktısı okunacak süreç.
        buf: Satırların biriktirileceği arabellek (yerinde değiştirilir).
    """
    try:
        if proc.stdout:
            for line in proc.stdout:
                buf.append(line.decode("utf-8", errors="replace"))
                if len(buf) > 200:
                    buf.pop(0)
    except (ValueError, IOError) as drain_err:
        logger.debug(f"Output drain hatasi: {drain_err}")


def _spawn_game_process(
    cmd: List[str], env: dict[str, str], cwd: str, log_file: Optional[str]
) -> Tuple[subprocess.Popen[bytes], Optional[IO[str]], List[str]]:
    """
    Oyun sürecini başlatır; log açıksa çıktıyı dosyaya, değilse arabelleğe bağlar.

    Args:
        cmd: Çalıştırılacak komut listesi.
        env: Ortam değişkenleri.
        cwd: Çalışma dizini.
        log_file: Log dosyası yolu; verilirse süreç çıktısı oraya yazılır.

    Returns:
        (Süreç tutamacı, açık log tutamacı veya None, crash arabelleği) üçlüsü.

    Raises:
        OSError: Süreç başlatılamazsa (log tutamacı kapatılarak yayılır).
    """
    crash_buffer: List[str] = []
    if log_file:
        logger.info(f"Islem subprocess ile baslatiliyor. Hedef log dosyasi: {log_file}")
        log_handle = open(log_file, "a", encoding="utf-8")
        try:
            process = spawn_bytes(cmd, env=env, cwd=cwd, stdout=log_handle)
        except BaseException:
            log_handle.close()
            raise
        return process, log_handle, crash_buffer
    process = spawn_bytes(cmd, env=env, cwd=cwd)
    threading.Thread(target=_drain_crash_output, args=(process, crash_buffer), daemon=True).start()
    return process, None, crash_buffer


def _wait_for_game_exit(process: subprocess.Popen[bytes], session_id: int) -> bool:
    """
    Oyun süreci bitene veya SIGTERM işareti gelene kadar oturumu izler.

    Args:
        process: İzlenen oyun süreci.
        session_id: Sürecin oturum kimliği (tarama eşleşmesi için).

    Returns:
        SIGTERM işaretiyle çıkış olduysa True; süreç kendiliğinden bittiyse False.
    """
    while True:
        if _SIGTERM_RECEIVED:
            return True

        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            # Süre dolması normaldir: süreç hâlâ çalışıyor, döngü PID taramasıyla sürer.
            pass

        pids_in_session: Set[int] = set()
        try:
            for p in psutil.process_iter(["pid", "status"]):
                try:
                    if p.status() == psutil.STATUS_ZOMBIE:
                        continue
                    if os.getsid(p.pid) == session_id:
                        pids_in_session.add(p.pid)
                except (
                    psutil.NoSuchProcess,
                    ProcessLookupError,
                    PermissionError,
                    OSError,
                    AttributeError,
                ):
                    # Süreç tarama sırasında ölmüş olabilir; KeyboardInterrupt
                    # bilinçli olarak dıştaki temizlik handler'ına bırakılır.
                    pass
        except Exception as iter_err:
            logger.debug(f"psutil iter hatasi: {iter_err}")

        if not pids_in_session:
            return False


def _cleanup_sigterm_exit(process: Optional[subprocess.Popen[bytes]], env: dict[str, str]) -> None:
    """
    SIGTERM ile kapanışta süreç grubunu ve kalan wine süreçlerini temizler.

    Args:
        process: Sonlandırılacak oyun süreci (yoksa yalnızca toplu temizlik).
        env: Ortam değişkenleri (verbose bayrağı için okunur).
    """
    from esgo.core.process_tracker import kill_all_wine_processes

    try:
        if env.get("_ESGO_VERBOSE", "1") == "1":
            print(f"\n\n[BİLGİ] {_STOP_SIGNAL_NAME or 'SIGTERM'} alındı! Oyun sonlandırılıyor...")
    except Exception:
        # stdout kapanmış olabilir (örn. pipe kapandı); kapanış akışı
        # bu çıktıdan bağımsız sürmelidir. Ctrl+C yayılır, finally temizler.
        pass
    logger.warning(f"{_STOP_SIGNAL_NAME or 'SIGTERM'} sinyali alindi. Tum surec grubu sonlandiriliyor.")
    _kill_process_group(process)
    cleaned = kill_all_wine_processes()
    logger.warning(f"Cikis sonrasi toplu wine temizligi: {cleaned} surec.")
    try:
        if env.get("_ESGO_VERBOSE", "1") == "1":
            print(f"[KAPATILDI] {_STOP_SIGNAL_NAME or 'SIGTERM'} ile oyun sonlandırıldı.")
    except Exception:
        # stdout kapanmış olabilir; kapanış akışı bu çıktıdan bağımsız sürmelidir.
        pass


def _exit2_guidance(crash_buffer: List[str]) -> Optional[str]:
    """
    vapor çıkış kodu 2'nin bilinen karar durumları için çözüm önerisi üretir.

    Args:
        crash_buffer: Süreç çıktısının son satırları.

    Returns:
        Kullanıcıya gösterilecek yönlendirme metni; tanınmayan durumda None.
    """
    text = "\n".join(crash_buffer)
    if "cloud save conflicts held the launch" in text:
        return (
            "[UYARI] Steam Cloud çakışması başlatmayı durdurdu (kod: 2). "
            "Oyunun ayarından politika seçin: esgo setting <oyun> --steam-cloud keep-local|keep-cloud|no-cloud"
        )
    if "anti-cheat" in text.lower():
        return (
            "[UYARI] Anti-cheat onayı gerekli (kod: 2). "
            "Oyunun ayarından kabul edin: esgo setting <oyun> --steam-accept-anti-cheat"
        )
    if "unknown Proton build" in text:
        return (
            "[UYARI] Bilinmeyen Proton build'i (kod: 2). "
            "Kullanılabilir build'ler vapor hata mesajında listelenir; oyun ayarında düzeltin: "
            "esgo setting <oyun> --steam-proton <build>"
        )
    return None


def _finalize_normal_exit(
    process: Optional[subprocess.Popen[bytes]],
    log_file: Optional[str],
    crash_buffer: List[str],
    config: Optional[EsgoConfig],
    game_name: str,
    safe_name: str,
    cmd: List[str],
) -> None:
    """
    Normal kapanışta sonuç bildirir; hata çıkışında crash logu yazar.

    Args:
        process: Sonlanan oyun süreci (çıkış kodu buradan okunur).
        log_file: Çıktı log dosyası yolu; varsa kapanış mesajına eklenir.
        crash_buffer: Toplanan son süreç çıktıları (crash logu için).
        config: Crash log dizini için yapılandırma (yoksa log yazılmaz).
        game_name: Oyun adı (crash logu başlığı için).
        safe_name: Crash log dosya adı öneki için güvenli oyun adı.
        cmd: Çalıştırılan komut (crash logu kaydı için).
    """
    from esgo.core.process_tracker import kill_all_wine_processes

    exit_info = f"CikisKodu: {process.returncode if process else '?'}"
    if log_file:
        logger.info(f"Oyun ve tum bagli surecler kapandi ({exit_info})")
        print(f"[KAPANDI] Oyun başarıyla kapandı. İstatistikler kaydedildi. (Log: {log_file})")
    else:
        logger.info(f"Oyun ve tum bagli surecler kapandi ({exit_info})")
        if process and process.returncode != 0 and crash_buffer:
            crash_log = config.get_log_dir() if config else None
            if crash_log:
                os.makedirs(crash_log, exist_ok=True)
                ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                crash_file = str(Path(crash_log) / f"crash_{safe_name}_{ts}.log")
                try:
                    with open(crash_file, "w", encoding="utf-8") as cf:
                        cf.write(f"Oyun: {game_name}\n")
                        cf.write(f"Exit: {process.returncode}\n")
                        cf.write(f"Komut: {shlex.join(cmd)}\n\n")
                        cf.writelines(crash_buffer)
                    logger.warning(f"Crash log kaydedildi: {crash_file} [{process.returncode}]")
                    guidance = _exit2_guidance(crash_buffer) if process.returncode == 2 else None
                    if guidance:
                        print(guidance)
                    else:
                        print(f"[UYARI] Oyun beklenmedik sekilde kapandi (kod: {process.returncode}).")
                    print(f"       Crash log: {crash_file}")
                except OSError as e:
                    logger.error(f"Crash log yazilamadi: {e}")
        else:
            print("[KAPANDI] Oyun başarıyla kapandı. İstatistikler kaydedildi.")
    cleaned = kill_all_wine_processes()
    if cleaned:
        logger.info(f"Cikis sonrasi toplu wine temizligi: {cleaned} surec.")
        print(f"[TEMİZLİK] {cleaned} wine/proton süreci sonlandırıldı.")


def _run_process(
    cmd: List[str],
    env: dict[str, str],
    cwd: str,
    log_file: Optional[str],
    game_name: str,
    game_exe: str,
    safe_name: str = "",
    config: Optional[EsgoConfig] = None,
) -> None:
    """
    Oyun komutunu yeni bir oturumda çalıştırır, loglama ve süreç izleme döngüsünü yürütür.

    Args:
        cmd (List[str]): Çalıştırılacak komut argümanları.
        env (dict[str, str]): Ortam değişkenleri.
        cwd (str): Çalışma dizini.
        log_file (Optional[str]): Log dosyası yolu (varsa).
        game_name (str): Oyunun tam adı.
        game_exe (str): Oyun çalıştırılabilir dosyası.
        safe_name (str, optional): Dosya adı için güvenli oyun adı.
        config (Optional[EsgoConfig], optional): ESGO yapılandırması.
    """
    if not safe_name:
        safe_name = game_name.replace(" ", "_").replace("/", "_")

    if config:
        env["_ESGO_VERBOSE"] = "1" if config.verbose_output else "0"
    else:
        env["_ESGO_VERBOSE"] = "1"

    log_handle = None
    process: Optional[subprocess.Popen[bytes]] = None
    force_cleanup = False
    sigterm_self = False
    try:
        from esgo.core.game_tracker import write_pid_file
        from esgo.core.process_tracker import kill_all_wine_processes, track_process
        from esgo.core.stats import StatsTracker

        process, log_handle, crash_buffer = _spawn_game_process(cmd, env, cwd, log_file)

        session_id = process.pid

        write_pid_file(
            game_name,
            safe_name,
            game_exe,
            env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", ""),
            session_id,
        )

        class TrackerThread(threading.Thread):
            def run(self) -> None:
                prefix_path = (
                    env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", "")
                )
                start, end = track_process(game_exe, session_id=session_id, cwd=cwd, prefix_path=prefix_path)
                if start and end:
                    StatsTracker().record_session(game_name, start, end)

        tracker_th = TrackerThread()
        tracker_th.daemon = True
        tracker_th.start()

        sigterm_self = _wait_for_game_exit(process, session_id)
        if sigterm_self:
            force_cleanup = True

        if not sigterm_self and not force_cleanup:
            if _fallback_track(
                env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", ""),
                verbose=config.verbose_output if config else True,
            ):
                sigterm_self = True
                force_cleanup = True

        if not sigterm_self and not force_cleanup:
            # İstatistik thread'i kaydı tamamlamadan launcher kapanmasın; aksi
            # halde kısa oturumlar "kaydedildi" mesajına rağmen kaybolabiliyordu.
            tracker_th.join(timeout=6.0)
            if tracker_th.is_alive():
                logger.warning("Istatistik izleyicisi zamaninda kapanmadi; kayit eksik olabilir.")

        if sigterm_self:
            _cleanup_sigterm_exit(process, env)
        elif not force_cleanup:
            _finalize_normal_exit(process, log_file, crash_buffer, config, game_name, safe_name, cmd)

    except KeyboardInterrupt:
        force_cleanup = True
        try:
            print("\n\n[BİLGİ] Zorla kapatma sinyali (Ctrl+C) alındı! Oyun kapatılıyor...")
        except Exception:
            # stdout kapanmış olabilir; ikinci Ctrl+C yayılır ve finally temizliği çalışır.
            pass
        logger.warning("Zorla kapatma (Ctrl+C) sinyali alindi. Tum surec grubu sonlandiriliyor.")
        _kill_process_group(process)
        prefix_to_kill = (
            env.get("WINEPREFIX") or env.get("STEAM_COMPAT_DATA_PATH") or env.get("_ESGO_PREFIX_PATH", "")
        )
        _kill_prefix_processes(prefix_to_kill)
        cleaned = kill_all_wine_processes()
        logger.warning(f"Zorla kapatma sonrasi toplu wine temizligi: {cleaned} surec.")
        try:
            print("[KAPATILDI] Zorla kapatma işlemi tamamlandı.")
        except Exception:
            # stdout kapanmış olabilir; zorla kapanış akışı bu çıktıdan bağımsız sürmelidir.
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
            except Exception as close_err:
                logger.debug(f"Log handle kapatma hatasi: {close_err}")


def _run_and_log_prefix_process(
    cmd: List[str],
    env: dict[str, str],
    config: EsgoConfig,
    *,
    log_stem: str,
    exe_label: str,
    prefix_label: str,
    wine_label: str,
    error_context: str,
    kill_context: str,
) -> None:
    """
    Prefix sürecini başlatır, çıktısını log dosyasına aktarır ve bekler.

    `run_in_installation_prefix` ve `run_in_game_prefix` ortak kuyruğudur:
    log başlığı yazılır, süreç yeni oturumda başlatılır, satırlar loga
    aktarılır; Ctrl+C'de süreç grubu SIGTERM ile sonlandırılır.

    Args:
        cmd: Çalıştırılacak komut listesi.
        env: Alt süreç ortam değişkenleri.
        config: Log dizini çözümü için ESGO yapılandırması.
        log_stem: Log dosya adı öneki (`<stem>_<zaman>.log`).
        exe_label: Log başlığına yazılacak EXE yolu.
        prefix_label: Log başlığına yazılacak prefix yolu.
        wine_label: Log başlığına yazılacak Wine/Proton yolu.
        error_context: Genel hata loglarında kullanılacak bağlam adı.
        kill_context: Ctrl+C sonlandırma loglarında kullanılacak bağlam adı.
    """
    process: Optional[subprocess.Popen[bytes]] = None
    try:
        log_dir = config.get_log_dir()
        os.makedirs(log_dir, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = str(Path(log_dir) / f"{log_stem}_{ts}.log")
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"EXE: {exe_label}\n")
            f.write(f"Prefix: {prefix_label}\n")
            f.write(f"Wine: {wine_label}\n\n")

        process = spawn_bytes(cmd, env=env)
        with open(log_file, "a", encoding="utf-8") as f:
            if process.stdout:
                for line in process.stdout:
                    f.write(line.decode("utf-8", errors="replace"))

        process.wait()
        print(f"[KAPANDI] İşlem tamamlandı. (Log: {log_file})")
    except KeyboardInterrupt:
        print("\n[İPTAL] Kullanıcı tarafından durduruldu.")
        if process:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
            except Exception as kill_err:
                logger.debug(f"{kill_context} kill hatasi: {kill_err}")
    except Exception as e:
        print(f"[HATA] Çalıştırılırken sorun oluştu: {e}")
        logger.error(f"{error_context} hatasi: {e}")


def run_in_installation_prefix(executable_path: str, config: EsgoConfig, dry_run: bool = False) -> None:
    """
    Bir harici EXE dosyasını 'installation' prefix'inde Soda/Wine ile çalıştırır.

    Args:
        executable_path (str): Çalıştırılacak Windows ikili dosyası.
        config (EsgoConfig): ESGO yapılandırması.
        dry_run (bool, optional): Önizleme bayrağı. Defaults to False.
    """
    from esgo.core.tool_manager import find_any_wine_in_esgo_bin, get_tool_path

    soda_wine = get_tool_path("soda") or get_tool_path("proton") or find_any_wine_in_esgo_bin()
    if not soda_wine or not os.path.isfile(soda_wine):
        print("[HATA] Soda wine bulunamadı. 'esgo update-tools soda' komutunu çalıştırın.")
        return

    prefix_path = ""
    if config.prefix_path:
        prefix_path = str(Path(config.prefix_path) / "installation")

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

    if prefix_newly_created and not dry_run:
        wineboot_path = str(Path(os.path.dirname(soda_wine)) / "wineboot")
        if not os.path.exists(wineboot_path):
            wineboot_path = "wineboot"
        print("[BİLGİ] Yeni prefix başlatılıyor (wineboot)...")
        try:
            run_capture([wineboot_path, "-u"], env=env, timeout=120)
            print("[BİLGİ] Prefix hazır.")
        except Exception as wb_err:
            logger.debug(f"wineboot calistirma hatasi: {wb_err}")

    cmd = [soda_wine, executable_path]

    if dry_run:
        print("\n[Önizleme] Installation prefix'inde çalıştır:")
        print(f"  Prefix: {prefix_path}")
        print(f"  Wine  : {soda_wine}")
        print(f"  EXE   : {executable_path}")
        print(f"  Komut : {shlex.join(cmd)}")
        return

    print(f"\n[SİSTEM] '{os.path.basename(executable_path)}' installation prefix'inde başlatılıyor...")
    _run_and_log_prefix_process(
        cmd,
        env,
        config,
        log_stem="installation",
        exe_label=executable_path,
        prefix_label=prefix_path,
        wine_label=soda_wine,
        error_context="run_in_installation_prefix",
        kill_context="Installation process",
    )


def run_in_game_prefix(game: GameEntry, executable_path: str, config: EsgoConfig, dry_run: bool = False) -> None:
    """
    Bir harici EXE dosyasını oyunun kendi yapılandırılmış Wine/Proton Prefix'inde çalıştırır.

    Args:
        game (GameEntry): Hedef oyun modeli.
        executable_path (str): Çalıştırılacak EXE yolu.
        config (EsgoConfig): ESGO yapılandırması.
        dry_run (bool, optional): Önizleme bayrağı. Defaults to False.
    """
    wine_path = clean_path(game.custom_wine or config.proton_path)
    if not wine_path:
        print("[HATA] Oyun için herhangi bir Proton/Wine tanımlı değil.")
        return

    prefix_path = clean_path(game.custom_prefix)
    if not prefix_path and config.prefix_path:
        prefix_path = str(Path(config.prefix_path) / game.safe_name())

    if not prefix_path:
        print("[HATA] Oyunun prefix yolu belirlenemedi.")
        return

    is_proton = False
    act_wine = wine_path
    if os.path.isdir(wine_path):
        if os.path.exists(str(Path(wine_path) / "proton")):
            act_wine = str(Path(wine_path) / "proton")
            is_proton = True
        elif os.path.exists(str(Path(wine_path) / "bin" / "wine")):
            act_wine = str(Path(wine_path) / "bin" / "wine")
        elif os.path.exists(str(Path(wine_path) / "wine")):
            act_wine = str(Path(wine_path) / "wine")
    elif os.path.isfile(wine_path):
        is_proton = "proton" in os.path.basename(wine_path).lower()

    if not os.path.isfile(act_wine) or not os.access(act_wine, os.X_OK):
        print(f"[HATA] Wine/Proton çalıştırılabilir değil: {act_wine}")
        return

    env = os.environ.copy()
    env["WINEDEBUG"] = "-all"

    if is_proton:
        if not dry_run:
            os.makedirs(prefix_path, exist_ok=True)
        env["STEAM_COMPAT_DATA_PATH"] = prefix_path
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = os.path.expanduser("~/.local/share/Steam")
        env["STEAM_COMPAT_APP_ID"] = game.umu_id or "0"
        cmd = [act_wine, "run", executable_path]
        display_path = prefix_path
    else:
        if not dry_run:
            os.makedirs(prefix_path, exist_ok=True)
        env["WINEPREFIX"] = prefix_path
        env["WINEESYNC"] = "1"
        env["WINEFSYNC"] = "1"
        cmd = [act_wine, executable_path]
        display_path = prefix_path

    if dry_run:
        print("\n[Önizleme] Oyun prefix'inde çalıştır:")
        print(f"  Oyun  : {game.name}")
        print(f"  Prefix: {display_path}")
        print(f"  Wine  : {act_wine}")
        print(f"  EXE   : {executable_path}")
        print(f"  Komut : {shlex.join(cmd)}")
        return

    print(f"\n[SİSTEM] '{os.path.basename(executable_path)}' {game.name} prefix'inde başlatılıyor...")
    _run_and_log_prefix_process(
        cmd,
        env,
        config,
        log_stem=f"{game.safe_name()}_prefix",
        exe_label=executable_path,
        prefix_label=display_path,
        wine_label=act_wine,
        error_context="run_in_game_prefix",
        kill_context="Game prefix process",
    )


class GameExecutor:
    """
    Oyun çalıştırma ve prefix yönetim işlevlerini sarmalayan sınıf.
    """

    @staticmethod
    def launch(
        game: GameEntry,
        config: EsgoConfig,
        use_logging: bool = False,
        clear_prefix: bool = False,
        dry_run: bool = False,
        is_patch: bool = False,
    ) -> None:
        """
        Oyunu başlatır.
        """
        launch_game(
            game,
            config,
            use_logging=use_logging,
            clear_prefix=clear_prefix,
            dry_run=dry_run,
            is_patch=is_patch,
        )

    @staticmethod
    def run_in_installation(executable_path: str, config: EsgoConfig, dry_run: bool = False) -> None:
        """
        Harici EXE'yi genel kurulum prefix'inde çalıştırır.
        """
        run_in_installation_prefix(executable_path, config, dry_run=dry_run)

    @staticmethod
    def run_in_game(game: GameEntry, executable_path: str, config: EsgoConfig, dry_run: bool = False) -> None:
        """
        Harici EXE'yi oyunun kendi prefix'inde çalıştırır.
        """
        run_in_game_prefix(game, executable_path, config, dry_run=dry_run)

