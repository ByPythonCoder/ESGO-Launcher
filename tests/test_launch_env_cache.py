# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Shader önbellek ortam değişkenleri testleri."""

from pathlib import Path

from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry
from esgo.runners.executor import _configure_launch_env


def _game(prefix: str = "") -> GameEntry:
    """Test oyunu kurar."""
    return GameEntry(name="Test", exe_path="/games/test.exe", source="manual", custom_prefix=prefix)


def test_shader_cache_set_and_created(tmp_path) -> None:
    """Prefix varsa önbellek dizinleri açılıp env yazılmalıdır."""
    prefix: str = str(tmp_path / "pfx")
    env: dict[str, str] = {}
    _configure_launch_env(_game(), EsgoConfig(verbose_output=False), "/x/proton", True, env, prefix)
    assert env["DXVK_STATE_CACHE_PATH"] == str(Path(prefix) / "dxvk_cache")
    assert env["__GL_SHADER_DISK_CACHE"] == "1"
    assert env["__GL_SHADER_DISK_CACHE_PATH"] == str(Path(prefix) / "nv_cache")
    assert env["VKD3D_SHADER_CACHE_PATH"] == str(Path(prefix) / "vkd3d_cache")
    assert (Path(prefix) / "dxvk_cache").is_dir()
    assert (Path(prefix) / "nv_cache").is_dir()
    assert (Path(prefix) / "vkd3d_cache").is_dir()


def test_no_prefix_no_keys() -> None:
    """Prefix yoksa anahtar yazılmamalı, çökülmemelidir."""
    env: dict[str, str] = {}
    _configure_launch_env(_game(), EsgoConfig(verbose_output=False), "", False, env, "")
    assert "DXVK_STATE_CACHE_PATH" not in env
    assert "__GL_SHADER_DISK_CACHE" not in env
    assert "VKD3D_SHADER_CACHE_PATH" not in env


def test_user_values_win(tmp_path) -> None:
    """Kullanıcı/ortam değerleri ESGO varsayılanını ezmelidir."""
    prefix = str(tmp_path / "pfx")
    env = {"DXVK_STATE_CACHE_PATH": "/ozel/dxvk", "VKD3D_SHADER_CACHE_PATH": "/ozel/vkd3d"}
    _configure_launch_env(_game(), EsgoConfig(verbose_output=False), "/x/proton", True, env, prefix)
    assert env["DXVK_STATE_CACHE_PATH"] == "/ozel/dxvk"
    assert env["VKD3D_SHADER_CACHE_PATH"] == "/ozel/vkd3d"


def test_dry_run_env_without_dirs(tmp_path) -> None:
    """Dry-run env'i yazmalı ama diske önbellek dizini açmamalıdır."""
    prefix = str(tmp_path / "pfx")
    env: dict[str, str] = {}
    _configure_launch_env(
        _game(), EsgoConfig(verbose_output=False), "/x/proton", True, env, prefix, dry_run=True
    )
    assert env["VKD3D_SHADER_CACHE_PATH"] == str(Path(prefix) / "vkd3d_cache")
    assert not (Path(prefix) / "dxvk_cache").exists()
    assert not (Path(prefix) / "vkd3d_cache").exists()


def test_prefix_fallback_from_env(tmp_path) -> None:
    """Prefix boşsa STEAM_COMPAT_DATA_PATH/WINEPREFIX'ten türetilmelidir."""
    prefix = str(tmp_path / "pfx")
    env: dict[str, str] = {"STEAM_COMPAT_DATA_PATH": prefix}
    _configure_launch_env(_game(), EsgoConfig(verbose_output=False), "/x/proton", True, env, "")
    assert env["DXVK_STATE_CACHE_PATH"] == str(Path(prefix) / "dxvk_cache")
    assert env["VKD3D_SHADER_CACHE_PATH"] == str(Path(prefix) / "vkd3d_cache")
    assert (Path(prefix) / "vkd3d_cache").is_dir()


def test_format_env_lines_filters() -> None:
    """Yalnızca listedeki mevcut anahtarlar satıra dökülmelidir."""
    from esgo.runners.executor import _format_env_lines

    lines = _format_env_lines({"PATH": "/bin", "MANGOHUD": "1", "DXVK_STATE_CACHE_PATH": "/p/dxvk"})
    assert lines == ["  MANGOHUD=1", "  DXVK_STATE_CACHE_PATH=/p/dxvk"]
    assert _format_env_lines({"PATH": "/bin"}) == []
