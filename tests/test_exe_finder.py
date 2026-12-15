# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Windows EXE seçici sıralama testleri (Painkiller vakası)."""

from pathlib import Path

from esgo.platforms.gog import GogPlatform


def _touch(path: Path) -> None:
    """Boş dosya oluşturur."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def test_picks_shallow_game_exe_over_deep_tool(tmp_path) -> None:
    """Araç dizinindeki exe yerine sığdaki oyun exesi seçilmelidir."""
    root: Path = tmp_path / "Painkiller_Black_Edition"
    _touch(root / "Painkiller Black" / "Exporters" / "tool" / "ase2mpk.exe")
    _touch(root / "Painkiller Black" / "Bin" / "Painkiller.exe")
    _touch(root / "Painkiller Black" / "Bin" / "Editor" / "PainEditor.exe")
    found: str = GogPlatform()._find_windows_exe(str(root))
    assert found.endswith(str(Path("Painkiller Black") / "Bin" / "Painkiller.exe"))


def test_name_match_wins_over_shallow(tmp_path) -> None:
    """Klasör adıyla eşleşen exe derinde bile olsa önceliklidir."""
    root = tmp_path / "MyGame"
    _touch(root / "tool.exe")
    _touch(root / "sub" / "deep" / "mygame.exe")
    found = GogPlatform()._find_windows_exe(str(root))
    assert found.endswith(str(Path("sub") / "deep" / "mygame.exe"))


def test_ignores_installers_and_config_tools(tmp_path) -> None:
    """Kurulumcu/yapılandırma exeleri atlanmalıdır."""
    root = tmp_path / "Game"
    _touch(root / "setup.exe")
    _touch(root / "updater.exe")
    _touch(root / "Game.exe")
    found = GogPlatform()._find_windows_exe(str(root))
    assert found.endswith("Game.exe")


def test_empty_when_no_exe(tmp_path) -> None:
    """Exe yoksa ve dizin geçersizse boş dönmelidir."""
    _touch(tmp_path / "Game" / "readme.txt")
    assert GogPlatform()._find_windows_exe(str(tmp_path / "Game")) == ""
    assert GogPlatform()._find_windows_exe(str(tmp_path / "Yok")) == ""
