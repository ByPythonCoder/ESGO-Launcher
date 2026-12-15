# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Prefix temizleme sıralama testleri (`_resolve_proton_prefix`)."""

import os
from pathlib import Path

import esgo.runners.executor as ex
from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry


def _make_wine(tmp_path: Path) -> str:
    """Çalıştırılabilir sahte wine dosyası oluşturur."""
    wine = tmp_path / "wine"
    wine.write_text("#!/bin/sh\n", encoding="utf-8")
    os.chmod(wine, 0o755)
    return str(wine)


def _game(prefix: Path, wine: str) -> GameEntry:
    """Verilen prefix/wine ile oyun kaydı kurar."""
    return GameEntry(
        name="TestOyunu",
        exe_path="/x/game.exe",
        custom_wine=wine,
        custom_prefix=str(prefix),
    )


def _make_prefix(tmp_path: Path) -> Path:
    """İçinde işaret dosyası olan prefix dizini kurar."""
    prefix = tmp_path / "pfx"
    prefix.mkdir()
    (prefix / "keep.txt").write_text("veri", encoding="utf-8")
    return prefix


def test_clear_skipped_when_proton_invalid(tmp_path: Path) -> None:
    """Proton geçersizse başlatma durur ve prefix silinmez."""
    prefix = _make_prefix(tmp_path)
    game = _game(prefix, "/yok/boyle/wine")

    _proton, _prefix, _act, _is_proton, ok = ex._resolve_proton_prefix(
        game, EsgoConfig(), is_patch=False, dry_run=False, clear_prefix=True
    )

    assert ok is False
    assert (prefix / "keep.txt").exists()


def test_clear_runs_when_proton_valid(tmp_path: Path) -> None:
    """Proton geçerliyse prefix silinir ve boş dizin yeniden açılır."""
    prefix = _make_prefix(tmp_path)
    game = _game(prefix, _make_wine(tmp_path))

    _proton, _prefix, _act, _is_proton, ok = ex._resolve_proton_prefix(
        game, EsgoConfig(), is_patch=False, dry_run=False, clear_prefix=True
    )

    assert ok is True
    assert prefix.is_dir()
    assert not (prefix / "keep.txt").exists()


def test_clear_dry_run_keeps_prefix(tmp_path: Path) -> None:
    """Dry-run modunda prefix temizlenmez."""
    prefix = _make_prefix(tmp_path)
    game = _game(prefix, _make_wine(tmp_path))

    _proton, _prefix, _act, _is_proton, ok = ex._resolve_proton_prefix(
        game, EsgoConfig(), is_patch=False, dry_run=True, clear_prefix=True
    )

    assert ok is True
    assert (prefix / "keep.txt").exists()
