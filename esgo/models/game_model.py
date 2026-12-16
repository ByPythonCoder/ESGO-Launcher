# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun Veri Modeli Modülü.

ESGO Launcher kütüphanesinde yer alan oyunların meta verilerini, yürütme yollarını,
uyumluluk bayraklarını ve ortam değişkenlerini temsil eden GameEntry sınıfını içerir.
"""

import re
from dataclasses import dataclass


@dataclass
class GameEntry:
    """
    Tek bir oyunun tüm yapılandırma, ortam ve yürütme durum bilgilerini tutan veri sınıfı.

    Bu sınıf, kütüphanedeki oyunların diskteki konumu, Wine/Proton/umu-run ayarları,
    performans katmanları (MangoHud, GameMode, Gamescope), DLL geçersiz kılmaları ve
    güvenlik izolasyon parametrelerini kapsar. Veriler `~/.config/esgo/installed_games.json`
    dosyasında JSON olarak serileştirilir.

    Attributes:
        name (str): Oyunun kullanıcıya gösterilen adı.
        exe_path (str): Çalıştırılabilir dosyanın tam dosya yolu (veya platform yürütücüsü).
        custom_wine (str): Özel Proton/Wine ikili dosya yolu (boşsa global ayar kullanılır).
        custom_prefix (str): Özel Wineprefix dizin yolu (boşsa global kütüphane prefix'i kullanılır).
        arguments (str): Oyuna iletilecek ek komut satırı argümanları.
        env_vars (str): Oyuna aktarılacak özel ortam değişkenleri (örn: 'KEY=VAL FOO=BAR').
        source (str): Oyunun kaynağı ('manual', 'epic', 'gog', 'amazon', 'itch', 'steam').
        platform_id (str): Platforma özgü benzersiz tanımlayıcı (Epic app_name, GOG ID vb.).
        umu_id (str): UMU / ProtonFixes veritabanı ID'si (örn: '10010').
        winetricks (str): Oyun başlatılmadan önce prefix'e kurulacak Winetricks paketleri.
        epic_offline (bool): Epic oyunları için çevrimdışı (--offline) başlatma modu.
        custom_launch_method (str): Oyun bazlı başlatma yöntemi ('native' veya 'umu-run').
        use_mangohud (bool): MangoHud performans arayüzünün aktif edilip edilmeyeceği.
        use_gamemode (bool): Feral GameMode (gamemoderun) optimizasyonunun kullanımı.
        use_wined3d (bool): DXVK yerine OpenGL tabanlı WineD3D kullanımı.
        disable_esync (bool): Esync ve Fsync senkronizasyon mekanizmalarının devre dışı bırakılması.
        dll_overrides (str): WINEDLLOVERRIDES ortam değişkeni değeri (örn: 'dinput8=n,b').
        use_single_core (bool): Çoklu çekirdek çökme sorunları için oyunu tek CPU çekirdeğine sabitleme.
        use_virtual_desktop (bool): Wine sanal masaüstü (Virtual Desktop) emülasyonu.
        virtual_desktop_res (str): Sanal masaüstü çözünürlüğü (örn: '1280x720').
        force_x11 (bool): Wayland yerine X11 oturumu zorlama.
        use_win32_prefix (bool): 32-bit Wine mimarisi (WINEARCH=win32) zorlama.
        force_winxp (bool): Windows XP uyumluluk modu zorlama.
        use_sandbox (bool): Firejail / Bwrap korumalı alan izolasyonu.
        use_gamescope (bool): Gamescope mikro-pencerelendirici kullanımı.
        gamescope_res (str): Gamescope sanal çözünürlük değeri (örn: '1920x1080').
        use_upscaling (bool): FSR / DLSS / NVAPI ölçekleme desteği.
        use_dxvk_hud (bool): DXVK HUD performans katmanının aktif edilmesi.
        fps_limit (str): DXVK_FRAME_RATE FPS sınırlama değeri.
        steam_cloud_policy (str): Steam Cloud çakışma politikası ('', 'keep-local',
            'keep-cloud', 'no-cloud'); boşsa genel ayar uygulanır.
        steam_accept_anti_cheat (bool): Anti-cheat'li oyunu headless host ile
            başlatma onayı (vapor `--accept-anti-cheat`).
        steam_proton (str): vapor başlatmasında kullanılacak Proton build adı
            (örn. `Proton-GE`); boşsa vapor varsayılanı uygulanır.
    """

    name: str = ""
    exe_path: str = ""
    custom_wine: str = ""
    custom_prefix: str = ""
    arguments: str = ""
    env_vars: str = ""
    source: str = "manual"
    platform_id: str = ""
    umu_id: str = ""
    winetricks: str = ""
    epic_offline: bool = False
    custom_launch_method: str = ""

    # Uyumluluk ve Performans Bayrakları
    use_mangohud: bool = False
    use_gamemode: bool = False
    use_wined3d: bool = False
    disable_esync: bool = False
    dll_overrides: str = ""
    use_single_core: bool = False
    use_virtual_desktop: bool = False
    virtual_desktop_res: str = "1280x720"
    force_x11: bool = False
    use_win32_prefix: bool = False
    force_winxp: bool = False
    use_sandbox: bool = False
    use_gamescope: bool = False
    gamescope_res: str = "1920x1080"
    use_upscaling: bool = False
    use_dxvk_hud: bool = False
    fps_limit: str = ""
    steam_cloud_policy: str = ""
    steam_accept_anti_cheat: bool = False
    steam_proton: str = ""

    def safe_name(self) -> str:
        """
        Oyun adını dosya sistemi ve PID dosyalarında kullanılmak üzere güvenli bir stringe dönüştürür.

        Alfanümerik olmayan tüm karakterleri alt çizgi (_) karakterine dönüştürür.

        Returns:
            str: Yalnızca alfanümerik ve alt çizgi içeren güvenli dosya/dizin adı.
        """
        return re.sub(r"[^a-zA-Z0-9]", "_", self.name)

