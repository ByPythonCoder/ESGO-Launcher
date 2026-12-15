# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Toplu wine/proton eşleştirme testleri."""

import os

from esgo.core.process_tracker import find_wine_pids, is_wine_related


def test_name_matches() -> None:
    """Bilinen wine adları eşleşmelidir."""
    assert is_wine_related("wine64", []) is True
    assert is_wine_related("wineserver", []) is True
    assert is_wine_related("winedevice.exe", []) is True
    assert is_wine_related("umu-run", []) is True
    assert is_wine_related("esgo", []) is False
    assert is_wine_related("", []) is False


def test_interpreter_prefix_matches() -> None:
    """python ile koşulan proton betikleri eşleşmelidir."""
    assert is_wine_related("python3", ["python3", "/x/proton", "run", "game.exe"]) is True
    assert is_wine_related("python3", ["/home/u/.local/share/esgo/bin/legendary", "install", "App"]) is False


def test_arg_substring_does_not_match() -> None:
    """Argümandaki 'wine' geçişi eşleşmemelidir."""
    assert is_wine_related("nvim", ["nvim", "winecfg.txt"]) is False
    assert is_wine_related("grep", ["grep", "-i", "wine"]) is False


def test_find_excludes_self() -> None:
    """Tarama çağıranı hariç tutmalı ve küme dönmelidir."""
    found = find_wine_pids()
    assert isinstance(found, set)
    assert os.getpid() not in found
