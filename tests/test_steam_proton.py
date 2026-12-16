# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Steam Proton build seçimi testleri (başlatma bayrağı + CLI ayarı)."""

from types import SimpleNamespace

import esgo.core.library as lib_mod
import esgo.core.tool_manager as tm_mod
import esgo.runners.executor as ex
import esgo_cli
from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry


def test_build_steam_launch_appends_proton_flag(monkeypatch) -> None:
    """Oyun ayarı build adı vapor komutuna --proton olarak eklenir."""
    monkeypatch.setattr(tm_mod, "get_tool_path", lambda name: "/bin/vapor")
    game = GameEntry(
        name="Anomaly Agent",
        source="steam",
        platform_id="2378620",
        steam_cloud_policy="keep-cloud",
        steam_proton="Proton-GE",
        arguments="-windowed",
    )
    cmd = ex._build_steam_launch(game, {}, EsgoConfig())
    assert cmd == [
        "/bin/vapor", "launch", "2378620",
        "--keep-cloud", "--proton", "Proton-GE",
        "--", "-windowed",
    ]


def test_build_steam_launch_no_proton_by_default(monkeypatch) -> None:
    """Ayar boşsa --proton geçilmez (vapor varsayılanı uygulanır)."""
    monkeypatch.setattr(tm_mod, "get_tool_path", lambda name: "/bin/vapor")
    game = GameEntry(name="X", source="steam", platform_id="1")
    cmd = ex._build_steam_launch(game, {}, EsgoConfig())
    assert cmd == ["/bin/vapor", "launch", "1"]


def test_exit2_guidance_unknown_proton_build() -> None:
    """Bilinmeyen build hatası için düzeltme önerisi üretilir."""
    buf = ["error: unknown Proton build 'YOKBOYLEBUILD'. Available: proton_experimental, Proton-GE"]
    guidance = ex._exit2_guidance(buf)
    assert guidance is not None and "--steam-proton" in guidance


def _setting_args(**over):
    """_cmd_setting için tam alanlı sahte argümanlar kurar."""
    base = {
        "index": 1, "name": None, "exe": None, "proton": None, "prefix": None,
        "args": None, "env": None, "umu_id": None, "steam_cloud": None,
        "steam_accept_anti_cheat": False, "no_steam_accept_anti_cheat": False,
        "steam_proton": None, "prefixclear": False, "sandbox": False,
        "no_sandbox": False,
    }
    base.update(over)
    return SimpleNamespace(**base)


def test_cmd_setting_applies_steam_proton(monkeypatch) -> None:
    """`setting --steam-proton` oyun kaydına yazılıp diske kaydedilir."""
    game = GameEntry(name="Anomaly Agent", source="steam", platform_id="2378620")
    monkeypatch.setattr(esgo_cli, "load_games", lambda: [game])
    saved: dict = {}
    monkeypatch.setattr(lib_mod, "save_games", lambda games: saved.update(games=list(games)))

    esgo_cli._cmd_setting(_setting_args(steam_proton="Proton-GE"))
    assert game.steam_proton == "Proton-GE"
    assert saved["games"] == [game]

    esgo_cli._cmd_setting(_setting_args(steam_proton="default"))
    assert game.steam_proton == ""
