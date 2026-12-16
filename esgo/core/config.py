# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Global Yapılandırma Yönetimi Modülü.

ESGO Launcher'ın kullanıcı ayarlarını (`~/.config/esgo/config.json`) yükler,
doğrular, önbelleğe alır ve diske atomik olarak kaydeder.
"""

import json
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Optional

from esgo.core import logger
from esgo.core.file_utils import create_file_backup, safe_json_save
from esgo.core.i18n import set_language
from esgo.core.xdg import esgo_config_dir, esgo_log_dir

# Verilerin saklanacağı ana dizin (XDG: $XDG_CONFIG_HOME/esgo veya ~/.config/esgo)
CONFIG_DIR: str = str(esgo_config_dir())
CONFIG_FILE: str = str(Path(CONFIG_DIR) / "config.json")

# Loglar ve geçici dosyalar için ana dizin tespiti — pathlib ile
if getattr(sys, "frozen", False):
    BASE_DIR: str = str(Path(sys.executable).parent)
else:
    BASE_DIR: str = str(Path(__file__).resolve().parents[2])

_config_cache: Optional["EsgoConfig"] = None


@dataclass
class EsgoConfig:
    """
    ESGO Launcher'ın global yapılandırma ayarlarını tutan veri sınıfı.

    Attributes:
        proton_path (str): Global olarak kullanılacak varsayılan Proton/Wine çalıştırıcı yolu.
        download_path (str): Oyun indirme ve kurulumlarının yapılacağı varsayılan dizin.
        prefix_path (str): Global varsayılan Wineprefix dizini.
        language (str): Arayüz dili ('tr' veya 'en').
        verbose_output (bool): Detaylı konsol çıktısının aktif olup olmadığı.
        itch_api_key (str): Itch.io entegrasyonu için API anahtarı.
        launch_method (str): Global başlatma yöntemi ('native' veya 'umu-run').
        steam_cloud_policy (str): Varsayılan Steam Cloud çakışma politikası
            ('', 'keep-local', 'keep-cloud', 'no-cloud'); oyun özelinde ezilebilir.
    """

    proton_path: str = ""
    download_path: str = ""
    prefix_path: str = ""
    language: str = "tr"
    verbose_output: bool = True
    itch_api_key: str = ""
    launch_method: str = "native"
    steam_cloud_policy: str = ""

    def get_log_dir(self) -> str:
        """
        Log dosyalarının kaydedileceği dizin yolunu döndürür.

        Özel indirme yolu tanımlıysa içindeki `.logs` dizinini, aksi halde
        temel dizindeki `.logs` veya `~/.config/esgo/logs` dizinini kullanır.
        Tüm yol birleştirmeleri `pathlib.Path` ile yapılır.

        Returns:
            str: Log dizininin mutlak dosya yolu.
        """
        if self.download_path:
            return str(Path(self.download_path) / ".logs")
        base_log = str(Path(BASE_DIR) / ".logs")
        try:
            Path(base_log).mkdir(parents=True, exist_ok=True)
            test_file = str(Path(base_log) / ".write_test")
            Path(test_file).write_text("", encoding="utf-8")
            Path(test_file).unlink(missing_ok=True)
            return base_log
        except (OSError, IOError):
            fallback = str(esgo_log_dir())
            return fallback


def load_config() -> EsgoConfig:
    """
    Kullanıcı konfigürasyon dosyasını (`config.json`) yükler ve ayrıştırır.

    Dosya mevcut değilse veya bozuksa varsayılan ayarlarla yeni bir `EsgoConfig` nesnesi döndürür.
    Yüklenen ayarlar bellek içi önbellekte (`_config_cache`) saklanır.

    Returns:
        EsgoConfig: Yüklenen veya varsayılan konfigürasyon nesnesi.
    """
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("Config kök verisi JSON nesnesi olmalıdır.")
            known_fields = {field.name for field in fields(EsgoConfig)}
            filtered = {k: v for k, v in data.items() if k in known_fields}
            config = EsgoConfig(**filtered)
            set_language(config.language)
            _config_cache = config
            return config
        except json.JSONDecodeError as e:
            logger.warning(f"Config dosyasi bozuk JSON iceriyor: {e}. Varsayilanlar yukleniyor.")
            print(f"[UYARI] Config dosyası bozuk JSON içeriyor: {e}. Varsayılanlar yükleniyor.")
        except (OSError, ValueError, TypeError, UnicodeDecodeError) as e:
            logger.warning(f"Config dosyasi okunamadi: {e}. Varsayilanlar yukleniyor.")
            print(f"[UYARI] Config dosyası okunamadı: {e}. Varsayılanlar yükleniyor.")

    _config_cache = EsgoConfig()
    set_language(_config_cache.language)
    return _config_cache


def save_config(config: EsgoConfig) -> bool:
    """
    Belirtilen yapılandırma nesnesini atomik olarak `config.json` dosyasına kaydeder.

    Kayıttan önce eski dosyanın yedeğini alır ve önbelleği günceller.

    Args:
        config (EsgoConfig): Kaydedilecek yapılandırma nesnesi.

    Returns:
        bool: Kayıt başarılıysa True, hata durumunda False.
    """
    global _config_cache
    try:
        create_file_backup(CONFIG_FILE)
        safe_json_save(CONFIG_FILE, asdict(config))
        _config_cache = config
        logger.info(f"Ayarlar basariyla kaydedildi: {CONFIG_FILE}")
        print(f"[BİLGİ] Ayarlar başarıyla kaydedildi: {CONFIG_FILE}")
        return True
    except (OSError, TypeError, ValueError) as e:
        logger.error(f"Ayarlar kaydedilemedi ({CONFIG_FILE}): {e}")
        print(f"[HATA] Ayarlar kaydedilemedi: {e}")
        return False

