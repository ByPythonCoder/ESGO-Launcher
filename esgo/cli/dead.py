# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Sistem Sıfırlama ve Tam Temizlik Modülü (`dead`).

ESGO Launcher yapılandırma dizini (`~/.config/esgo`), indirilen ikili araçlar (`~/.local/share/esgo/bin`),
log dosyaları ve masaüstü kısayollarını (`.desktop`) güvenli onay mekanizmasıyla temizler.
"""

import glob
import os
import shutil
from pathlib import Path
from typing import List

from esgo.core import logger
from esgo.core.config import CONFIG_DIR, load_config
from esgo.core.tool_manager import USER_BIN_DIR as TOOLS_DIR


def _size_label(path: str) -> str:
    """
    Belirtilen dosya veya klasörün toplam disk boyutunu insan tarafından okunabilir biçimde döndürür.

    Args:
        path (str): Boyutu hesaplanacak dosya veya dizin yolu.

    Returns:
        str: Boyut etiketi (örn: '12.4 MB', '450 KB', 'B').
    """
    try:
        total = 0
        if os.path.isfile(path):
            total = os.path.getsize(path)
        elif os.path.isdir(path):
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = str(Path(dirpath) / f)
                    try:
                        total += os.path.getsize(fp)
                    except OSError as e:
                        logger.debug(f"Boyut okunamadi ({fp}): {e}")
        if total < 1024:
            return f"{total} B"
        elif total < 1024**2:
            return f"{total/1024:.1f} KB"
        else:
            return f"{total/1024**2:.1f} MB"
    except OSError as e:
        logger.debug(f"Boyut hesaplama hatasi ({path}): {e}")
        return "?"


def _collect_targets(include_games: bool = False) -> dict[str, object]:
    """
    Sıfırlama işleminde silinecek hedef yolları toplar.

    Args:
        include_games (bool, optional): Oyun indirme ve prefix klasörlerinin dahil edilip edilmeyeceği.

    Returns:
        dict[str, object]: Hedef açıklaması -> Yol eşlemesi (str veya list[str] değerleri).
    """
    targets: dict[str, object] = {}
    config = load_config()

    esgo_config_dir = CONFIG_DIR
    if os.path.isdir(esgo_config_dir):
        targets["ESGO ayar/yapilandirma dizini"] = esgo_config_dir

    tools = TOOLS_DIR
    if os.path.isdir(tools):
        targets["Indirilen araclar (legendary, nile vb.)"] = tools

    log_dirs = set()
    if config.download_path:
        lp = str(Path(config.download_path) / ".logs")
        if os.path.isdir(lp):
            log_dirs.add(lp)
    base_log = str(Path(__file__).resolve().parents[1] / ".logs")
    if os.path.isdir(base_log):
        log_dirs.add(os.path.abspath(base_log))
    fallback_log = str(Path.home() / ".config" / "esgo" / "logs")
    if os.path.isdir(fallback_log):
        log_dirs.add(os.path.abspath(fallback_log))
    for ld in sorted(log_dirs):
        targets[f"Log klasoru ({Path(ld).name})"] = ld

    shortcuts = glob.glob(str(Path.home() / ".local" / "share" / "applications" / "esgo_*.desktop"))
    if shortcuts:
        targets["Masaustu kisayollari"] = os.path.commonpath(shortcuts) if len(shortcuts) > 1 else shortcuts[0]  # pathlib ile uyumlu, ortak atayı korur
        targets["_shortcuts_list"] = shortcuts

    if include_games:
        if config.download_path and os.path.isdir(config.download_path):
            targets["Oyun indirme klasoru"] = config.download_path
        if config.prefix_path and os.path.isdir(config.prefix_path):
            targets["Oyun prefix klasoru"] = config.prefix_path

    return targets


def _delete_item(label: str, path: str, dry_run: bool = False) -> bool:
    """
    Belirtilen hedef dosya veya klasörü siler.

    Args:
        label (str): Hedefin kullanıcı dostu adı.
        path (str): Silinecek mutlak yol.
        dry_run (bool, optional): Önizleme modu.

    Returns:
        bool: Silme başarılıysa True, aksi halde False.
    """
    if not os.path.exists(path):
        return False
    if dry_run:
        return True
    try:
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path)
        elif os.path.isdir(path):
            shutil.rmtree(path)
        logger.info(f"Silindi: {label} ({path})")
        return True
    except OSError as e:
        logger.error(f"Silinemedi: {label} ({path}): {e}")
        print(f"[HATA] Silinemedi: {label}\n  {e}")
        return False


def run_dead(force: bool = False, include_games: bool = False) -> None:
    """
    ESGO Launcher temizlik ve sıfırlama sürecini başlatır.

    Args:
        force (bool, optional): Onay sormadan zorla temizleme bayrağı.
        include_games (bool, optional): Oyun kütüphanesini ve prefix'leri de silme bayrağı.
    """
    logger.warning("ESGO temizlik (dead) baslatildi.")

    print("\n" + "=" * 60)
    print("  !!  ESGO TAMAMEN TEMIZLENECEK  !!")
    print("=" * 60)
    print()
    print("Asagidakiler silinecek:")

    targets = _collect_targets(include_games=include_games)
    items = [(k, v) for k, v in targets.items() if not k.startswith("_")]
    for label, path in items:
        print(f"  {_size_label(path):>8}  {label}")
        print(f"              {path}")

    extra: List[str] = targets.get("_shortcuts_list", [])
    if extra:
        print(f"              ({len(extra)} dosya)")

    if not items:
        print("  (Temizlenecek bir sey bulunamadi.)")
        print()
        return

    print()
    if not force:
        ans = input("Tum ESGO verileri silinsin mi? (e/H): ").strip().lower()
        if ans != "e":
            print("[IPTAL] Temizlik iptal edildi.")
            return

    print("\nTemizleniyor...")
    for label, path in items:
        if isinstance(path, str):
            _delete_item(label, path)
    for sp in extra:
        try:
            os.remove(sp)
        except OSError as e:
            logger.debug(f"Kısayol silinemedi ({sp}): {e}")

    print("\n[BAŞARILI] ESGO verileri temizlendi.")
    print("  Yeniden baslamak icin: python3 esgo_cli.py")
    logger.info("ESGO temizlik tamamlandi.")

