# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Steam platform (vapor) adaptör testleri — sahte subprocess ile."""

import json
from types import SimpleNamespace

import esgo.core.process_runner as pr
import esgo.platforms.steam as steam_mod
from esgo.platforms.steam import SteamPlatform


def _platform() -> SteamPlatform:
    """Gerçek vapor yoluna dokunmadan adaptör örneği kurar."""
    plat = SteamPlatform.__new__(SteamPlatform)
    plat.bin_path = "/bin/vapor"
    return plat


def _fake_run(stdout: str, captured: list):
    def _run(cmd, capture_output=False, text=True, timeout=None):
        captured.append(cmd)
        return SimpleNamespace(stdout=stdout, stderr="", returncode=0)

    return _run


def test_loads_json_plain_embedded_and_missing() -> None:
    """JSON ayrıştırma: düz, gömülü ve geçersiz girdiler."""
    assert steam_mod._loads_json('{"a": 1}') == {"a": 1}
    assert steam_mod._loads_json("junk [1, 2] tail") == [1, 2]
    assert steam_mod._loads_json("not json at all") is None


def test_get_games_maps_app_id_to_app_name(monkeypatch) -> None:
    """`--json list` çıktısı app_name/title sözlüklerine çevrilir."""
    captured: list = []
    payload = json.dumps([{"app_id": 730, "name": "Counter-Strike 2"}, {"app_id": 440, "name": "Team Fortress 2"}])
    monkeypatch.setattr(pr.subprocess, "run", _fake_run(payload, captured))
    games = _platform().get_games()
    assert games == [
        {"app_name": "730", "title": "Counter-Strike 2"},
        {"app_name": "440", "title": "Team Fortress 2"},
    ]
    assert captured[0][:3] == ["/bin/vapor", "--json", "list"]


def test_achievements_parsing(monkeypatch) -> None:
    """Başarım JSON'ı olduğu gibi döner, komut doğru kurulur."""
    captured: list = []
    payload = json.dumps({"app_id": 261550, "name": "Bannerlord", "unlocked": 1, "total": 2, "achievements": []})
    monkeypatch.setattr(pr.subprocess, "run", _fake_run(payload, captured))
    data = _platform().achievements("261550")
    assert data is not None and data["unlocked"] == 1
    assert captured[0][1:] == ["--json", "achievements", "261550"]


def test_cloud_sync_constructions_keep_flag(monkeypatch) -> None:
    """cloud_sync keep bayrağını komuta ekler, çıkış kodunu döndürür."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "run", _fake_run("", captured))
    assert _platform().cloud_sync("261550", "keep-local") == 0
    assert captured[0] == ["/bin/vapor", "cloud-sync", "261550", "--keep-local"]
    captured.clear()
    assert _platform().cloud_sync("261550") == 0
    assert captured[0] == ["/bin/vapor", "cloud-sync", "261550"]


def test_search_parsing(monkeypatch) -> None:
    """Arama JSON listesi olduğu gibi döner."""
    captured: list = []
    payload = json.dumps([{"app_id": 730, "name": "Counter-Strike 2", "windows": True}])
    monkeypatch.setattr(pr.subprocess, "run", _fake_run(payload, captured))
    items = _platform().search("Counter-Strike")
    assert items and items[0]["app_id"] == 730
    assert captured[0][1:] == ["--json", "search", "Counter-Strike"]


def test_get_games_filters_non_game_kinds(monkeypatch) -> None:
    """Dedicated Server gibi tool/video/demo kayıtları oyun listesine girmez."""
    captured: list = []
    payload = json.dumps([
        {"app_id": 261550, "name": "Mount & Blade II: Bannerlord", "kind": "game"},
        {"app_id": 294420, "name": "7 Days to Die Dedicated Server", "kind": "tool"},
        {"app_id": 640, "name": "Alien Swarm - SDK", "kind": "tool"},
        {"app_id": 990, "name": "Some Trailer", "kind": "video"},
        {"app_id": 1234, "name": "Some Demo", "kind": "demo"},
        {"app_id": 42, "name": "Kindsiz Eski Kayit"},
    ])
    monkeypatch.setattr(pr.subprocess, "run", _fake_run(payload, captured))
    games = _platform().get_games()
    assert [g["app_name"] for g in games] == ["261550", "42"]


def test_installed_games_merges_custom_library_manifests(monkeypatch, tmp_path) -> None:
    """Özel kütüphane manifestleri vapor listesine eklenir, mükerrerler atlanır."""
    import esgo.core.config as cfg_mod

    root = tmp_path / "GamesESGO"
    steamapps = root / "steamapps"
    steamapps.mkdir(parents=True)
    (steamapps / "appmanifest_2378620.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"2378620"\n\t"name"\t\t"Anomaly Agent"\n'
        '\t"installdir"\t\t"Anomaly Agent"\n\t"StateFlags"\t\t"4"\n}\n',
        encoding="utf-8",
    )
    (steamapps / "appmanifest_261550.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"261550"\n\t"name"\t\t"Mount & Blade II: Bannerlord"\n'
        '\t"installdir"\t\t"Mount & Blade II Bannerlord"\n}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        cfg_mod, "load_config", lambda: SimpleNamespace(download_path=str(root))
    )
    captured: list = []
    payload = json.dumps([
        {"app_id": 261550, "name": "Mount & Blade II: Bannerlord",
         "install_dir": "/steam/common/Mount & Blade II Bannerlord",
         "library": "/steam"}
    ])
    monkeypatch.setattr(pr.subprocess, "run", _fake_run(payload, captured))

    games = _platform().get_installed_games()

    assert [g["app_name"] for g in games] == ["261550", "2378620"]
    anomaly = games[1]
    assert anomaly["title"] == "Anomaly Agent"
    assert anomaly["path"].endswith("steamapps/common/Anomaly Agent")
    assert anomaly["prefix"] == str(root)
    # Mükerrer Bannerlord vapor kaydından kalır (manifestle ezilmez).
    assert games[0]["path"].startswith("/steam/common/")
