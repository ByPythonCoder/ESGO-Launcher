# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Dinamik indirme tablosu formatlayıcı testleri."""

from esgo.cli.downloads import _format_tasks_table, _render_menu
from esgo.core.download_manager import DownloadTask


def test_format_empty_table() -> None:
    """Boş görev listesi başlık ve bilgi satırı üretmelidir."""
    text: str = _format_tasks_table([])
    assert "===" in text


def test_format_single_task_row() -> None:
    """Tek görev ID, isim ve platform satırı içermelidir."""
    task = DownloadTask(name="Test Oyunu", source="Epic Games", cmd=["echo", "hi"])
    task.status = "İndiriliyor"
    task.progress = "45.2%"
    text: str = _format_tasks_table([task])
    assert "Test Oyunu" in text
    assert "Epic Games" in text
    assert "45.2%" in text


def test_format_truncates_long_name() -> None:
    """27 karakterden uzun isimler kısaltılmalıdır."""
    task = DownloadTask(name="A" * 40, source="GOG", cmd=["echo", "hi"])
    text: str = _format_tasks_table([task])
    assert ("..." in text)


def test_render_menu_order_and_no_auto_note() -> None:
    """Menü 1=duraklat, 2=iptal, 3=temizle olmalı; auto notu bulunmamalı."""
    task = DownloadTask(name="Test Oyunu", source="Epic Games", cmd=["echo", "hi"])
    text: str = _render_menu([task])
    assert "auto" not in text.lower()
    pos1: int = text.find("1)")
    pos2: int = text.find("2)")
    pos3: int = text.find("3)")
    assert 0 <= pos1 < pos2 < pos3
