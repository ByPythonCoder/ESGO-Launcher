# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Test izolasyonu: tüm kullanıcı dosyaları geçici dizine yönlendirilir.

Otomatik fixture her testten önce kütüphane/ayar/indirme/istatistik
dosya yollarını tmp_path altına alır ve bellek önbelleklerini sıfırlar;
böylece hiçbir test gerçek `~/.config/esgo` dosyalarına yazamaz
(aksi hâlde örn. içe aktarma testleri kullanıcının kütüphanesini ezebiliyordu).
"""

from typing import Iterator

import pytest

import esgo.core.config as cfg_mod
import esgo.core.download_manager as dm_mod
import esgo.core.game_tracker as gt_mod
import esgo.core.library as lib_mod
import esgo.core.presets_manager as presets_mod
import esgo.core.stats as stats_mod


@pytest.fixture(autouse=True)
def _isolate_user_files(tmp_path, monkeypatch) -> Iterator[None]:
    """Kullanıcı dosyası yollarını izole eder; önbellekleri test öncesi/sonrası sıfırlar."""
    monkeypatch.setattr(lib_mod, "GAMES_FILE", str(tmp_path / "installed_games.json"))
    monkeypatch.setattr(dm_mod, "DOWNLOADS_FILE", str(tmp_path / "downloads.json"))
    monkeypatch.setattr(cfg_mod, "CONFIG_FILE", str(tmp_path / "config.json"))
    monkeypatch.setattr(stats_mod, "_STATS_FILE", str(tmp_path / "stats.json"))
    monkeypatch.setattr(presets_mod, "_PRESETS_FILE", str(tmp_path / "presets.json"))
    monkeypatch.setattr(gt_mod, "ACTIVE_DIR", str(tmp_path / "active"))
    lib_mod._GAMES_CACHE = None
    cfg_mod._config_cache = None
    dm_mod.DownloadManager._instance = None
    stats_mod.StatsTracker._instance = None
    if hasattr(presets_mod.PresetsManager, "_instance"):
        presets_mod.PresetsManager._instance = None  # type: ignore[attr-defined]
    yield
    lib_mod._GAMES_CACHE = None
    cfg_mod._config_cache = None
    dm_mod.DownloadManager._instance = None
    stats_mod.StatsTracker._instance = None
    if hasattr(presets_mod.PresetsManager, "_instance"):
        presets_mod.PresetsManager._instance = None  # type: ignore[attr-defined]
