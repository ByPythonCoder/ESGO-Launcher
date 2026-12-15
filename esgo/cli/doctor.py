# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Sistem Tanılama ve Sağlık Kontrolü Modülü (`doctor`).

Yapılandırma dosyaları, oyun kütüphanesi, yedekler, harici araçlar (`legendary`, `nile`,
`butler`, `gogdl`), kurulu Proton/Wine sürümleri ve sistem yardımcılarını (`gamescope`, `firejail`, `winetricks`)
denetleyerek sağlık raporu sunar.
"""

import json
import os
from pathlib import Path
import shutil
from typing import Type

from esgo.core import logger
from esgo.core.config import CONFIG_DIR, CONFIG_FILE, EsgoConfig, load_config
from esgo.core.library import GAMES_FILE, load_games
from esgo.core.tool_manager import get_tool_path
from esgo.runners.proton_finder import get_installed_protons


def _status(ok: bool, label: str, detail: str = "") -> None:
    """
    Durum kontrol sonucunu konsola biçimlendirilmiş olarak yazdırır.

    Args:
        ok (bool): Kontrolün başarılı olup olmadığı.
        label (str): Kontrol edilen bileşenin adı.
        detail (str, optional): Ek açıklama veya dosya yolu.
    """
    mark = "OK" if ok else "UYARI"
    line = f"[{mark}] {label}"
    if detail:
        line += f": {detail}"
    print(line)


def _check_json_file(label: str, path: str, expected_type: Type[object]) -> bool:
    """
    Belirtilen JSON dosyasının varlığını ve veri tipini doğrular.

    Args:
        label (str): Dosya etiketi.
        path (str): Doğrulanacak dosya yolu.
        expected_type (Type[object]): Beklenen veri tipi (örn: dict veya list).

    Returns:
        bool: Dosya geçerliyse True, aksi halde False.
    """
    if not os.path.exists(path):
        _status(False, label, f"bulunamadı ({path})")
        return False

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, expected_type):
            _status(False, label, f"beklenen JSON tipi değil ({path})")
            return False
        _status(True, label, path)
        return True
    except json.JSONDecodeError as e:
        _status(False, label, f"bozuk JSON: {e}")
    except OSError as e:
        _status(False, label, f"okunamadı: {e}")
    return False


def _check_tool(tool_name: str, required: bool = True) -> bool:
    """
    Gerekli veya opsiyonel harici aracın yolunu kontrol eder.

    Args:
        tool_name (str): Kontrol edilecek araç adı.
        required (bool, optional): Zorunlu araç olup olmadığı.

    Returns:
        bool: Araç mevcutsa True, aksi halde False.
    """
    path = get_tool_path(tool_name)
    if path:
        _status(True, tool_name, path)
        return True

    level = "gerekli" if required else "opsiyonel"
    _status(False, tool_name, f"{level} araç bulunamadı")
    return False


def _check_optional_system_tool(tool_name: str, description: str) -> bool:
    """
    Sistem PATH'inde opsiyonel bir komutun bulunup bulunmadığını kontrol eder.

    Args:
        tool_name (str): Komut adı.
        description (str): Aracın işlev açıklaması.

    Returns:
        bool: Sistemde mevcutsa True, aksi halde False.
    """
    path = shutil.which(tool_name)
    if path:
        _status(True, f"{tool_name} ({description})", path)
        return True

    _status(False, f"{tool_name} ({description})", "opsiyonel araç bulunamadı")
    return False


def _check_configured_proton(config: EsgoConfig) -> bool:
    """
    Yapılandırmada seçili varsayılan Proton/Wine yolunu kontrol eder.

    Args:
        config (EsgoConfig): ESGO yapılandırma nesnesi.

    Returns:
        bool: Geçerli çalıştırıcı varsa True, aksi halde False.
    """
    proton_path = (config.proton_path or "").strip(" \n\r\t\"'")
    if not proton_path:
        _status(False, "Varsayılan Proton/Wine", "ayar seçilmemiş")
        return False

    if os.path.isdir(proton_path):
        candidates = [
            str(Path(proton_path) / "proton"),
            str(Path(proton_path) / "wine"),
            str(Path(proton_path) / "files" / "bin" / "wine"),
            str(Path(proton_path) / "bin" / "wine"),
        ]
        executable = next((p for p in candidates if os.path.isfile(p) and os.access(p, os.X_OK)), "")
    else:
        executable = proton_path if os.path.isfile(proton_path) and os.access(proton_path, os.X_OK) else ""

    if executable:
        _status(True, "Varsayılan Proton/Wine", executable)
        return True

    _status(False, "Varsayılan Proton/Wine", f"geçerli çalıştırılabilir bulunamadı ({proton_path})")
    return False


def _check_backups() -> None:
    """
    Yedekleme klasörünün durumunu ve mevcut yedek dosyalarını denetler.
    """
    backup_dir = str(Path(CONFIG_DIR) / "backups")
    if not os.path.isdir(backup_dir):
        _status(False, "Yedek dizini", f"henüz oluşturulmamış ({backup_dir})")
        return

    config_backups = [name for name in os.listdir(backup_dir) if name.startswith("config_")]
    game_backups = [name for name in os.listdir(backup_dir) if name.startswith("installed_games_")]
    _status(True, "Yedek dizini", backup_dir)
    _status(True, "Config yedekleri", str(len(config_backups)))
    _status(True, "Oyun kütüphanesi yedekleri", str(len(game_backups)))


def run_doctor() -> None:
    """
    ESGO kurulumunu, konfigürasyonu ve dış bağımlılıkları denetleyip ekrana özet rapor basar.
    """
    logger.info("Doctor calistiriliyor.")
    print("\n=== ESGO Doctor ===")

    config = load_config()

    print("\n-- Dosyalar --")
    _status(os.path.isdir(CONFIG_DIR), "Config dizini", CONFIG_DIR)
    _check_json_file("Config dosyası", CONFIG_FILE, dict)
    _check_json_file("Oyun kütüphanesi", GAMES_FILE, list)

    try:
        games = load_games()
        _status(True, "Kütüphane kayıtları", f"{len(games)} oyun")
    except Exception as e:
        _status(False, "Kütüphane kayıtları", str(e))

    _check_backups()

    print("\n-- Araçlar --")
    required_tools = ["legendary", "nile", "butler", "gogdl"]
    for tool in required_tools:
        _check_tool(tool)
    _check_tool("vapor", required=False)

    print("\n-- Çalıştırma Ortamı --")
    _check_configured_proton(config)
    protons = get_installed_protons()
    _status(bool(protons), "Bulunan Proton/Wine sayısı", str(len(protons)))
    _check_optional_system_tool("firejail", "sandbox")
    _check_optional_system_tool("gamescope", "izole tam ekran")
    _check_optional_system_tool("winetricks", "prefix bileşenleri")

    print("\n-- Yollar --")
    if config.download_path:
        _status(os.path.isdir(config.download_path), "İndirme yolu", config.download_path)
    else:
        _status(False, "İndirme yolu", "ayar boş")

    if config.prefix_path:
        _status(os.path.isdir(config.prefix_path), "Varsayılan prefix yolu", config.prefix_path)
    else:
        _status(False, "Varsayılan prefix yolu", "ayar boş")

    print("\n[BİTTİ] Doctor kontrolü tamamlandı.")

