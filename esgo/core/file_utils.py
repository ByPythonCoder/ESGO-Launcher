import os
import json
import shutil
import tempfile
import time
from typing import Any
from esgo.core import logger

_DANGEROUS_DELETE_TARGETS = frozenset({
    os.path.realpath(os.path.expanduser("~")),
    os.path.realpath(os.path.expanduser("~/.config")),
    os.path.realpath(os.path.expanduser("~/.local")),
    os.path.realpath(os.path.expanduser("~/.steam")),
    os.path.realpath("/"),
    os.path.realpath("/bin"),
    os.path.realpath("/boot"),
    os.path.realpath("/dev"),
    os.path.realpath("/etc"),
    os.path.realpath("/home"),
    os.path.realpath("/opt"),
    os.path.realpath("/proc"),
    os.path.realpath("/root"),
    os.path.realpath("/run"),
    os.path.realpath("/sbin"),
    os.path.realpath("/sys"),
    os.path.realpath("/tmp"),
    os.path.realpath("/usr"),
    os.path.realpath("/var"),
})


def safe_json_save(file_path: str, data: Any, indent: int = 4):
    """
    Veriyi JSON formatında atomik olarak kaydeder.
    Önce geçici bir dosyaya yazar, başarılı olursa asıl dosyanın üzerine taşır.
    Bu sayede elektrik kesintisi veya çökme anında dosya bozulması önlenir.
    """
    dir_name = os.path.dirname(file_path) or "."
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)

    # Geçici dosya oluştur (hedef dizinde olması os.replace için önemli)
    fd, temp_path = tempfile.mkstemp(dir=dir_name, prefix=".tmp_", suffix=".json")
    try:
        file_mode = os.stat(file_path).st_mode & 0o777 if os.path.exists(file_path) else 0o600
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        
        # Atomik olarak yer değiştir
        os.chmod(temp_path, file_mode)
        os.replace(temp_path, file_path)
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        logger.error(f"Atomik yazma hatasi ({file_path}): {e}")
        raise


def create_file_backup(file_path: str, backup_root: str | None = None, keep: int = 10) -> str:
    """
    Var olan bir dosyanın zaman damgalı yedeğini oluşturur.
    Dosya yoksa sessizce boş string döndürür.
    """
    if not file_path or not os.path.isfile(file_path):
        return ""

    source_dir = os.path.dirname(file_path) or "."
    backup_dir = backup_root or os.path.join(source_dir, "backups")
    os.makedirs(backup_dir, exist_ok=True)

    base_name = os.path.basename(file_path)
    stem, ext = os.path.splitext(base_name)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    backup_name = f"{stem}_{timestamp}_{time.time_ns() % 1_000_000_000:09d}{ext or '.bak'}"
    backup_path = os.path.join(backup_dir, backup_name)

    shutil.copy2(file_path, backup_path)

    if keep > 0:
        backups = [
            os.path.join(backup_dir, name)
            for name in os.listdir(backup_dir)
            if name.startswith(f"{stem}_") and name.endswith(ext or ".bak")
        ]
        backups.sort(key=os.path.getmtime, reverse=True)
        for old_backup in backups[keep:]:
            try:
                os.remove(old_backup)
            except OSError as e:
                logger.warning(f"Eski yedek silinemedi ({old_backup}): {e}")

    logger.info(f"Yedek olusturuldu: {backup_path}")
    return backup_path


def validate_safe_delete_path(path: str) -> tuple[bool, str]:
    """Kaza ile geniş/sistem dizinlerini silmeyi engelleyen ortak kontrol."""
    if not path or not str(path).strip():
        return False, "Boş yol silinemez."

    expanded = os.path.expanduser(str(path).strip())
    real_path = os.path.realpath(expanded)

    if real_path in _DANGEROUS_DELETE_TARGETS:
        return False, f"Kritik dizin silinemez: {real_path}"
    if len(real_path) < 6:
        return False, f"Şüpheli kısa yol silinemez: {real_path}"
    if os.path.islink(expanded):
        return False, f"Sembolik link silinemez: {expanded}"
    if not os.path.exists(expanded):
        return False, f"Yol bulunamadı: {expanded}"
    if not os.path.isdir(expanded):
        return False, f"Sadece klasör silinebilir: {expanded}"

    return True, real_path


def safe_rmtree(path: str) -> bool:
    ok, result = validate_safe_delete_path(path)
    if not ok:
        logger.warning(f"Güvenli silme engellendi: {result}")
        print(f"[UYARI] Silme işlemi engellendi: {result}")
        return False

    shutil.rmtree(result)
    return True
