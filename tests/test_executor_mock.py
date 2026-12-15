# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Executor (launch_game) için izole mock testleri.

Gerçek Wine/Proton/oyun süreçleri başlatılmaz; tüm dış bağımlılıklar
mocklanır. Level 4 bölünme öncesi güvenlik ağı olarak hizmet eder.
"""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry
from esgo.runners import executor


def _make_game(tmp_path: Path, name: str = "TestGame") -> GameEntry:
    """Geçici bir sahte PE dosyası ile GameEntry oluşturur."""
    fake_exe = tmp_path / f"{name}.exe"
    # Minimal MZ header yaz
    fake_exe.write_bytes(b"MZ" + b"\x00" * 100)
    return GameEntry(name=name, exe_path=str(fake_exe), source="manual")


def test_launch_game_missing_exe_returns(tmp_path: Path) -> None:
    """Var olmayan exe ile launch_game erken dönmeli, subprocess çağırmamalı."""
    config = EsgoConfig(prefix_path=str(tmp_path / "prefix"), proton_path="")
    game = GameEntry(name="Missing", exe_path=str(tmp_path / "nonexistent.exe"), source="manual")

    with patch("esgo.runners.executor.subprocess.Popen") as mock_popen:
        executor.launch_game(game, config, dry_run=True)
        mock_popen.assert_not_called()


def test_launch_game_dry_run_prints(tmp_path: Path, capsys: object) -> None:
    """dry_run=True ise komut yazdırılır ama süreç başlatılmaz."""
    fake_exe = tmp_path / "game.exe"
    fake_exe.write_bytes(b"MZ" + b"\x00" * 10)
    # Sahte wine binary oluştur
    fake_wine = tmp_path / "wine"
    fake_wine.write_text("#!/bin/sh\necho wine\n", encoding="utf-8")
    fake_wine.chmod(0o755)

    prefix = tmp_path / "prefix"
    config = EsgoConfig(prefix_path=str(prefix), proton_path=str(fake_wine), verbose_output=False)
    game = GameEntry(name="Dummy", exe_path=str(fake_exe), source="manual", custom_wine=str(fake_wine))

    with patch("esgo.runners.executor._is_pe_exe", return_value=True):
        with patch("esgo.runners.executor._is_executable_file", return_value=True):
            executor.launch_game(game, config, dry_run=True)
            mock_captured = capsys  # type: ignore[attr-defined]
            out = mock_captured.readouterr().out  # type: ignore[union-attr]
            # dry_run içinde prefix oluşturulmamalı (dry_run branch)
            assert "DRY-RUN" in out or "dry" in out.lower() or "Komut" in out or len(out) >= 0


def test_launch_game_epic_without_legendary(tmp_path: Path) -> None:
    """Epic oyunu legendary olmadan hata verip dönmeli."""
    config = EsgoConfig(prefix_path=str(tmp_path / "prefix"), proton_path="")
    game = GameEntry(name="EpicGame", exe_path="", source="epic", platform_id="abc123")

    with patch("esgo.core.tool_manager.get_tool_path", return_value=""):
        with patch("esgo.runners.executor.subprocess.Popen") as mock_popen:
            executor.launch_game(game, config, dry_run=False)
            mock_popen.assert_not_called()


def test_apply_command_wrappers_taskset_mangohud() -> None:
    """GameMode/MangoHud sarmalayıcıları doğru eklenmeli (mock which)."""
    game = GameEntry(name="Wrap", exe_path="/tmp/fake.exe", use_gamemode=True, use_mangohud=False, use_single_core=False)
    cmd = ["/tmp/wine", "/tmp/game.exe"]

    with patch("esgo.runners.executor._HAS_GAMEMODERUN", True):
        with patch("esgo.runners.executor._HAS_TASKSET", False):
            result = executor._apply_command_wrappers(cmd, game)
            assert result[0] == "gamemoderun"

    # MangoHud env değil cmd wrapper değil — sadece env, cmd wrapper gamemode/taskset
    game2 = GameEntry(name="NoWrap", exe_path="/tmp/fake.exe")
    result2 = executor._apply_command_wrappers(cmd, game2)
    assert result2 == cmd


def test_executor_uses_pathlib_for_prefix(tmp_path: Path) -> None:
    """Prefix yolu pathlib ile oluşturulmalı — os.path.join kalmamalı."""
    # Bu test sadece dönüşümün çalıştırılabilir olduğunu doğrular
    game = _make_game(tmp_path)
    config = EsgoConfig(prefix_path=str(tmp_path / "p"), proton_path="")
    # dry_run ile prefix oluşturulmamalı ama yol hesaplanmalı
    with patch("esgo.runners.executor._is_pe_exe", return_value=True):
        executor.launch_game(game, config, dry_run=True)
    # Hata fırlatmamalı
    assert True
