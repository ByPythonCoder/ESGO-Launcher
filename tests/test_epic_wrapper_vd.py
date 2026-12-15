# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Epic wrapper sanal masaüstü testleri."""

from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry
from esgo.runners.executor import _apply_epic_wrapper


def _game(vd: bool) -> GameEntry:
    """Sanal masaüstü bayraklı test oyunu kurar."""
    return GameEntry(
        name="Test",
        exe_path="/games/test.exe",
        source="epic",
        platform_id="App",
        use_virtual_desktop=vd,
        virtual_desktop_res="1920x1080",
    )


def _config() -> EsgoConfig:
    """Native yöntemli test yapılandırması kurar."""
    return EsgoConfig(proton_path="/x/proton", launch_method="native", verbose_output=False)


def test_wrapper_includes_virtual_desktop() -> None:
    """Açıkken wrapper explorer/desktop içermelidir."""
    env: dict[str, str] = {}
    cmd = _apply_epic_wrapper(_game(True), _config(), "/x/proton", True, "/p", "/x/proton", "/bin/legendary", env)
    joined: str = " ".join(cmd)
    assert "explorer" in joined
    assert "/desktop=ESGO,1920x1080" in joined


def test_wrapper_omits_virtual_desktop() -> None:
    """Kapalıyken wrapper sade kalmalıdır."""
    env = {}
    cmd = _apply_epic_wrapper(_game(False), _config(), "/x/proton", True, "/p", "/x/proton", "/bin/legendary", env)
    assert "explorer" not in " ".join(cmd)
