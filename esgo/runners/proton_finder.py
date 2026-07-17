import os
import shutil
from functools import lru_cache

@lru_cache(maxsize=1)
def get_installed_protons() -> list[tuple[str, str]]:
    """Sistemdeki yüklü Proton/Wine sürümlerini bulur ve (ad, tam_yol) şeklinde döndürür."""
    search_dirs = [
        os.path.expanduser("~/.local/share/Steam/compatibilitytools.d"),
        os.path.expanduser("~/.steam/root/compatibilitytools.d"),
        os.path.expanduser("~/.steam/steam/compatibilitytools.d"),
        "/usr/share/steam/compatibilitytools.d",
        os.path.expanduser("~/.local/share/Steam/steamapps/common"),
        os.path.expanduser("~/.steam/root/steamapps/common"),
        os.path.expanduser("~/.steam/steam/steamapps/common"),
    ]
    
    found = []
    seen_paths = set()
    
    for d in search_dirs:
        if os.path.isdir(d):
            try:
                for entry in os.listdir(d):
                    try:
                        p_path = os.path.abspath(os.path.join(d, entry))
                        real_p = os.path.realpath(p_path)
                        if os.path.isdir(real_p) and real_p not in seen_paths:
                            # Eğer steamapps/common içindeysek, sadece ismi 'Proton' ile başlayanlara bakalım
                            if "steamapps/common" in d and not entry.lower().startswith("proton"):
                                continue
                                
                            if os.path.exists(os.path.join(real_p, "proton")):
                                found.append((entry, real_p))
                                seen_paths.add(real_p)
                    except (PermissionError, OSError):
                        pass
            except (PermissionError, OSError):
                pass

    # Sistemde kurulu olan wine komutunu da ekle
    wine_bin = shutil.which("wine")
    if wine_bin:
        found.append(("System Wine", wine_bin))
        
    return found
