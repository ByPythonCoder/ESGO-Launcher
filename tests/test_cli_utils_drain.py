# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Fare/tekerlek artçı bayt yutma yardımcısı testleri."""

import os
import sys

from esgo.core.cli_utils import _drain_available_bytes, get_number_or_q, get_single_char


def test_drain_consumes_burst_bytes(monkeypatch) -> None:
    """Bekleyen baytlar bloklanmadan tüketilmelidir."""
    reader, writer = os.pipe()
    try:
        os.write(writer, b"\x1b[<64;10;20Mextra")
        os.close(writer)
        with os.fdopen(reader, "r") as fake_stdin:
            monkeypatch.setattr(sys, "stdin", fake_stdin)
            _drain_available_bytes()
            assert fake_stdin.read() == ""
    finally:
        try:
            os.close(reader)
        except OSError:
            pass


def test_drain_empty_returns_immediately(monkeypatch) -> None:
    """Veri yoksa takılmadan dönmelidir."""
    reader, writer = os.pipe()
    os.close(writer)
    try:
        with os.fdopen(reader, "r") as fake_stdin:
            monkeypatch.setattr(sys, "stdin", fake_stdin)
            _drain_available_bytes()
    finally:
        try:
            os.close(reader)
        except OSError:
            pass


def _pipe_stdin(monkeypatch, data: bytes):
    """Verili boruyu stdin yapar; çağıran kapatmayı üstlenir."""
    reader, writer = os.pipe()
    os.write(writer, data)
    os.close(writer)
    fake = os.fdopen(reader, "r")
    monkeypatch.setattr(sys, "stdin", fake)
    return fake


def test_single_char_pipe_fallback(monkeypatch) -> None:
    """Tty yoksa (termios.error) tek tuş borudan okunmalıdır."""
    fake = _pipe_stdin(monkeypatch, b"q")
    try:
        assert get_single_char() == "q"
    finally:
        fake.close()


def test_number_or_q_pipe_fallback(monkeypatch) -> None:
    """Tty yoksa sayı girişi borudan okunmalıdır."""
    fake = _pipe_stdin(monkeypatch, b"42\n")
    try:
        assert get_number_or_q() == "42"
    finally:
        fake.close()
