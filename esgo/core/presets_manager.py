# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Hazır Yapılandırma Şablonları (Presets) Modülü.

Oyunlar için sık kullanılan ortam değişkenleri, Winetricks paketleri ve
başlatma argümanlarını şablon olarak saklar ve yönetir (`~/.config/esgo/presets.json`).
"""

import json
import os
from typing import Optional

from esgo.core import logger
from esgo.core.file_utils import safe_json_save
from esgo.core.xdg import esgo_config_dir

_PRESETS_FILE: str = str(esgo_config_dir() / "presets.json")


def get_presets_file() -> str:
    """
    Presets JSON dosyasının mutlak yolunu döndürür.

    Returns:
        str: Presets dosya yolu.
    """
    return _PRESETS_FILE


class PresetsManager:
    """
    Hazır ayar şablonlarını yöneten Singleton sınıfı.
    """

    _instance: Optional["PresetsManager"] = None

    def __new__(cls) -> "PresetsManager":
        """
        PresetsManager nesnesinin tekil örneğini oluşturur veya mevcut olanı döndürür.

        Returns:
            PresetsManager: Singleton şablon yöneticisi örneği.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.preset_file = get_presets_file()
            cls._instance.data = cls._instance._load()
        return cls._instance

    def _load(self) -> dict[str, object]:
        """
        Şablon verilerini diskten yükler.

        Returns:
            dict[str, object]: Yüklenen veya varsayılan şablon sözlüğü (JSON object).
        """
        if os.path.exists(self.preset_file):
            try:
                with open(self.preset_file, "r", encoding="utf-8") as f:
                    data: dict[str, object] = json.load(f)
                    if isinstance(data, dict):
                        return data
            except json.JSONDecodeError as e:
                logger.warning(f"Presets dosyasi bozuk JSON iceriyor, sifirlaniyor: {e}")
            except Exception as e:
                logger.warning(f"Presets dosyasi okunamadi ({self.preset_file}): {e}")
        return {"presets": {}}

    def _save(self) -> bool:
        """
        Mevcut şablon verilerini atomik olarak diske kaydeder.

        Returns:
            bool: Kayıt başarılıysa True, aksi halde False.
        """
        try:
            safe_json_save(self.preset_file, self.data)
            return True
        except Exception as e:
            logger.error(f"Presets kaydedilemedi ({self.preset_file}): {e}")
            return False

    def get_all(self) -> dict[str, dict[str, str]]:
        """
        Kayıtlı tüm hazır şablonları döndürür.

        Returns:
            dict[str, dict[str, str]]: Şablon adı -> şablon ayarları sözlüğü.
        """
        presets = self.data.get("presets", {})
        if isinstance(presets, dict):
            return presets
        return {}

    def add_preset(self, name: str, env_vars: str = "", winetricks: str = "", arguments: str = "") -> None:
        """
        Yeni bir şablon ekler veya mevcut şablonu günceller.

        Args:
            name (str): Şablon adı.
            env_vars (str, optional): Ortam değişkenleri stringi.
            winetricks (str, optional): Winetricks paketleri stringi.
            arguments (str, optional): Başlatma argümanları stringi.
        """
        presets = self.data.setdefault("presets", {})
        presets[name] = {
            "env_vars": env_vars,
            "winetricks": winetricks,
            "arguments": arguments,
        }
        self._save()
        logger.info(f"Preset kaydedildi: {name}")

    def delete_preset(self, name: str) -> bool:
        """
        Belirtilen ada sahip şablonu siler.

        Args:
            name (str): Silinecek şablon adı.

        Returns:
            bool: Şablon mevcut olup silindiyse True, bulunamadıysa False.
        """
        presets = self.data.get("presets", {})
        if isinstance(presets, dict) and name in presets:
            del presets[name]
            self._save()
            logger.info(f"Preset silindi: {name}")
            return True
        return False

