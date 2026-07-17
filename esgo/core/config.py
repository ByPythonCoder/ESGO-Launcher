import os
import sys
import json
from dataclasses import dataclass, asdict, fields
from esgo.core.i18n import set_language
from esgo.core.file_utils import create_file_backup, safe_json_save

# Verilerin saklanacağı ana dizin (Linux standartları için ~/.config/esgo)
CONFIG_DIR = os.path.expanduser("~/.config/esgo")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

# Loglar ve geçici dosyalar için ana dizin tespiti
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_config_cache: EsgoConfig | None = None

@dataclass
class EsgoConfig:
    proton_path: str = ""
    download_path: str = ""
    prefix_path: str = ""
    language: str = "tr"
    verbose_output: bool = True
    itch_api_key: str = ""

    def get_log_dir(self) -> str:
        """Log dizinini döndürür. İndirme yolu belirtilmişse içindeki .logs klasörüdür.
        PyInstaller binary'sinde BASE_DIR read-only olabilir, o zaman ~/.config/esgo/logs'e düşer."""
        if self.download_path:
            return os.path.join(self.download_path, ".logs")
        base_log = os.path.join(BASE_DIR, ".logs")
        try:
            os.makedirs(base_log, exist_ok=True)
            test_file = os.path.join(base_log, ".write_test")
            with open(test_file, "w") as f:
                f.write("")
            os.remove(test_file)
            return base_log
        except (OSError, IOError):
            fallback = os.path.join(os.path.expanduser("~/.config/esgo"), "logs")
            return fallback

def load_config() -> EsgoConfig:
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("Config kök verisi JSON nesnesi olmalı.")
            known_fields = {field.name for field in fields(EsgoConfig)}
            filtered = {k: v for k, v in data.items() if k in known_fields}
            config = EsgoConfig(**filtered)
            set_language(config.language)
            _config_cache = config
            return config
        except json.JSONDecodeError as e:
            print(f"[UYARI] Config dosyası bozuk JSON içeriyor: {e}. Varsayılanlar yükleniyor.")
        except Exception as e:
            print(f"[UYARI] Config dosyası okunamadı: {e}. Varsayılanlar yükleniyor.")
    _config_cache = EsgoConfig()
    return _config_cache

def save_config(config: EsgoConfig):
    global _config_cache
    try:
        create_file_backup(CONFIG_FILE)
        safe_json_save(CONFIG_FILE, asdict(config))
        _config_cache = config
        print(f"[BİLGİ] Ayarlar başarıyla kaydedildi: {CONFIG_FILE}")
    except Exception as e:
        print(f"[HATA] Ayarlar kaydedilemedi: {e}")
