# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""XDG dizin çözümleme testleri (ortam eşlemesiyle izole)."""

from pathlib import Path

from esgo.core.xdg import (
    applications_dir,
    config_home,
    data_home,
    esgo_bin_dir,
    esgo_config_dir,
    esgo_log_dir,
)


def test_defaults_without_env() -> None:
    """Ortam yoksa varsayılanlar ev dizini altına çözülür."""
    assert config_home({}) == Path.home() / ".config"
    assert data_home({}) == Path.home() / ".local" / "share"
    assert esgo_config_dir({}) == Path.home() / ".config" / "esgo"
    assert esgo_bin_dir({}) == Path.home() / ".local" / "share" / "esgo" / "bin"


def test_absolute_env_values_win() -> None:
    """Mutlak XDG değerleri varsayılanların önüne geçer."""
    env = {"XDG_CONFIG_HOME": "/tmp/xdg-cfg", "XDG_DATA_HOME": "/tmp/xdg-data"}
    assert config_home(env) == Path("/tmp/xdg-cfg")
    assert data_home(env) == Path("/tmp/xdg-data")
    assert esgo_config_dir(env) == Path("/tmp/xdg-cfg") / "esgo"
    assert esgo_log_dir(env) == Path("/tmp/xdg-cfg") / "esgo" / "logs"
    assert esgo_bin_dir(env) == Path("/tmp/xdg-data") / "esgo" / "bin"
    assert applications_dir(env) == Path("/tmp/xdg-data") / "applications"


def test_empty_and_relative_values_fall_back() -> None:
    """Boş veya göreli XDG değerleri belirtime uygun yok sayılır."""
    assert config_home({"XDG_CONFIG_HOME": ""}) == Path.home() / ".config"
    assert config_home({"XDG_CONFIG_HOME": "relative/cfg"}) == Path.home() / ".config"
    assert data_home({"XDG_DATA_HOME": "rel"}) == Path.home() / ".local" / "share"
