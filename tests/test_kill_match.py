# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""esgo kill hedef eşleşme testleri (çıplak kill çökmesi)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esgo_cli import _match_kill_targets

ACTIVE = [
    {"name": "Celeste", "pid_file": "/home/u/.config/esgo/active/Celeste.pid.json"},
    {"name": "Painkiller Black Edition", "pid_file": "/home/u/.config/esgo/active/Painkiller.pid.json"},
]


def test_bare_kill_matches_all() -> None:
    """Hedefsiz çağrı tüm aktifleri seçmelidir (çökmeden)."""
    assert _match_kill_targets(ACTIVE, None) == ACTIVE
    assert _match_kill_targets(ACTIVE, "all") == ACTIVE


def test_partial_name_match() -> None:
    """Kısmi isim eşleşmelidir."""
    assert [g["name"] for g in _match_kill_targets(ACTIVE, "cel")] == ["Celeste"]
    assert _match_kill_targets(ACTIVE, "xyz") == []


def test_pid_file_match() -> None:
    """PID dosyası yoluyla eşleşmelidir."""
    assert [g["name"] for g in _match_kill_targets(ACTIVE, "painkiller.pid")] == ["Painkiller Black Edition"]


def test_broken_records_skipped() -> None:
    """Eksik alanlı kayıtlar çökmeden atlanmalıdır."""
    broken = [{"foo": 1}, {"name": None, "pid_file": None}]
    assert _match_kill_targets(broken, "x") == []
    assert _match_kill_targets(broken, None) == broken
