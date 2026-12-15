# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Sinyal işleyici kurulum/geri yükleme testleri (launch_game sarmalayıcısı)."""

import signal
from types import SimpleNamespace

import pytest

import esgo.runners.executor as ex
from esgo.core.config import EsgoConfig
from esgo.models.game_model import GameEntry


def _recording_signal(monkeypatch) -> list:
    """`signal.signal` çağrılarını kaydeden sahte; önceki işleyicileri döndürür."""
    calls: list = []
    prev = {signal.SIGTERM: "prev-term", signal.SIGINT: "prev-int"}

    def fake_signal(signum, handler):
        calls.append((signum, handler))
        return prev[signum]

    monkeypatch.setattr(ex.signal, "signal", fake_signal)
    return calls


def test_handlers_restored_on_normal_return(monkeypatch) -> None:
    """Normal dönüşte de önceki işleyiciler aynı sırayla geri yüklenir."""
    calls = _recording_signal(monkeypatch)
    monkeypatch.setattr(ex, "_launch_game_impl", lambda *a, **k: None)

    ex.launch_game(SimpleNamespace(), SimpleNamespace())  # type: ignore[arg-type]

    assert calls == [
        (signal.SIGTERM, ex._sigterm_handler),
        (signal.SIGINT, ex._sigterm_handler),
        (signal.SIGTERM, "prev-term"),
        (signal.SIGINT, "prev-int"),
    ]


def test_handlers_restored_on_exception(monkeypatch) -> None:
    """Impl hata fırlatsa da işleyiciler finally ile geri yüklenir."""
    calls = _recording_signal(monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(ex, "_launch_game_impl", boom)
    with pytest.raises(RuntimeError, match="boom"):
        ex.launch_game(SimpleNamespace(), SimpleNamespace())  # type: ignore[arg-type]

    assert calls[2:] == [(signal.SIGTERM, "prev-term"), (signal.SIGINT, "prev-int")]


def test_real_handlers_preserved_on_early_return() -> None:
    """Gerçek sinyaller: erken çıkış yolunda da işleyiciler aynen kalır."""
    before_int = signal.getsignal(signal.SIGINT)
    before_term = signal.getsignal(signal.SIGTERM)

    game = GameEntry(name="YokOyun", exe_path="/yok/oyun.exe")
    ex.launch_game(game, EsgoConfig())

    assert signal.getsignal(signal.SIGINT) == before_int
    assert signal.getsignal(signal.SIGTERM) == before_term
