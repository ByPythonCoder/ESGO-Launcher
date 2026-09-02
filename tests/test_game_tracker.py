# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Oyun süreci izleme (PID/SID) için izole testler.

Gerçek süreç başlatılmaz; psutil ve dosya sistemi mock/tmp_path ile izole edilir.
"""

import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import psutil  # type: ignore[import-untyped]
import pytest

from esgo.core import game_tracker


def test_write_and_read_pid_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """PID dosyası yazma ve listeleme tmp_path üzerinde izole çalışmalı."""
    active_dir = tmp_path / "active"
    monkeypatch.setattr(game_tracker, "ACTIVE_DIR", str(active_dir))

    # write_pid_file(name, safe_name, exe, prefix, sid)
    game_tracker.write_pid_file("Test Game", "test_game", "/tmp/fake.exe", "/tmp/prefix", 999)

    pid_files = list(active_dir.glob("*.pid.json"))
    assert len(pid_files) == 1
    data = json.loads(pid_files[0].read_text(encoding="utf-8"))
    assert data["sid"] == 999
    assert data["name"] == "Test Game"


def test_list_active_games_filters_dead_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """list_active_games orphan/alive bayraklarını doğru üretmeli (mock SID)."""
    active_dir = tmp_path / "active"
    monkeypatch.setattr(game_tracker, "ACTIVE_DIR", str(active_dir))
    active_dir.mkdir(parents=True, exist_ok=True)

    # İki kayıt: biri canlı SID, biri ölü SID
    (active_dir / "alive.pid.json").write_text(
        json.dumps({"pid": 111, "sid": 111, "exe": "/tmp/a.exe", "prefix": "/tmp/p", "name": "Alive", "launcher_pid": 1}),
        encoding="utf-8",
    )
    (active_dir / "dead.pid.json").write_text(
        json.dumps({"pid": 99999, "sid": 99999, "exe": "/tmp/b.exe", "prefix": "/tmp/p2", "name": "Dead", "launcher_pid": 999999}),
        encoding="utf-8",
    )

    def fake_sid_has_processes(sid: int) -> bool:
        return sid == 111

    with patch("esgo.core.game_tracker._sid_has_processes", side_effect=fake_sid_has_processes):
        with patch("esgo.core.game_tracker.psutil.pid_exists", return_value=True):
            games = game_tracker.list_active_games()
            alive_entry = next(g for g in games if g["name"] == "Alive")
            dead_entry = next(g for g in games if g["name"] == "Dead")
            assert alive_entry["alive"] is True
            assert dead_entry["alive"] is False


def test_sid_has_processes_handles_access_denied() -> None:
    """SID kontrolünde AccessDenied/OSError süreçleri atlanmalı."""
    mock_proc = MagicMock()
    mock_proc.pid = 123
    mock_proc.status.side_effect = psutil.AccessDenied(123)

    with patch("esgo.core.game_tracker.psutil.process_iter", return_value=[mock_proc]):
        assert game_tracker._sid_has_processes(123) is False
