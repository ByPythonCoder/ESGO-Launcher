import os
import json
from esgo.core import logger
from esgo.core.file_utils import safe_json_save

_PRESETS_FILE = os.path.expanduser("~/.config/esgo/presets.json")


def get_presets_file() -> str:
    return _PRESETS_FILE


class PresetsManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.preset_file = get_presets_file()
            cls._instance.data = cls._instance._load()
        return cls._instance

    def _load(self) -> dict:
        if os.path.exists(self.preset_file):
            try:
                with open(self.preset_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError as e:
                logger.warning(f"Presets dosyasi bozuk JSON iceriyor, sifirlaniyor: {e}")
            except Exception as e:
                logger.warning(f"Presets dosyasi okunamadi: {e}")
        return {"presets": {}}

    def _save(self):
        """Presets'i atomik olarak kaydeder (veri bütünlüğü için)."""
        try:
            safe_json_save(self.preset_file, self.data)
        except Exception as e:
            logger.error(f"Presets kaydedilemedi: {e}")

    def get_all(self) -> dict:
        return self.data.get("presets", {})

    def add_preset(self, name: str, env_vars: str = "", winetricks: str = "", arguments: str = ""):
        self.data.setdefault("presets", {})[name] = {
            "env_vars": env_vars,
            "winetricks": winetricks,
            "arguments": arguments,
        }
        self._save()

    def delete_preset(self, name: str) -> bool:
        if name in self.data.get("presets", {}):
            del self.data["presets"][name]
            self._save()
            return True
        return False
