# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""`_cleanup_orphans` hedef seçimi ve TERM zarfı testleri — sahte süreçlerle."""

from types import SimpleNamespace

import esgo.runners.executor as ex


class _FakeProc:
    """`psutil.Process` taklidi: yalnız `_cleanup_orphans`'ın kullandığı yüzey."""

    def __init__(self, pid: int, name: str, cmdline: list, exe: str, environ: dict) -> None:
        self._pid = pid
        self.info = {"pid": pid, "name": name}
        self._cmdline = cmdline
        self._exe = exe
        self._environ = environ

    def cmdline(self) -> list:
        """Sahte komut satırı döner."""
        return self._cmdline

    def exe(self) -> str:
        """Sahte çalıştırılabilir yolu döner."""
        return self._exe

    def environ(self) -> dict:
        """Sahte ortam değişkenlerini döner."""
        return self._environ


def _env() -> dict:
    """Temizlenecek prefix'i ve sessiz çıktıyı içeren ortam."""
    return {"WINEPREFIX": "/tmp/pfx-test", "_ESGO_VERBOSE": "0"}


def _patch_scan(monkeypatch, procs: list) -> dict:
    """Süreci taramasını ve reap/wineserver çağrılarını yakalar."""
    captured: dict = {"reap": None}
    monkeypatch.setattr(ex.psutil, "process_iter", lambda attrs=None: iter(procs))
    monkeypatch.setattr(
        "esgo.core.download_manager.reap_pids",
        lambda pids: captured.update(reap=list(pids)) or len(pids),
    )
    monkeypatch.setattr(
        ex, "run_capture", lambda cmd, **kw: SimpleNamespace(returncode=1)
    )
    return captured


def test_targets_only_prefix_related_processes(monkeypatch) -> None:
    """Hedefler reap_pids'e gider; yabancı/basit isimli süreçler dışarıda kalır."""
    procs = [
        _FakeProc(5001, "wine64", ["wine64", "/tmp/pfx-test/game.exe"],
                  "/usr/bin/wine64", {"WINEPREFIX": "/tmp/pfx-test"}),
        _FakeProc(5002, "python3", ["python3", "/tmp/pfx-test/editor.py"],
                  "/usr/bin/python3", {}),
        _FakeProc(5003, "wineserver", ["wineserver"],
                  "/usr/bin/wineserver", {"WINEPREFIX": "/other/pfx"}),
        _FakeProc(5004, "game.exe", ["/tmp/pfx-test/game.exe"],
                  "/tmp/pfx-test/game.exe", {}),
    ]
    captured = _patch_scan(monkeypatch, procs)

    ex._cleanup_orphans("/tmp/pfx-test/game.exe", "/tmp/pfx-test", _env())

    assert captured["reap"] is not None
    assert set(captured["reap"]) == {5001, 5004}


def test_no_targets_skips_reap(monkeypatch) -> None:
    """Hedef yoksa reap çağrılmaz (wineserver -k dalı etkilenmez)."""
    procs = [
        _FakeProc(5002, "python3", ["python3", "/tmp/pfx-test/editor.py"],
                  "/usr/bin/python3", {}),
    ]
    captured = _patch_scan(monkeypatch, procs)

    ex._cleanup_orphans("/tmp/pfx-test/game.exe", "/tmp/pfx-test", _env())

    assert captured["reap"] is None
