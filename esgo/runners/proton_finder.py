# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Proton ve Wine Sürüm Tespit Modülü (ProtonFinder).

Steam uyumluluk araçları dizinleri (`compatibilitytools.d`, `steamapps/common`),
özel Proton paketleri (GE-Proton, Proton-CachyOS, Soda) ve sistem Wine çalıştırıcılarını
tarayarak çalıştırılabilir runner listesi sunar.
"""

import os
from pathlib import Path
import shutil
from functools import lru_cache
from typing import List, Set, Tuple

from esgo.core import logger
from esgo.core.xdg import esgo_bin_dir


@lru_cache(maxsize=1)
def get_installed_protons() -> List[Tuple[str, str]]:
    """
    Sistemde kurulu olan tüm Proton ve Wine sürümlerini tarar ve önbellekler.

    Arama Konumları:
    - `~/.local/share/Steam/compatibilitytools.d`
    - `~/.steam/root/compatibilitytools.d`
    - `~/.steam/steam/compatibilitytools.d`
    - `/usr/share/steam/compatibilitytools.d`
    - `~/.local/share/Steam/steamapps/common`
    - `~/.steam/root/steamapps/common`
    - `~/.steam/steam/steamapps/common`
    - Sistem PATH'indeki `wine`

    Returns:
        List[Tuple[str, str]]: (Sürüm Adı, Dosya Yolu) demetlerinin listesi.
    """
    search_dirs: List[str] = [
        os.path.expanduser("~/.local/share/Steam/compatibilitytools.d"),
        os.path.expanduser("~/.steam/root/compatibilitytools.d"),
        os.path.expanduser("~/.steam/steam/compatibilitytools.d"),
        "/usr/share/steam/compatibilitytools.d",
        os.path.expanduser("~/.local/share/Steam/steamapps/common"),
        os.path.expanduser("~/.steam/root/steamapps/common"),
        os.path.expanduser("~/.steam/steam/steamapps/common"),
        str(esgo_bin_dir()),
    ]

    found: List[Tuple[str, str]] = []
    seen_paths: Set[str] = set()

    for d in search_dirs:
        if os.path.isdir(d):
            try:
                for entry in os.listdir(d):
                    try:
                        p_path = os.path.abspath(str(Path(d) / entry))
                        real_p = os.path.realpath(p_path)
                        if os.path.isdir(real_p) and real_p not in seen_paths:
                            # steamapps/common içindeyse sadece 'proton' ile başlayanları al
                            if "steamapps/common" in d and not entry.lower().startswith("proton"):
                                continue

                            has_proton = os.path.exists(str(Path(real_p) / "proton"))
                            has_wine = os.path.exists(str(Path(real_p) / "wine")) or os.path.exists(
                                str(Path(real_p) / "bin" / "wine")
                            )
                            if has_proton or has_wine:
                                found.append((entry, real_p))
                                seen_paths.add(real_p)
                    except (PermissionError, OSError) as e:
                        logger.debug(f"Proton dizini okunamadi ({entry}): {e}")
            except (PermissionError, OSError) as e:
                logger.debug(f"Proton arama dizini taranamadi ({d}): {e}")

    # Sistemde kurulu olan wine komutunu da ekle
    wine_bin = shutil.which("wine")
    if wine_bin:
        found.append(("System Wine", wine_bin))

    return found


class ProtonFinder:
    """
    Proton ve Wine sürümlerini keşfetmek için statik yardımcı sınıf.
    """

    @staticmethod
    def get_protons() -> List[Tuple[str, str]]:
        """
        Sistemdeki mevcut Proton ve Wine kurulumlarını döndürür.

        Returns:
            List[Tuple[str, str]]: (Ad, Yol) ikilileri.
        """
        return get_installed_protons()

