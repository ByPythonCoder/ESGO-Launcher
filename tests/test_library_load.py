# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Kütüphane yükleme dayanıklılığı testleri."""

import json

import esgo.core.library as library


def test_invalid_types_are_normalized(tmp_path, monkeypatch) -> None:
    """Bozuk kayıtlar atılmak yerine güvenli tiplere çevrilmelidir."""
    games_file = tmp_path / "installed_games.json"
    games_file.write_text(
        json.dumps(
            [
                {"name": "Iyi Oyun", "exe_path": "/a.exe", "use_mangohud": True},
                {"name": None, "exe_path": None, "use_mangohud": "evet"},
                {"name": "Son Oyun", "exe_path": "/b.exe"},
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(library, "GAMES_FILE", str(games_file))
    monkeypatch.setattr(library, "_GAMES_CACHE", None)

    games = library.load_games()

    # name=None çökme yerine "" olur; sıralama bozulmaz.
    assert [g.name for g in games] == ["", "Iyi Oyun", "Son Oyun"]
    assert games[0].exe_path == ""
    assert games[0].use_mangohud is True


def test_unknown_fields_are_ignored(tmp_path, monkeypatch) -> None:
    """İleri sürümlerden gelen bilinmeyen alanlar yüklemeyi bozmamalıdır."""
    games_file = tmp_path / "installed_games.json"
    games_file.write_text(
        json.dumps([{"name": "Oyun", "exe_path": "/a.exe", "yeni_alan": 42}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(library, "GAMES_FILE", str(games_file))
    monkeypatch.setattr(library, "_GAMES_CACHE", None)

    games = library.load_games()

    assert len(games) == 1
    assert games[0].name == "Oyun"
