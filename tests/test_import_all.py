# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Toplu içe aktarma menü birleşimi testleri."""

import esgo.cli.installed_games as ig_mod
from esgo.cli.installed_games import import_all_games


def test_import_all_runs_epic_then_gog(monkeypatch) -> None:
    """Tek seçenek iki taramayı sırayla çalıştırmalıdır."""
    calls: list[str] = []
    monkeypatch.setattr(ig_mod, "import_epic_games", lambda games: calls.append("epic"))
    monkeypatch.setattr(ig_mod, "import_gog_games", lambda games: calls.append("gog"))
    import_all_games([])
    assert calls == ["epic", "gog"]


def test_import_all_key_translated() -> None:
    """Yeni menü anahtarı iki dilde de dolu olmalıdır."""
    from esgo.core.translations import TRANSLATIONS

    assert TRANSLATIONS["tr"]["btn_import_all"]
    assert TRANSLATIONS["en"]["btn_import_all"]
