# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Verify görev iade ve ön plan bekleme testleri."""

import time

import esgo.core.download_manager as dm_mod
from esgo.core.download_manager import DownloadManager
from esgo.platforms.epic import EpicPlatform


def test_verify_game_returns_task(monkeypatch, tmp_path) -> None:
    """verify_game kuyruk görevini döndürmelidir (tek seferlik CLI bekleyebilsin)."""
    try:
        monkeypatch.setattr(dm_mod, "DOWNLOADS_FILE", str(tmp_path / "downloads.json"))
        DownloadManager._instance = None
        task = EpicPlatform().verify_game("NoSuchApp_xyz")
        assert task is not None
        end: float = time.time() + 60.0
        while task.status in ("Başlatılıyor", "İndiriliyor") and time.time() < end:
            time.sleep(0.5)
        assert task.status not in ("Başlatılıyor", "İndiriliyor")
    finally:
        DownloadManager._instance = None


def test_wait_download_task_returns_fast() -> None:
    """Bitmiş görevde bekleme anında dönmelidir."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from esgo_cli import _wait_download_task

    from esgo.core.download_manager import DownloadTask

    task = DownloadTask(name="X", source="Test", cmd=["true"])
    task.status = "Tamamlandı"
    _wait_download_task(task)
