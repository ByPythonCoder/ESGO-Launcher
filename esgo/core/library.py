import os
import json
import sys
from dataclasses import asdict, fields
from esgo.models.game_model import GameEntry

# Verilerin saklanacağı ana dizin (merkezi konum)
CONFIG_DIR = os.path.expanduser("~/.config/esgo")
GAMES_FILE = os.path.join(CONFIG_DIR, "installed_games.json")

# GameEntry alanlarını modül düzeyinde önbellekle (her load_games çağrısında hesaplamayı önler)
_GAME_ENTRY_FIELDS = frozenset(f.name for f in fields(GameEntry))

from esgo.core.file_utils import create_file_backup, safe_json_save

_GAMES_CACHE: list[GameEntry] | None = None

def load_games() -> list[GameEntry]:
    global _GAMES_CACHE
    if _GAMES_CACHE is not None:
        return _GAMES_CACHE

    games = []
    if os.path.exists(GAMES_FILE):
        try:
            with open(GAMES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if not isinstance(data, list):
                    raise ValueError("Oyun kütüphanesi JSON listesi olmalı.")
                for item in data:
                    if not isinstance(item, dict):
                        print("[UYARI] Geçersiz oyun kaydı atlandı.")
                        continue
                    filtered = {k: v for k, v in item.items() if k in _GAME_ENTRY_FIELDS}
                    games.append(GameEntry(**filtered))
        except json.JSONDecodeError as e:
            print(f"[UYARI] Oyun kütüphanesi bozuk JSON içeriyor, onarım deneniyor: {e}")
        except Exception as e:
            print(f"[UYARI] Oyun kütüphanesi okunamadı: {e}")
    
    games.sort(key=lambda g: g.name.lower())
    _GAMES_CACHE = games
    return games

def save_games(games: list[GameEntry]):
    global _GAMES_CACHE
    try:
        games.sort(key=lambda g: g.name.lower())
        data = [asdict(g) for g in games]
        create_file_backup(GAMES_FILE)
        safe_json_save(GAMES_FILE, data)
        _GAMES_CACHE = games
    except Exception as e:
        print(f"[HATA] Oyun kütüphanesi kaydedilemedi: {e}")
