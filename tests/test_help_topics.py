# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Yardım konuları testleri."""

from esgo.core.help_topics import ALIASES, TOPICS, get_topic, list_topics, print_help


def test_all_topics_bilingual() -> None:
    """Her konu iki dilde dolu olmalıdır."""
    assert len(TOPICS) >= 15
    for key, entry in TOPICS.items():
        assert entry.get("tr"), key
        assert entry.get("en"), key


def test_aliases_resolve() -> None:
    """Takma adlar ve normalize biçimler çözülmelidir."""
    assert get_topic("vd") == get_topic("sanal-masaustu")
    assert get_topic("DXVK_HUD") == get_topic("dxvk-hud")
    assert get_topic("Gamemode") == get_topic("gamemode")
    assert get_topic("bilinmeyen-konu") == ""
    assert "vd" in ALIASES


def test_list_sorted() -> None:
    """Liste alfabetik ve eksiksiz olmalıdır."""
    listed: list[str] = list_topics()
    assert listed == sorted(listed)
    assert set(listed) == set(TOPICS.keys())


def test_print_help_outputs(capsys) -> None:
    """Liste, konu ve bilinmeyen akışları basmalıdır."""
    print_help(None)
    assert "gamemode" in capsys.readouterr().out
    print_help("gamemode")
    assert "GameMode" in capsys.readouterr().out
    print_help("yok-boyle-sey")
    assert "Bilinmeyen" in capsys.readouterr().out
