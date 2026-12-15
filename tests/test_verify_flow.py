# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Verify görev iade ve ön plan bekleme testleri."""

import esgo.core.download_manager as dm_mod
from esgo.core.download_manager import DownloadManager
from esgo.platforms.epic import EpicPlatform


def test_verify_game_returns_task(monkeypatch, tmp_path) -> None:
    """verify_game kuyruk görevini döndürmelidir (tek seferlik CLI bekleyebilsin).

    Gerçek legendary ikilisine bağımlılık olmasın diye bin yolu ve
    `add_download` sahteyle değiştirilir (CI'da araç kurulu değildir).
    """
    from types import SimpleNamespace

    try:
        monkeypatch.setattr(dm_mod, "DOWNLOADS_FILE", str(tmp_path / "downloads.json"))
        DownloadManager._instance = None
        plat = EpicPlatform.__new__(EpicPlatform)
        plat.bin_path = "/fake/legendary"
        captured: dict = {}
        fake_task = SimpleNamespace(status="Tamamlandı")

        def fake_add_download(self, name=None, source=None, cmd=None, **kwargs):
            captured.update(name=name, source=source, cmd=cmd, kwargs=kwargs)
            return fake_task

        monkeypatch.setattr(DownloadManager, "add_download", fake_add_download)
        task = plat.verify_game("NoSuchApp_xyz")
        assert task is fake_task
        assert captured["cmd"] == ["/fake/legendary", "verify", "NoSuchApp_xyz", "-y"]
        assert "pre_start" in captured["kwargs"] and "pre_stop" in captured["kwargs"]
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
