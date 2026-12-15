# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Gruplu ayar menüleri ve yol uyarısı testleri."""

from esgo.core.config import EsgoConfig
from esgo.core.translations import TRANSLATIONS
from esgo.models.game_model import GameEntry
import esgo.cli.installed_games as ig_mod
from esgo.cli.installed_games import (
    _compat_display_menu,
    _compat_perf_menu,
    _compat_wine_menu,
    _edit_compat_menu,
    _warn_if_missing,
)


def _game() -> GameEntry:
    """Varsayılan test oyunu kurar."""
    return GameEntry(name="Test", exe_path="/games/test.exe", source="manual")


def _inputs(monkeypatch, values: list[str]):
    """input() akışını kuyruğa bağlar."""
    it = iter(values)
    monkeypatch.setattr("builtins.input", lambda *a, **k: next(it))


def test_group_keys_translated() -> None:
    """Grup başlıkları iki dilde dolu olmalıdır."""
    for key in ("compat_group_display", "compat_group_wine", "compat_group_perf"):
        assert TRANSLATIONS["tr"][key]
        assert TRANSLATIONS["en"][key]


def test_hub_quits(monkeypatch, capsys) -> None:
    """Grup menüsü q ile dönmelidir."""
    _inputs(monkeypatch, ["q"])
    _edit_compat_menu(_game(), EsgoConfig())
    out: str = capsys.readouterr().out
    assert "Uyumluluk ve Performans" in out


def test_display_toggle(monkeypatch) -> None:
    """Görüntü grubunda toggle işlemelidir."""
    game: GameEntry = _game()
    assert game.use_virtual_desktop is False
    _inputs(monkeypatch, ["1", "q"])
    _compat_display_menu(game)
    assert game.use_virtual_desktop is True


def test_wine_and_perf_quit(monkeypatch) -> None:
    """Wine ve performans grupları q ile dönmelidir."""
    _inputs(monkeypatch, ["q"])
    _compat_wine_menu(_game(), EsgoConfig())
    _inputs(monkeypatch, ["q"])
    _compat_perf_menu(_game())


def test_warn_if_missing(monkeypatch, tmp_path, capsys) -> None:
    """Eksik yol uyarıp False, mevcut yol sessiz True dönmelidir."""
    real = tmp_path / "oyun.exe"
    real.write_text("", encoding="utf-8")
    assert _warn_if_missing(str(real), "EXE yolu") is True
    assert capsys.readouterr().out == ""
    assert _warn_if_missing(str(tmp_path / "yok.exe"), "EXE yolu") is False
    assert "UYARI" in capsys.readouterr().out


def test_old_numbers_gone(monkeypatch, capsys) -> None:
    """Eski 20 maddelik liste artık basılmamalıdır."""
    _inputs(monkeypatch, ["q"])
    _edit_compat_menu(_game(), EsgoConfig())
    out = capsys.readouterr().out
    assert "20)" not in out
    assert "Winecfg Aç" not in out
