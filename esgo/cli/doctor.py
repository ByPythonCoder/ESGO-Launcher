import json
import os
import shutil

from esgo.core import logger
from esgo.core.config import CONFIG_DIR, CONFIG_FILE, load_config
from esgo.core.library import GAMES_FILE, load_games
from esgo.core.tool_manager import get_tool_path
from esgo.runners.proton_finder import get_installed_protons


def _status(ok: bool, label: str, detail: str = ""):
    mark = "OK" if ok else "UYARI"
    line = f"[{mark}] {label}"
    if detail:
        line += f": {detail}"
    print(line)


def _check_json_file(label: str, path: str, expected_type: type):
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


def _check_tool(tool_name: str, required: bool = True):
    path = get_tool_path(tool_name)
    if path:
        _status(True, tool_name, path)
        return True

    level = "gerekli" if required else "opsiyonel"
    _status(False, tool_name, f"{level} araç bulunamadı")
    return False


def _check_optional_system_tool(tool_name: str, description: str):
    path = shutil.which(tool_name)
    if path:
        _status(True, f"{tool_name} ({description})", path)
        return True

    _status(False, f"{tool_name} ({description})", "opsiyonel araç bulunamadı")
    return False


def _check_configured_proton(config):
    proton_path = (config.proton_path or "").strip(" \n\r\t\"'")
    if not proton_path:
        _status(False, "Varsayılan Proton/Wine", "ayar seçilmemiş")
        return False

    if os.path.isdir(proton_path):
        candidates = [
            os.path.join(proton_path, "proton"),
            os.path.join(proton_path, "wine"),
            os.path.join(proton_path, "files", "bin", "wine"),
            os.path.join(proton_path, "bin", "wine"),
        ]
        executable = next((p for p in candidates if os.path.isfile(p) and os.access(p, os.X_OK)), "")
    else:
        executable = proton_path if os.path.isfile(proton_path) and os.access(proton_path, os.X_OK) else ""

    if executable:
        _status(True, "Varsayılan Proton/Wine", executable)
        return True

    _status(False, "Varsayılan Proton/Wine", f"geçerli çalıştırılabilir bulunamadı ({proton_path})")
    return False


def _check_backups():
    backup_dir = os.path.join(CONFIG_DIR, "backups")
    if not os.path.isdir(backup_dir):
        _status(False, "Yedek dizini", f"henüz oluşturulmamış ({backup_dir})")
        return

    config_backups = [name for name in os.listdir(backup_dir) if name.startswith("config_")]
    game_backups = [name for name in os.listdir(backup_dir) if name.startswith("installed_games_")]
    _status(True, "Yedek dizini", backup_dir)
    _status(True, "Config yedekleri", str(len(config_backups)))
    _status(True, "Oyun kütüphanesi yedekleri", str(len(game_backups)))


def run_doctor():
    """ESGO kurulumunu ve sık kullanılan dış araçları hızlıca kontrol eder."""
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
