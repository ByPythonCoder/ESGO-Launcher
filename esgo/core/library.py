# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun Kütüphanesi Yönetim Modülü.

Kullanıcının kurulu ve kayıtlı tüm oyunlarını (`~/.config/esgo/installed_games.json`)
dosyasından yükler, alfabetik sıralar, önbelleğe alır ve atomik olarak kaydeder.
"""

import json
import os
from dataclasses import asdict, fields
from pathlib import Path
from typing import Optional

from esgo.core import logger
from esgo.core.file_utils import create_file_backup, safe_json_save
from esgo.core.xdg import esgo_config_dir
from esgo.models.game_model import GameEntry

# Verilerin saklanacağı ana dizin (XDG: $XDG_CONFIG_HOME/esgo veya ~/.config/esgo)
CONFIG_DIR: str = str(esgo_config_dir())
GAMES_FILE: str = str(Path(CONFIG_DIR) / "installed_games.json")

# GameEntry alanlarını modül düzeyinde önbellekle (her load_games çağrısında hesaplamayı önler)
_GAME_ENTRY_FIELDS: frozenset[str] = frozenset(f.name for f in fields(GameEntry))
_GAME_ENTRY_STR_FIELDS: frozenset[str] = frozenset(
    f.name for f in fields(GameEntry) if f.type is str
)
_GAME_ENTRY_BOOL_FIELDS: frozenset[str] = frozenset(
    f.name for f in fields(GameEntry) if f.type is bool
)

_GAMES_CACHE: Optional[list[GameEntry]] = None


def load_games() -> list[GameEntry]:
    """
    Kullanıcının oyun kütüphanesini (`installed_games.json`) diskten okur.

    Geçersiz kayıtları filtreler, bilinen alanları `GameEntry` modeline eşler,
    oyunları isme göre alfabetik sıralar ve bellek içi önbelleği (`_GAMES_CACHE`) günceller.

    Returns:
        list[GameEntry]: Kütüphanedeki oyun nesnelerinin sıralı listesi.
    """
    global _GAMES_CACHE
    if _GAMES_CACHE is not None:
        return _GAMES_CACHE

    games: list[GameEntry] = []
    if os.path.exists(GAMES_FILE):
        try:
            with open(GAMES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, list):
                    raise ValueError("Oyun kütüphanesi JSON listesi olmalıdır.")
                for item in data:
                    if not isinstance(item, dict):
                        logger.warning("Gecersiz oyun kaydi atlandi.")
                        print("[UYARI] Geçersiz oyun kaydı atlandı.")
                        continue
                    filtered = {k: v for k, v in item.items() if k in _GAME_ENTRY_FIELDS}
                    # Elle/önceki sürümlerle bozulmuş tipleri normalize et:
                    # name=None gibi değerler aksi halde sıralamada çöküyordu.
                    for key in _GAME_ENTRY_STR_FIELDS:
                        if key in filtered and not isinstance(filtered[key], str):
                            filtered[key] = "" if filtered[key] is None else str(filtered[key])
                    for key in _GAME_ENTRY_BOOL_FIELDS:
                        if key in filtered:
                            filtered[key] = bool(filtered[key])
                    try:
                        games.append(GameEntry(**filtered))
                    except (TypeError, ValueError) as rec_err:
                        logger.warning(f"Gecersiz oyun kaydi atlandi: {rec_err}")
                        print(f"[UYARI] Geçersiz oyun kaydı atlandı: {rec_err}")
        except json.JSONDecodeError as e:
            logger.warning(f"Oyun kutuphanesi bozuk JSON iceriyor, onarim deneniyor: {e}")
            print(f"[UYARI] Oyun kütüphanesi bozuk JSON içeriyor, onarım deneniyor: {e}")
        except (OSError, ValueError, TypeError, UnicodeDecodeError) as e:
            logger.warning(f"Oyun kutuphanesi okunamadi: {e}")
            print(f"[UYARI] Oyun kütüphanesi okunamadı: {e}")

    games.sort(key=lambda g: g.name.lower())
    _GAMES_CACHE = games
    return games


def save_games(games: list[GameEntry]) -> bool:
    """
    Oyun listesini alfabetik sıralayarak `installed_games.json` dosyasına atomik kaydeder.

    Kayıttan önce eski dosyanın yedeğini alır ve bellek içi önbelleği senkronize eder.

    Args:
        games (list[GameEntry]): Kaydedilecek `GameEntry` nesneleri listesi.

    Returns:
        bool: Kayıt başarılıysa True, hata oluştuysa False.
    """
    global _GAMES_CACHE
    try:
        games.sort(key=lambda g: g.name.lower())
        data = [asdict(g) for g in games]
        create_file_backup(GAMES_FILE)
        safe_json_save(GAMES_FILE, data)
        _GAMES_CACHE = games
        logger.info(f"Oyun kutuphanesi kaydedildi ({len(games)} oyun).")
        return True
    except (OSError, TypeError, ValueError) as e:
        logger.error(f"Oyun kutuphanesi kaydedilemedi: {e}")
        print(f"[HATA] Oyun kütüphanesi kaydedilemedi: {e}")
        return False

