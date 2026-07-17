import re
from dataclasses import dataclass

@dataclass
class GameEntry:
    name: str = ""
    exe_path: str = ""
    custom_wine: str = ""           # Boşsa config'den alır
    custom_prefix: str = ""         # Boşsa config'den alır
    arguments: str = ""
    env_vars: str = ""
    source: str = "manual"          # "manual", "epic", "steam", vs.
    platform_id: str = ""           # (Eski epic_app_name/steam_appid/gog_id kargaşasını tek değişkende çözeriz)
    umu_id: str = ""                # UMU-Run için özel ID (örn: 10010)
    winetricks: str = ""            # Winetricks için ek komutlar/argümanlar
    epic_offline: bool = False      # Epic oyunları için çevrimdışı (--offline) mod
    
    # Uyumluluk ve Performans Flagleri
    use_mangohud: bool = False
    use_gamemode: bool = False
    use_wined3d: bool = False       # PROTON_USE_WINED3D=1 (Eski oyunlar için)
    disable_esync: bool = False      # PROTON_NO_ESYNC=1 ve PROTON_NO_FSYNC=1
    dll_overrides: str = ""         # WINEDLLOVERRIDES (Örn: dinput8=n,b)
    use_single_core: bool = False   # taskset -c 0 (Eski oyun çökmeleri için)
    use_virtual_desktop: bool = False
    virtual_desktop_res: str = "1280x720"
    force_x11: bool = False         # Wayland'i kapat, X11 zorla
    use_win32_prefix: bool = False  # WINEARCH=win32 zorla (Prefix sıfırlanmalı)
    force_winxp: bool = False       # Windows XP uyumluluk modu
    use_sandbox: bool = False       # Firejail/Bwrap izolasyonu
    use_gamescope: bool = False     # Gamescope Mikro-Görüntüleyicisi
    gamescope_res: str = "1920x1080" # Gamescope sanal çözünürlüğü
    use_upscaling: bool = False     # FSR/DLSS ve NVAPI desteği
    use_dxvk_hud: bool = False      # DXVK_HUD=full (Performans göstergesi)
    fps_limit: str = ""             # Maksimum FPS sınırı (DXVK_FRAME_RATE)

    def safe_name(self) -> str:
        return re.sub(r'[^a-zA-Z0-9]', '_', self.name)
