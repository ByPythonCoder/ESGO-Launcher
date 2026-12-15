# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Dosya yardımcıları için izole birim testleri.

Tüm testler `tmp_path` üzerinde çalışır; gerçek kullanıcı dizinleri veya
sistem yolları değiştirilmez. Harici süreç ve ağ bağımlılığı yoktur.
"""

import json
import os
from pathlib import Path

import pytest

from esgo.core.file_utils import create_file_backup, safe_json_save, safe_rmtree, validate_safe_delete_path


def test_safe_json_save_atomic(tmp_path: Path) -> None:
    """safe_json_save atomik yazma ve fsync sonrası dosyayı doğru oluşturur."""
    target = tmp_path / "config.json"
    data: dict[str, object] = {"a": 1, "b": ["x", "y"]}

    safe_json_save(str(target), data)

    assert target.exists()
    loaded: dict[str, object] = json.loads(target.read_text(encoding="utf-8"))
    assert loaded == data
    # Geçici dosya kalmamalı
    assert not list(tmp_path.glob(".tmp_*.json"))


def test_safe_json_save_overwrite_preserves_atomicity(tmp_path: Path) -> None:
    """Mevcut dosya üzerine yazma atomik kalmalı ve içerik güncellenmeli."""
    target = tmp_path / "data.json"
    safe_json_save(str(target), {"v": 1})
    safe_json_save(str(target), {"v": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"v": 2}


def test_create_file_backup_and_rotation(tmp_path: Path) -> None:
    """Yedek oluşturma ve keep sınırına göre rotasyon."""
    src = tmp_path / "installed_games.json"
    src.write_text('{"games":[]}', encoding="utf-8")
    backup_root = str(tmp_path / "backups")

    first = create_file_backup(str(src), backup_root=backup_root, keep=2)
    assert first and Path(first).exists()

    # İkinci ve üçüncü yedekle rotasyon tetikle
    src.write_text('{"games":[1]}', encoding="utf-8")
    create_file_backup(str(src), backup_root=backup_root, keep=2)
    src.write_text('{"games":[1,2]}', encoding="utf-8")
    create_file_backup(str(src), backup_root=backup_root, keep=2)

    backups = list(Path(backup_root).iterdir())
    assert len(backups) == 2


def test_validate_safe_delete_path_rejects_dangerous(tmp_path: Path) -> None:
    """Kritik dizinler reddedilmeli."""
    ok, msg = validate_safe_delete_path("/")
    assert not ok
    assert "Kritik" in msg or "silinemez" in msg


def test_safe_rmtree_isolated(tmp_path: Path) -> None:
    """safe_rmtree yalnızca tmp_path altındaki izinli dizinleri siler."""
    target = tmp_path / "to_delete"
    target.mkdir()
    (target / "file.txt").write_text("hi", encoding="utf-8")

    assert safe_rmtree(str(target)) is True
    assert not target.exists()

    # Tehlikeli yol denenirse engellenmeli
    assert safe_rmtree("/") is False
