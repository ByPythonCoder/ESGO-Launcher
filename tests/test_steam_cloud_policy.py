# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Steam Cloud/anti-cheat başlatma bayrakları ve exit-2 yönlendirmesi testleri."""

import esgo.core.tool_manager as tm_mod
import esgo.runners.executor as ex
from esgo.cli.settings import _change_steam_cloud_policy
from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry

import esgo.cli.settings as settings_mod


def _steam_game(**kw) -> GameEntry:
    """Steam kaynaklı test oyunu kurar."""
    base = {"name": "Anomaly Agent", "source": "steam", "platform_id": "2378620"}
    base.update(kw)
    return GameEntry(**base)


def test_build_steam_launch_appends_policy_and_anti_cheat(monkeypatch) -> None:
    """Oyun ayarı cloud politikası + anti-cheat onayı komuta bayrak olur."""
    monkeypatch.setattr(tm_mod, "get_tool_path", lambda name: "/bin/vapor")
    game = _steam_game(
        steam_cloud_policy="keep-cloud",
        steam_accept_anti_cheat=True,
        arguments="-windowed",
    )
    env = {"WINEPREFIX": "/x", "PATH": "/bin"}
    cmd = ex._build_steam_launch(game, env, EsgoConfig())
    assert cmd == [
        "/bin/vapor", "launch", "2378620",
        "--keep-cloud", "--accept-anti-cheat",
        "--", "-windowed",
    ]
    assert "WINEPREFIX" not in env


def test_build_steam_launch_global_fallback_and_invalid(monkeypatch) -> None:
    """Boş oyun ayarı genel politikaya düşer; geçersiz değer yoksayılır."""
    monkeypatch.setattr(tm_mod, "get_tool_path", lambda name: "/bin/vapor")
    cfg = EsgoConfig(steam_cloud_policy="keep-local")

    cmd = ex._build_steam_launch(_steam_game(), {}, cfg)
    assert cmd == ["/bin/vapor", "launch", "2378620", "--keep-local"]

    bad = ex._build_steam_launch(_steam_game(steam_cloud_policy="bogus"), {}, cfg)
    assert bad == ["/bin/vapor", "launch", "2378620"]

    plain = ex._build_steam_launch(_steam_game(), {}, EsgoConfig())
    assert plain == ["/bin/vapor", "launch", "2378620"]


def test_exit2_guidance_cloud_and_anti_cheat() -> None:
    """Bilinen karar durumları için çözüm metni, diğerlerinde None döner."""
    cloud = [
        "Cloud: 25 downloaded, 0 uploaded, 0 up to date.",
        "  conflict: %WinAppDataLocalLow%Phew Phew Games/Anomaly Agent/equipment.bin (local 4045 B, cloud 4100 B)",
        "error: cloud save conflicts held the launch. Re-run with --keep-local, --keep-cloud, or --no-cloud.",
    ]
    guidance = ex._exit2_guidance(cloud)
    assert guidance is not None and "keep-local" in guidance

    anti = ["error: this is an anti-cheat game; Re-run with --accept-anti-cheat to proceed."]
    guidance2 = ex._exit2_guidance(anti)
    assert guidance2 is not None and "accept-anti-cheat" in guidance2

    assert ex._exit2_guidance(["some unrelated fatal error"]) is None


def test_change_steam_cloud_policy_cycles(monkeypatch) -> None:
    """Genel politika sor→keep-local→keep-cloud→no-cloud→sor döngüsünde ilerler."""
    monkeypatch.setattr(settings_mod, "save_config", lambda cfg: None)
    cfg = EsgoConfig()
    assert cfg.steam_cloud_policy == ""
    _change_steam_cloud_policy(cfg)
    assert cfg.steam_cloud_policy == "keep-local"
    _change_steam_cloud_policy(cfg)
    assert cfg.steam_cloud_policy == "keep-cloud"
    _change_steam_cloud_policy(cfg)
    assert cfg.steam_cloud_policy == "no-cloud"
    _change_steam_cloud_policy(cfg)
    assert cfg.steam_cloud_policy == ""
