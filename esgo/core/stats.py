import os
import json
import datetime
from esgo.core import logger
from esgo.core.file_utils import safe_json_save

# İstatistik dosyası her zaman kullanıcı konfig dizinine yazılır.
# BASE_DIR'e bağlı olmak binary kurulumlarında ve read-only dizinlerde sorun çıkarıyordu.
_STATS_FILE = os.path.expanduser("~/.config/esgo/stats.json")

def get_stats_file() -> str:
    return _STATS_FILE

class StatsTracker:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.stats_file = get_stats_file()
            cls._instance.data = cls._instance._load()
        return cls._instance

    def _load(self):
        if os.path.exists(self.stats_file):
            try:
                with open(self.stats_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Istatistik dosyasi okunamadi, sifirlaniyor: {e}")
        return {"games": {}}

    def _save(self):
        try:
            safe_json_save(self.stats_file, self.data)
        except Exception as e:
            logger.error(f"Istatistik kaydedilemedi: {e}")

    def record_session(self, name: str, start: datetime.datetime, end: datetime.datetime):
        duration = int((end - start).total_seconds())
        if duration < 10: 
            return # Yanlış tıklama veya hemen kapanmaları sayma

        games = self.data.setdefault("games", {})
        g = games.setdefault(name, {
            "total_seconds": 0, "launch_count": 0, "last_played": None, "sessions": []
        })

        g["total_seconds"] += duration
        g["launch_count"] += 1
        g["last_played"] = end.isoformat()
        
        g["sessions"].append({
            "start": start.isoformat(),
            "end": end.isoformat(),
            "duration": duration
        })
        
        if len(g["sessions"]) > 30:
            g["sessions"] = g["sessions"][-30:]
            
        self._save()

    def get_all(self):
        res = []
        for name, d in self.data.get("games", {}).items():
            res.append({"name": name, **d})
        return sorted(res, key=lambda x: x.get("total_seconds", 0), reverse=True)
