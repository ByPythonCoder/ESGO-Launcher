# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Hata satırı sınıflandırma testleri (araç kilitleri dahil)."""

from esgo.core.download_manager import DownloadTask


def _classify(line: str):
    """Sınıflandırıcıyı örneksiz çalıştırır."""
    return DownloadTask._classify_failure_line(object(), line)


def test_classify_legendary_lock() -> None:
    """Legendary kilit satırı tanınmalıdır."""
    status, _detail = _classify("[cli] CRITICAL: Failed to acquire installed data lock, only one instance")
    assert status == "Hata (Legendary kilitli)"


def test_classify_butler_db_lock() -> None:
    """Butler sqlite kilit satırı tanınmalıdır (butler v15.32.0 ikili kanıtı)."""
    status, detail = _classify("Database: butler.db Table: caves - database is locked")
    assert status == "Hata (Butler kilitli)"
    assert detail == "Başka işlem çalışıyor"


def test_classify_plain_line_is_none() -> None:
    """Normal ilerleme satırı hata sayılmamalıdır."""
    assert _classify("(12.34% done @ 5.00 MiB/s, ETA 00:01:00)") is None
    assert _classify("= Progress: 19.26 125442519/651287259, Running for: 00:00:08, ETA: 00:00:37") is None
