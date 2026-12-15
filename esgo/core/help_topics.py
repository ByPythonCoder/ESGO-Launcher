# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Seçenek Yardım Konuları Modülü.

ProtonDB ve topluluk reçetelerindeki bayrakların ESGO karşılığını, ne zaman
açılıp ne zaman kapatılacağını Türkçe/İngilizce açıklar. `esgo help <konu>`
komutu ve ayar menülerindeki ipucu satırları bu tabloyu kullanır.
"""

from typing import Dict, List, Optional

TOPICS: Dict[str, Dict[str, str]] = {
    "sanal-masaustu": {
        "tr": (
            "Sanal Masaüstü: oyunu Wine'ın sanal masaüstünde pencereli çalıştırır.\n"
            "NE ZAMAN: eski oyunda siyah ekran / pencere yoksa ilk denenecek (Painkiller vakası).\n"
            "DİKKAT: Epic oyunlarında da wrapper içinden uygulanır. Modern oyunlarda kapalı tutun.\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > Sanal Masaüstü."
        ),
        "en": (
            "Virtual Desktop: runs the game windowed inside Wine's virtual desktop.\n"
            "WHEN: first try for old games with black screen / no window.\n"
            "NOTE: also applied through the wrapper for Epic games. Keep off for modern games.\n"
            "ESGO: game settings > Compatibility > Display > Virtual Desktop."
        ),
    },
    "gamescope": {
        "tr": (
            "Gamescope: oyunu izole tam ekranda çalıştırır, çözünürlük/FSR uygular.\n"
            "NE ZAMAN: ölçekleme veya Wayland tam ekran sorunu varsa; sistemde gamescope kurulu olmalı.\n"
            "DİKKAT: eksikse sessizce atlanır (logda uyarı verir).\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > Gamescope."
        ),
        "en": (
            "Gamescope: runs the game in isolated fullscreen with scaling/FSR.\n"
            "WHEN: scaling or Wayland fullscreen issues; requires gamescope installed.\n"
            "NOTE: silently skipped if missing (warning in log).\n"
            "ESGO: game settings > Compatibility > Display > Gamescope."
        ),
    },
    "gamemode": {
        "tr": (
            "GameMode: CPU yöneticisini performans kipine alır (Feral gamemoderun).\n"
            "NE ZAMAN: neredeyse her oyunda güvenle açık bırakılır; takılma hissedilirse dene.\n"
            "DİKKAT: sistemde gamemoderun kurulu olmalı, yoksa atlanır.\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > Gamemode."
        ),
        "en": (
            "GameMode: sets the CPU governor to performance (Feral gamemoderun).\n"
            "WHEN: safe to leave on for almost every game; try if stuttering.\n"
            "NOTE: requires gamemoderun installed, skipped otherwise.\n"
            "ESGO: game settings > Compatibility > Performance > Gamemode."
        ),
    },
    "mangohud": {
        "tr": (
            "MangoHud: FPS/süre ekran göstergesi; oyunu değiştirmez, sadece izler.\n"
            "NE ZAMAN: performans ölçerken aç, normal oyunda kapat.\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > Mangohud."
        ),
        "en": (
            "MangoHud: FPS/frametime overlay; only monitors, never changes the game.\n"
            "WHEN: on while measuring performance, off for normal play.\n"
            "ESGO: game settings > Compatibility > Performance > Mangohud."
        ),
    },
    "dxvk-hud": {
        "tr": (
            "DXVK HUD: DXVK'nın tam teşhis göstergesi (API, draw call, bellek).\n"
            "NE ZAMAN: sadece render sorunu ayıklarken; oyunu yavaşlatabilir.\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > DXVK Ekran Göstergesi."
        ),
        "en": (
            "DXVK HUD: full DXVK diagnostics overlay (API, draw calls, memory).\n"
            "WHEN: only while debugging render issues; may slow the game.\n"
            "ESGO: game settings > Compatibility > Display > DXVK HUD."
        ),
    },
    "wined3d": {
        "tr": (
            "Wined3D: DXVK'yı kapatıp OpenGL çevirisini kullanır (d3d9/10/11 builtin).\n"
            "NE ZAMAN: DXVK ile açılmayan çok eski oyunlarda son çare; performans düşer.\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > DXVK Kapat (Wined3D)."
        ),
        "en": (
            "Wined3D: disables DXVK, uses OpenGL translation (d3d9/10/11 builtin).\n"
            "WHEN: last resort for very old games that refuse DXVK; slower.\n"
            "ESGO: game settings > Compatibility > Display > Disable DXVK (Wined3D)."
        ),
    },
    "esync": {
        "tr": (
            "Esync/Fsync kapatma: senkronizasyon primitiflerini eski yola döndürür.\n"
            "NE ZAMAN: sadece uyumsuzluk çökmesi varsa; kapatmak performansı düşürür.\n"
            "ESGO: oyun ayarları > Uyumluluk > Wine > Esync/Fsync Kapat."
        ),
        "en": (
            "Esync/Fsync off: falls back to legacy sync primitives.\n"
            "WHEN: only for compatibility crashes; lowers performance.\n"
            "ESGO: game settings > Compatibility > Wine > Disable Esync/Fsync."
        ),
    },
    "fps-limit": {
        "tr": (
            "FPS sınırı: DXVK_FRAME_RATE ile kare hızını sabitler (yırtılma/ısınma için).\n"
            "NE ZAMAN: ekranda yırtılma veya gereksiz GPU yükü varsa (örn. 60).\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > FPS Sınırlandırıcı."
        ),
        "en": (
            "FPS limit: caps framerate via DXVK_FRAME_RATE (tearing/heat).\n"
            "WHEN: screen tearing or needless GPU load (e.g. 60).\n"
            "ESGO: game settings > Compatibility > Performance > FPS Limiter."
        ),
    },
    "dll": {
        "tr": (
            "DLL Overrides: hangi DLL'in native/builtin çalışacağını seçer (WINEDLLOVERRIDES).\n"
            "NE ZAMAN: ses (dsound/xaudio), giriş (dinput8) veya mod sorunlarında; rehberli liste kullanılır.\n"
            "DİKKAT: Çevre Değişkenleri'ne WINEDLLOVERRIDES yazmak bu alanı ezer (kaçış kapağı).\n"
            "ESGO: oyun ayarları > Uyumluluk > Wine > DLL Overrides."
        ),
        "en": (
            "DLL Overrides: picks native/builtin per DLL (WINEDLLOVERRIDES).\n"
            "WHEN: audio (dsound/xaudio), input (dinput8) or mod issues; use the guided list.\n"
            "NOTE: setting WINEDLLOVERRIDES in Environment overrides this field (escape hatch).\n"
            "ESGO: game settings > Compatibility > Wine > DLL Overrides."
        ),
    },
    "winetricks": {
        "tr": (
            "Winetricks: eksik Windows bileşenlerini prefix'e kurar (d3dx9, vcrun...).\n"
            "NE ZAMAN: oyun açılmıyor/çöküyorsa ilk bakılacak yer; her başlatmada uygulanır.\n"
            "ESGO: oyun ayarları > Uyumluluk > Wine > Winetricks; toplu yönetim Winetricks menüsünde."
        ),
        "en": (
            "Winetricks: installs missing Windows components into the prefix (d3dx9, vcrun...).\n"
            "WHEN: first place to look when a game won't start/crashes; applied every launch.\n"
            "ESGO: game settings > Compatibility > Wine > Winetricks; bulk management in Winetricks menu."
        ),
    },
    "winecfg": {
        "tr": (
            "Winecfg: prefix'in Wine yapılandırma panelini açar (sürümler, kütüphaneler, grafik).\n"
            "NE ZAMAN: ince ayar gerektiğinde; değişiklikler prefix'e yazılır.\n"
            "ESGO: oyun ayarları > Uyumluluk > Wine > Winecfg Aç."
        ),
        "en": (
            "Winecfg: opens the prefix's Wine control panel (versions, libraries, graphics).\n"
            "WHEN: fine tuning needed; changes persist in the prefix.\n"
            "ESGO: game settings > Compatibility > Wine > Open Winecfg."
        ),
    },
    "prefix": {
        "tr": (
            "Prefix: oyunun Wine ortam klasörü. Boşsa global + oyun adı kullanılır.\n"
            "NE ZAMAN: deneysel oyunları izole etmek için özel yol; farklı Proton derlemeleri aynı prefix'i paylaşmamalı (sürüm uyuşmazlığı yapar).\n"
            "ESGO: oyun ayarları > Prefix Yolu (4)."
        ),
        "en": (
            "Prefix: the game's Wine environment folder. Empty means global + game name.\n"
            "WHEN: custom path isolates experimental games; different Proton builds must not share a prefix (version mismatch).\n"
            "ESGO: game settings > Prefix Path (4)."
        ),
    },
    "proton": {
        "tr": (
            "Proton seçimi: GE-Proton genel oyunlar için; dwproton imza isteyen oyunlar (HSR) için; sistem Wine en hafif yol.\n"
            "NE ZAMAN: oyun açılmıyorsa farklı derleme dene; önce proton-ge, imza hatasında dwproton.\n"
            "ESGO: oyun ayarları > Proton Sürümü (5); bulunanlar otomatik listelenir."
        ),
        "en": (
            "Proton choice: GE-Proton for general games; dwproton for signature-checking games (HSR); system Wine is lightest.\n"
            "WHEN: try another build if a game won't start; proton-ge first, dwproton on signature errors.\n"
            "ESGO: game settings > Proton Version (5); found builds are listed automatically."
        ),
    },
    "launch-method": {
        "tr": (
            "Başlatma sistemi: Native Proton şeffaftır (prefix gerçekten kullanılır, log/takip tam).\n"
            "umu-run daha izoledir ama prefix'i kendi yönetir (ESGO klasörü boş kalır).\n"
            "NE ZAMAN: sorun ayıklarken Native; normalde global ayar yeterli.\n"
            "ESGO: oyun ayarları > Başlatma Sistemi (B) veya Ayarlar > Başlatma Sistemi (8)."
        ),
        "en": (
            "Launch method: Native Proton is transparent (real prefix, full log/tracking).\n"
            "umu-run is more isolated but manages its own prefix (ESGO folder stays empty).\n"
            "WHEN: Native while debugging; global default is fine otherwise.\n"
            "ESGO: game settings > Launch System (B) or Settings > Launch System (8)."
        ),
    },
    "arguments": {
        "tr": (
            "Başlatma parametreleri: exe'den SONRA eklenir (Unity: -force-d3d11, -popupwindow; genel: -windowed).\n"
            "NE ZAMAN: ProtonDB reçetelerindeki oyun bayrakları için; sarmalayıcılar (gamemode vb.) otomatik öndedir.\n"
            "DİKKAT: komutu çalıştırmadan görmek için `esgo run \"Oyun\" --dry-run`.\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > Parametreler."
        ),
        "en": (
            "Launch arguments: appended AFTER the exe (Unity: -force-d3d11, -popupwindow; general: -windowed).\n"
            "WHEN: for per-game flags from ProtonDB recipes; wrappers (gamemode etc.) go first automatically.\n"
            "NOTE: preview the command with `esgo run \"Game\" --dry-run`.\n"
            "ESGO: game settings > Compatibility > Performance > Arguments."
        ),
    },
    "env": {
        "tr": (
            "Çevre değişkenleri: KEY=VALUE çiftleri (örn. DXVK_HUD=1 MANGOHUD=1).\n"
            "NE ZAMAN: ProtonDB'deki env reçeteleri için; burası her şeyin üstüne yazar.\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > Çevre Değişkenleri."
        ),
        "en": (
            "Environment variables: KEY=VALUE pairs (e.g. DXVK_HUD=1 MANGOHUD=1).\n"
            "WHEN: for env recipes from ProtonDB; wins over everything.\n"
            "ESGO: game settings > Compatibility > Performance > Environment."
        ),
    },
    "single-core": {
        "tr": (
            "Tek çekirdek (taskset): oyunu CPU 0'a sabitler.\n"
            "NE ZAMAN: çok eski tek-işparçacık oyunlarda takılma varsa; modern oyunlarda kapatın.\n"
            "ESGO: oyun ayarları > Uyumluluk > Performans > Tek Çekirdek Modu."
        ),
        "en": (
            "Single core (taskset): pins the game to CPU 0.\n"
            "WHEN: stutter in very old single-threaded games; off for modern ones.\n"
            "ESGO: game settings > Compatibility > Performance > Single Core."
        ),
    },
    "winxp": {
        "tr": (
            "Windows XP modu: prefix'i XP uyumluluğuna zorlar.\n"
            "NE ZAMAN: 2000'lerin başı oyunları için; sonrası `--prefixclear` ile temiz başlangıç önerilir.\n"
            "ESGO: oyun ayarları > Uyumluluk > Wine > Windows XP Modu."
        ),
        "en": (
            "Windows XP mode: forces XP compatibility in the prefix.\n"
            "WHEN: early-2000s games; clean start with `--prefixclear` recommended after.\n"
            "ESGO: game settings > Compatibility > Wine > Windows XP Mode."
        ),
    },
    "x11": {
        "tr": (
            "X11 zorla: Wayland'i kapatıp X11'e düşürür.\n"
            "NE ZAMAN: Wayland'da pencere/girdi sorunu olan eski oyunlarda.\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > X11 Zorla."
        ),
        "en": (
            "Force X11: disables Wayland, falls back to X11.\n"
            "WHEN: old games with window/input issues on Wayland.\n"
            "ESGO: game settings > Compatibility > Display > Force X11."
        ),
    },
    "upscaling": {
        "tr": (
            "DLSS/FSR/NVAPI: yükseltme ve ışın izleme bayraklarını açar (PROTON_ENABLE_NVAPI, DXVK_ENABLE_NVAPI, VKD3D_CONFIG=dxr).\n"
            "NE ZAMAN: destekleyen yeni oyunlarda; desteklemeyende etkisiz.\n"
            "ESGO: oyun ayarları > Uyumluluk > Görüntü > DLSS / FSR / NVAPI."
        ),
        "en": (
            "DLSS/FSR/NVAPI: enables upscaling and RT flags (PROTON_ENABLE_NVAPI, DXVK_ENABLE_NVAPI, VKD3D_CONFIG=dxr).\n"
            "WHEN: new games with support; no effect otherwise.\n"
            "ESGO: game settings > Compatibility > Display > DLSS / FSR / NVAPI."
        ),
    },
}

ALIASES: Dict[str, str] = {
    "vd": "sanal-masaustu",
    "virtual-desktop": "sanal-masaustu",
    "dxvk": "dxvk-hud",
    "hud": "dxvk-hud",
    "fps": "fps-limit",
    "framerate": "fps-limit",
    "taskset": "single-core",
    "cpu": "single-core",
    "xp": "winxp",
    "wayland": "x11",
    "fsr": "upscaling",
    "dlss": "upscaling",
    "nvapi": "upscaling",
    "wine": "winecfg",
    "proton-secimi": "proton",
    "umu": "launch-method",
    "native": "launch-method",
    "args": "arguments",
    "parametre": "arguments",
    "arguman": "arguments",
    "environment": "env",
    "ortam": "env",
    "winetricks-paket": "winetricks",
}


def _normalize_key(raw: str) -> str:
    """
    Konu anahtarını küçük harf ve tire birliğine indirger.

    Args:
        raw (str): Kullanıcı girdisi.

    Returns:
        str: Normalize anahtar.
    """
    return raw.strip().lower().replace("_", "-").replace(" ", "-")


def get_topic(key: str, lang: str = "tr") -> str:
    """
    Yardım metnini döndürür; bilinmeyende boş string verir.

    Args:
        key (str): Konu anahtarı veya takma adı.
        lang (str, optional): Dil kodu ('tr'/'en'). Varsayılan: 'tr'.

    Returns:
        str: Yardım metni veya boş string.
    """
    norm: str = ALIASES.get(_normalize_key(key), _normalize_key(key))
    entry = TOPICS.get(norm)
    if not entry:
        return ""
    return entry.get(lang) or entry.get("tr") or ""


def list_topics() -> List[str]:
    """
    Konu anahtarlarını alfabetik döndürür.

    Returns:
        List[str]: Konu listesi.
    """
    return sorted(TOPICS.keys())


def print_help(topic: Optional[str] = None) -> None:
    """
    Yardım metnini veya konu listesini ekrana basar.

    Args:
        topic (Optional[str], optional): Konu adı; boşsa liste basılır.

    Returns:
        None
    """
    from esgo.core.i18n import get_language

    lang: str = get_language()
    if not topic:
        print("esgo help <konu>  |  esgo help <topic>")
        for key in list_topics():
            print(f"  {key}")
        return
    text: str = get_topic(topic, lang)
    if not text:
        print(f"Bilinmeyen konu: {topic}")
        print_help(None)
        return
    print(text)
