# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Güvenli Dosya ve Dizin Yardımcı Modülü.

Atomik JSON kaydetme, zaman damgalı dosya yedekleme, tehlikeli sistem dizinlerini
koruma ve güvenli özyinelemeli dizin silme işlemlerini içerir.
"""

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Optional

from esgo.core import logger

_DANGEROUS_DELETE_TARGETS: frozenset[str] = frozenset({
    str((Path.home()).resolve()),
    str((Path.home() / ".config").resolve()),
    str((Path.home() / ".local").resolve()),
    str((Path.home() / ".steam").resolve()),
    str(Path("/").resolve()),
    str(Path("/bin").resolve()),
    str(Path("/boot").resolve()),
    str(Path("/dev").resolve()),
    str(Path("/etc").resolve()),
    str(Path("/home").resolve()),
    str(Path("/opt").resolve()),
    str(Path("/proc").resolve()),
    str(Path("/root").resolve()),
    str(Path("/run").resolve()),
    str(Path("/sbin").resolve()),
    str(Path("/sys").resolve()),
    str(Path("/tmp").resolve()),
    str(Path("/usr").resolve()),
    str(Path("/var").resolve()),
})


def safe_json_save(file_path: str, data: object, indent: int = 4) -> None:
    """
    Veriyi JSON formatında atomik olarak diske kaydeder.

    Önce hedef dizinde geçici bir dosyaya (`.tmp_*.json`) yazar ve diske senkronize eder (`fsync`).
    Ardından işletim sistemi düzeyinde atomik `os.replace` ile asıl dosyanın üzerine yazar.
    Bu yöntem elektrik kesintisi veya ani çökme anında JSON dosyasının bozulmasını önler.

    Args:
        file_path (str): Kaydedilecek hedef JSON dosyasının yolu.
        data (object): JSON serileştirilebilir Python veri yapısı (dict, list vb.).
        indent (int, optional): JSON girinti boyutu. Varsayılan: 4.

    Raises:
        OSError: Dosya oluşturma veya yazma sırasında işletim sistemi hatası oluşursa.
        TypeError: Verilen nesne JSON olarak serileştirilemezse.
    """
    dir_name = str(Path(file_path).parent) if str(Path(file_path).parent) != "" else "."
    if dir_name:
        Path(dir_name).mkdir(parents=True, exist_ok=True)

    fd, temp_path = tempfile.mkstemp(dir=dir_name, prefix=".tmp_", suffix=".json")
    try:
        file_mode = os.stat(file_path).st_mode & 0o777 if os.path.exists(file_path) else 0o600
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())

        os.chmod(temp_path, file_mode)
        os.replace(temp_path, file_path)
    except (OSError, TypeError, ValueError) as e:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError as remove_err:
                logger.warning(f"Gecici dosya temizlenemedi ({temp_path}): {remove_err}")
        logger.error(f"Atomik JSON yazma hatasi ({file_path}): {e}")
        raise


def create_file_backup(file_path: str, backup_root: Optional[str] = None, keep: int = 10) -> str:
    """
    Mevcut bir dosyanın zaman damgalı yedeğini oluşturur ve eski yedekleri sınırlar.

    Args:
        file_path (str): Yedeği alınacak dosyanın tam yolu.
        backup_root (Optional[str], optional): Yedeklerin saklanacağı özel dizin. Belirtilmezse dosyanın yanındaki 'backups/' kullanılır.
        keep (int, optional): Saklanacak maksimum yedek sayısı. Varsayılan: 10.

    Returns:
        str: Oluşturulan yedek dosyasının yolu. Dosya yoksa boş string döner.
    """
    if not file_path or not os.path.isfile(file_path):
        return ""

    source_dir = str(Path(file_path).parent) if str(Path(file_path).parent) != "" else "."
    backup_dir = backup_root or str(Path(source_dir) / "backups")
    Path(backup_dir).mkdir(parents=True, exist_ok=True)

    base_name = Path(file_path).name
    stem, ext = os.path.splitext(base_name)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    backup_name = f"{stem}_{timestamp}_{time.time_ns() % 1_000_000_000:09d}{ext or '.bak'}"
    backup_path = str(Path(backup_dir) / backup_name)

    shutil.copy2(file_path, backup_path)

    if keep > 0:
        backups = [
            str(Path(backup_dir) / name)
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
    """
    Bir dizin yolunun güvenle silinip silinemeyeceğini doğrular.

    Kök dizin (`/`), `/home`, `/etc`, `/usr`, `~/.config` gibi kritik sistem ve kullanıcı
    dizinlerinin yanlışlıkla silinmesini engeller. Sembolik linkler ve 6 karakterden kısa yollar reddedilir.

    Args:
        path (str): Kontrol edilecek dizin yolu.

    Returns:
        tuple[bool, str]: (Silme güvenli mi?, Hata açıklaması veya güvenli gerçek yol).
    """
    if not path or not str(path).strip():
        return False, "Boş yol silinemez."

    expanded = str(Path(str(path).strip()).expanduser())
    real_path = str(Path(expanded).resolve()) if Path(expanded).exists() else str(Path(expanded).absolute())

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
    """
    Belirtilen dizini güvenlik doğrulamalarından geçirerek özyinelemeli olarak siler.

    Args:
        path (str): Silinecek dizinin yolu.

    Returns:
        bool: Silme işlemi başarıyla tamamlandıysa True, güvenlik engeline takıldıysa veya başarısızsa False.
    """
    ok, result = validate_safe_delete_path(path)
    if not ok:
        logger.warning(f"Güvenli silme engellendi: {result}")
        print(f"[UYARI] Silme işlemi engellendi: {result}")
        return False

    try:
        shutil.rmtree(result)
        return True
    except OSError as e:
        logger.error(f"Dizin silinemedi ({result}): {e}")
        return False

