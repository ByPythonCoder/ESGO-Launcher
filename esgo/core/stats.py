# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun İstatistikleri ve Süre Takibi Modülü.

Oyun oturumlarının başlangıç/bitiş zamanlarını, toplam oynama sürelerini ve
başlatma sayılarını `~/.config/esgo/stats.json` dosyasında depolar.
"""

import datetime
import json
import os
from typing import Optional

from esgo.core import logger
from esgo.core.file_utils import safe_json_save
from esgo.core.xdg import esgo_config_dir

# İstatistik dosyası her zaman kullanıcı konfig dizinine yazılır.
_STATS_FILE: str = str(esgo_config_dir() / "stats.json")


def get_stats_file() -> str:
    """
    İstatistik JSON dosyasının mutlak yolunu döndürür.

    Returns:
        str: İstatistik dosya yolu.
    """
    return _STATS_FILE


class StatsTracker:
    """
    Oyun istatistiklerini (toplam süre, başlatma sayısı, son oturumlar) yöneten Singleton sınıfı.
    """

    _instance: Optional["StatsTracker"] = None

    def __new__(cls) -> "StatsTracker":
        """
        StatsTracker nesnesinin tekil örneğini oluşturur veya mevcut olanı döndürür.

        Returns:
            StatsTracker: Singleton istatistik yöneticisi örneği.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.stats_file = get_stats_file()
            cls._instance.data = cls._instance._load()
        return cls._instance

    def _load(self) -> dict[str, object]:
        """
        İstatistik verilerini diskten yükler.

        Returns:
            dict[str, object]: Yüklenen veya sıfırlanan istatistik sözlüğü (JSON object).
        """
        if os.path.exists(self.stats_file):
            try:
                with open(self.stats_file, "r", encoding="utf-8") as f:
                    data: dict[str, object] = json.load(f)
                    if isinstance(data, dict):
                        return data
            except (json.JSONDecodeError, OSError, ValueError, TypeError, UnicodeDecodeError) as e:
                logger.warning(f"Istatistik dosyasi okunamadi ({self.stats_file}), sifirlaniyor: {e}")
        return {"games": {}}

    def _save(self) -> bool:
        """
        Mevcut istatistik verilerini atomik olarak kaydeder.

        Returns:
            bool: Kayıt başarılıysa True, aksi halde False.
        """
        try:
            safe_json_save(self.stats_file, self.data)
            return True
        except (OSError, TypeError, ValueError) as e:
            logger.error(f"Istatistik kaydedilemedi ({self.stats_file}): {e}")
            return False

    def record_session(self, name: str, start: datetime.datetime, end: datetime.datetime) -> None:
        """
        Tamamlanan bir oyun oturumunu istatistiklere kaydeder.

        10 saniyeden kısa süren (yanlış tıklama vb.) oturumlar göz ardı edilir.

        Args:
            name (str): Oyunun adı.
            start (datetime.datetime): Oturum başlangıç zamanı.
            end (datetime.datetime): Oturum bitiş zamanı.
        """
        duration = int((end - start).total_seconds())
        if duration < 10:
            logger.debug(f"10 saniyeden kisa oturum istatistige eklenmedi ({name}: {duration}s)")
            return

        games: dict[str, object] = self.data.setdefault("games", {})  # type: ignore[assignment]
        g: dict[str, object] = games.setdefault(  # type: ignore[assignment]
            name,
            {"total_seconds": 0, "launch_count": 0, "last_played": None, "sessions": []},
        )

        g["total_seconds"] += duration
        g["launch_count"] += 1
        g["last_played"] = end.isoformat()

        g["sessions"].append({
            "start": start.isoformat(),
            "end": end.isoformat(),
            "duration": duration,
        })

        if len(g["sessions"]) > 30:
            g["sessions"] = g["sessions"][-30:]

        self._save()
        logger.info(f"Oturum kaydedildi: {name} (+{duration}s)")

    def get_all(self) -> list[dict[str, object]]:
        """
        Tüm oyunların istatistiklerini toplam oynanma süresine göre azalan sırada döndürür.

        Returns:
            list[dict[str, object]]: Sıralı istatistik kayıtları listesi (JSON-benzeri object değerleri).
        """
        res: list[dict[str, object]] = []
        games_dict = self.data.get("games", {})
        if isinstance(games_dict, dict):
            for name, d in games_dict.items():
                if isinstance(d, dict):
                    res.append({"name": name, **d})
        return sorted(res, key=lambda x: x.get("total_seconds", 0), reverse=True)

