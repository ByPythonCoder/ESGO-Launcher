# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Araç Yolu ve Bağımlılık Çözümleme Modülü.

ESGO Launcher'ın bağımlı olduğu harici CLI araçlarının (`legendary`, `gogdl`, `nile`,
`butler`, `soda`, `proton`) dosya yollarını kullanıcı dizini, sistem PATH'i veya
gömülü dizinler arasından öncelik sırasına göre bulur.
"""

import os
from pathlib import Path
import shutil
import sys
from typing import Optional

from esgo.core import logger
from esgo.core.xdg import esgo_bin_dir

# ESGO'nun araçlarını saklayacağı kullanıcı dizini (XDG: $XDG_DATA_HOME/esgo/bin)
USER_BIN_DIR: str = str(esgo_bin_dir())

if getattr(sys, "frozen", False):
    INTERNAL_DIR: str = getattr(sys, "_MEIPASS", "")
    TOOLS_DIR: str = str(Path(INTERNAL_DIR) / "esgo" / "tools")
else:
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    TOOLS_DIR = str(Path(BASE_DIR) / "esgo" / "tools")


def get_tool_path(tool_name: str) -> str:
    """
    Belirtilen aracın çalıştırılabilir tam dosya yolunu akıllıca tespit eder.

    Öncelik Sırası:
    1. Kullanıcı özel dizini (`~/.local/share/esgo/bin`) - Güncellemeler ve manuel indirmeler için.
    2. Sistem PATH'i (`shutil.which`) - Sistem paket yöneticisiyle kurulan araçlar.
    3. ESGO Gömülü araçlar (`TOOLS_DIR`) - Fallback / taşınabilir mod.

    Args:
        tool_name (str): Aranacak aracın adı (örn: 'legendary', 'nile', 'gogdl', 'soda').

    Returns:
        str: Aracın çalıştırılabilir tam yolu; bulunamazsa boş string döner.
    """
    # 1. Kullanıcı dizini (En öncelikli - Güncellemeler buraya inecek)
    user_path = str(Path(USER_BIN_DIR) / tool_name)
    if os.path.lexists(user_path):
        if os.path.islink(user_path) and not os.path.exists(user_path):
            logger.warning(f"Kirik sembolik baglanti temizleniyor: {user_path}")
            try:
                os.unlink(user_path)
            except OSError as e:
                logger.debug(f"Kirik link silinemedi: {e}")
        elif os.path.isfile(user_path) and os.access(user_path, os.X_OK):
            return user_path

        # Dizinse içinde wine/proton binary'si ara (soda, proton gibi araçlar için)
        if os.path.isdir(user_path):
            wine_bin = find_wine_binary(user_path)
            if wine_bin:
                return wine_bin

    # 2. Sistem PATH'i
    system_path = shutil.which(tool_name)
    if system_path:
        return system_path

    # 3. ESGO Gömülü araçlar (Fallback / Klasik yöntem)
    embedded_path = str(Path(TOOLS_DIR) / tool_name / tool_name)
    if os.path.exists(embedded_path) and os.access(embedded_path, os.X_OK):
        return embedded_path

    embedded_flat = str(Path(TOOLS_DIR) / tool_name)
    if os.path.exists(embedded_flat) and os.access(embedded_flat, os.X_OK):
        return embedded_flat

    logger.error(f"Bagimli arac bulunamadi: {tool_name}")
    return ""


def find_wine_binary(search_dir: str) -> str:
    """
    Belirtilen dizin altında `wine` veya `proton` çalıştırılabilirini özyinelemeli olarak arar.

    Args:
        search_dir (str): Arama yapılacak kök dizin yolu.

    Returns:
        str: Bulunan çalıştırılabilir dosyanın yolu; bulunamazsa boş string.
    """
    if not os.path.isdir(search_dir):
        return ""

    # Önce yaygın konumları dene
    candidates = [
        str(Path(search_dir) / "proton"),
        str(Path(search_dir) / "bin" / "wine"),
        str(Path(search_dir) / "wine"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c

    # Alt dizinlerde recursive ara
    try:
        for root, _dirs, files in os.walk(search_dir):
            for f in files:
                if f in ("wine", "proton", "wine64"):
                    fp = str(Path(root) / f)
                    if os.access(fp, os.X_OK):
                        return fp
    except (PermissionError, OSError) as e:
        logger.debug(f"find_wine_binary tarama hatasi ({search_dir}): {e}")

    return ""


def find_any_wine_in_esgo_bin() -> str:
    """
    `~/.local/share/esgo/bin` altında herhangi bir Soda/Proton/Wine çalıştırıcısı arar.

    Returns:
        str: Bulunan ikili dosyanın yolu veya boş string.
    """
    if not os.path.isdir(USER_BIN_DIR):
        return ""

    for tool in ("soda", "proton"):
        d = str(Path(USER_BIN_DIR) / tool)
        if os.path.isdir(d) or (os.path.islink(d) and os.path.exists(d)):
            result = find_wine_binary(d)
            if result:
                return result

    return find_wine_binary(USER_BIN_DIR)

