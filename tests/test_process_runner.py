# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Merkezî süreç çalıştırma (process_runner) sözleşme testleri."""

import subprocess

import pytest

import esgo.core.process_runner as pr
from esgo.core.process_runner import run_capture, run_inherit, spawn_bytes, spawn_text_stream


def _make_fake(captured: list, returncode: int = 0, stdout: str = "ok"):
    """`subprocess.run` yerine geçen, çağrıyı ve kwargs'ı kaydeden sahte."""

    def _run(cmd, **kwargs):
        captured.append((list(cmd), dict(kwargs)))
        return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr="")

    return _run


def test_run_capture_defaults(monkeypatch) -> None:
    """Capture çağrısı yalnızca capture/text kwargs'ı ile yapılır."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "run", _make_fake(captured))
    res = run_capture(["/bin/vapor", "--json", "status"])
    assert res.stdout == "ok"
    assert res.returncode == 0
    cmd, kwargs = captured[0]
    assert cmd == ["/bin/vapor", "--json", "status"]
    assert kwargs == {"capture_output": True, "text": True}


def test_run_capture_options_when_set(monkeypatch) -> None:
    """Timeout/env/input verilirse geçirilir; env kopyalanır."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "run", _make_fake(captured))
    env = {"A": "1"}
    run_capture(["/bin/x"], timeout=5, env=env, input_text="n\n")
    _cmd, kwargs = captured[0]
    assert kwargs["timeout"] == 5
    assert kwargs["input"] == "n\n"
    assert kwargs["env"] == {"A": "1"}
    assert kwargs["env"] is not env


def test_run_capture_rejects_string_command() -> None:
    """String komut kabuk çalıştırması sayıldığından reddedilir."""
    with pytest.raises(TypeError):
        run_capture("ls -l")


def test_run_inherit_returns_returncode(monkeypatch) -> None:
    """Inherit çağrısı çıkış kodunu döndürür, kwargs boş gider."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "run", _make_fake(captured, returncode=7))
    assert run_inherit(["/bin/x", "auth"]) == 7
    _cmd, kwargs = captured[0]
    assert kwargs == {}


def test_run_inherit_rejects_string_command() -> None:
    """Inherit yolunda da string komut reddedilir."""
    with pytest.raises(TypeError):
        run_inherit("vapor auth")


def test_tuple_command_accepted(monkeypatch) -> None:
    """Tuple komut listeye çevrilerek kabul edilir."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "run", _make_fake(captured))
    run_capture(("/bin/true", "--x"))
    assert captured[0][0] == ["/bin/true", "--x"]


def test_file_not_found_propagates(monkeypatch) -> None:
    """Bulunamayan çalıştırılabilir hatası olduğu gibi yayılır."""
    def _raise(cmd, **kwargs):
        raise FileNotFoundError(cmd)

    monkeypatch.setattr(pr.subprocess, "run", _raise)
    with pytest.raises(FileNotFoundError):
        run_capture(["/yok/binary"])
    with pytest.raises(FileNotFoundError):
        run_inherit(["/yok/binary"])


def _make_fake_popen(captured: list):
    """`subprocess.Popen` yerine geçen, çağrıyı kaydeden sahte."""

    def _popen(cmd, **kwargs):
        captured.append((list(cmd), dict(kwargs)))
        return "PROC"

    return _popen


def test_spawn_bytes_passes_session_and_env(monkeypatch) -> None:
    """Bayt spawn'ı stderr=STDOUT ve yeni oturumla başlatır, env kopyalanır."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "Popen", _make_fake_popen(captured))
    env = {"WINEPREFIX": "/tmp/p"}
    handle = spawn_bytes(["/bin/game"], env=env, cwd="/tmp")
    assert handle == "PROC"
    cmd, kwargs = captured[0]
    assert cmd == ["/bin/game"]
    assert kwargs["stdout"] == subprocess.PIPE
    assert kwargs["stderr"] == subprocess.STDOUT
    assert kwargs["start_new_session"] is True
    assert kwargs["cwd"] == "/tmp"
    assert kwargs["env"] == {"WINEPREFIX": "/tmp/p"}
    assert kwargs["env"] is not env


def test_spawn_text_stream_settings(monkeypatch) -> None:
    """Metin akışı spawn'ı satır tamponlu ve evrensel yeni satırlıdır."""
    captured: list = []
    monkeypatch.setattr(pr.subprocess, "Popen", _make_fake_popen(captured))
    handle = spawn_text_stream(["/bin/ldr", "install", "X"])
    assert handle == "PROC"
    _cmd, kwargs = captured[0]
    assert kwargs["stdout"] == subprocess.PIPE
    assert kwargs["stderr"] == subprocess.STDOUT
    assert kwargs["text"] is True
    assert kwargs["bufsize"] == 1
    assert kwargs["universal_newlines"] is True
    assert kwargs["start_new_session"] is True
    assert "env" not in kwargs and "cwd" not in kwargs


def test_spawn_rejects_string_command() -> None:
    """Her iki spawn yolu da string komutu reddeder."""
    with pytest.raises(TypeError):
        spawn_bytes("game.exe")
    with pytest.raises(TypeError):
        spawn_text_stream("legendary install X")
