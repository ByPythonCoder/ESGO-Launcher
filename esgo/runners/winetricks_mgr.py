# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Winetricks Yönetim ve Paket Kurulum Modülü.

Oyunlar veya Wine Prefix'leri için gerekli DLL/Runtime bileşenlerini (`dxvk`, `vcrun2022`,
`dotnet48`, `d3dcompiler_47` vb.) kurar veya Winetricks Zenity/YAD grafik arayüzünü başlatır.
"""

import os
from pathlib import Path
import shutil
import subprocess
from typing import List, Optional, Tuple

from esgo.core import logger
from esgo.core.process_runner import run_inherit

_HAS_WINETRICKS: bool = shutil.which("winetricks") is not None


def is_winetricks_available() -> bool:
    """
    Sistem PATH'inde `winetricks` komutunun bulunup bulunmadığını kontrol eder.

    Returns:
        bool: Winetricks kuruluysa True, aksi halde False.
    """
    return _HAS_WINETRICKS


def run_winetricks(
    prefix_path: str,
    proton_path: str,
    packages: Optional[List[str]] = None,
    use_gui: bool = False,
) -> Tuple[bool, str]:
    """
    Belirtilen Wine Prefix üzerinde Winetricks'i grafik arayüzle veya komut satırı paketleriyle çalıştırır.

    Args:
        prefix_path (str): Hedef Wine Prefix dizin yolu (`WINEPREFIX`).
        proton_path (str): Kullanılacak özel Wine/Proton binary veya kök dizin yolu (`WINE`).
        packages (Optional[List[str]], optional): Kurulacak bileşenler listesi (örn: `['dxvk', 'vcrun2022']`).
        use_gui (bool, optional): True ise parametresiz başlatarak Zenity arayüzünü açar.

    Returns:
        Tuple[bool, str]: (Başarı Durumu, Durum Mesajı).
    """
    if not is_winetricks_available():
        logger.error("Winetricks sistemde kurulu değil.")
        return False, "Winetricks sistemde bulunamadı (lütfen yükleyin: sudo pacman -S winetricks vb.)."

    env = os.environ.copy()
    if prefix_path:
        env["WINEPREFIX"] = prefix_path

    # Eğer özel bir proton_path (wine aracı) seçiliyse, winetricks'in o wine'ı kullanmasını sağlayalım
    if proton_path:
        act_wine = proton_path
        if os.path.isdir(proton_path):
            if os.path.exists(str(Path(proton_path) / "files/bin/wine")):  # Proton yapısı
                act_wine = str(Path(proton_path) / "files/bin/wine")
            elif os.path.exists(str(Path(proton_path) / "bin/wine")):
                act_wine = str(Path(proton_path) / "bin/wine")
            elif os.path.exists(str(Path(proton_path) / "wine")):
                act_wine = str(Path(proton_path) / "wine")

        if os.path.exists(act_wine):
            env["WINE"] = act_wine

    cmd = ["winetricks"]

    if not use_gui and packages:
        cmd.extend(packages)

    try:
        logger.info(f"Winetricks baslatiliyor: {cmd} (Prefix: {prefix_path})")
        if use_gui:
            run_inherit(cmd, env=env)
        else:
            try:
                run_inherit(cmd, env=env, timeout=1800)
            except subprocess.TimeoutExpired:
                logger.error("Winetricks isleme devam edemedi (Zaman Asimi - 30 Dk).")
                return (
                    False,
                    "İşlem çok uzun sürdüğü için (zaman aşımı) iptal edildi. İnternet bağlantınızı kontrol edin.",
                )
        return True, "İşlem tamamlandı."
    except Exception as e:
        logger.error(f"Winetricks calistirilamadi: {e}")
        return False, str(e)


class WinetricksManager:
    """
    Winetricks işlemlerini yönetmek için statik yardımcı sınıf.
    """

    @staticmethod
    def is_available() -> bool:
        """
        Winetricks'in kullanılabilirliğini kontrol eder.

        Returns:
            bool: Kuruluysa True, aksi halde False.
        """
        return is_winetricks_available()

    @staticmethod
    def execute(
        prefix_path: str,
        proton_path: str,
        packages: Optional[List[str]] = None,
        use_gui: bool = False,
    ) -> Tuple[bool, str]:
        """
        Winetricks komutunu çalıştırır.

        Args:
            prefix_path (str): Wine Prefix yolu.
            proton_path (str): Wine/Proton çalıştırıcı yolu.
            packages (Optional[List[str]], optional): Kurulacak paket listesi.
            use_gui (bool, optional): Grafik arayüz bayrağı.

        Returns:
            Tuple[bool, str]: Sonuç durumu ve açıklama mesajı.
        """
        return run_winetricks(prefix_path, proton_path, packages, use_gui)

