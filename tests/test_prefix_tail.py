# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Prefix süreç kuyruğu (`_run_and_log_prefix_process`) testleri — sahte süreçle."""

import signal
from pathlib import Path
from types import SimpleNamespace

import esgo.runners.executor as ex


class _FakeProcess:
    """`spawn_bytes` çıktısı taklidi: satırları yinelenebilir, wait sayacı var."""

    def __init__(self, stdout, pid: int = 4242) -> None:
        self.pid = pid
        self.stdout = stdout
        self.waited = False

    def wait(self) -> int:
        """Süreç sonlanmış sayılır."""
        self.waited = True
        return 0


def _config(tmp_path: Path):
    """Log dizini tmp_path olan sahte yapılandırma."""
    return SimpleNamespace(get_log_dir=lambda: str(tmp_path))


def _call_helper(config, **overrides):
    """Yardımcıyı varsayılan etiketlerle çağırır; anahtarlar ezilebilir."""
    kwargs = {
        "log_stem": "installation",
        "exe_label": "x.exe",
        "prefix_label": "/tmp/pfx",
        "wine_label": "/bin/wine",
        "error_context": "run_in_test",
        "kill_context": "Test process",
    }
    kwargs.update(overrides)
    return ex._run_and_log_prefix_process(["wine", "x.exe"], {"A": "1"}, config, **kwargs)


def test_forwards_output_and_writes_header(tmp_path: Path, monkeypatch, capsys) -> None:
    """Çıktı satırları log dosyasına başlıkla birlikte yazılır."""
    proc = _FakeProcess([b"satir1\n", b"\xffbozuk\n"])
    seen: dict = {}

    def fake_spawn(cmd, env=None):
        seen["cmd"] = cmd
        seen["env"] = env
        return proc

    monkeypatch.setattr(ex, "spawn_bytes", fake_spawn)
    _call_helper(_config(tmp_path))

    assert seen == {"cmd": ["wine", "x.exe"], "env": {"A": "1"}}
    assert proc.waited is True
    logs = list(tmp_path.glob("installation_*.log"))
    assert len(logs) == 1
    content = logs[0].read_text(encoding="utf-8")
    assert content.startswith("EXE: x.exe\nPrefix: /tmp/pfx\nWine: /bin/wine\n\n")
    assert "satir1\n" in content
    assert "[KAPANDI]" in capsys.readouterr().out


def test_keyboard_interrupt_kills_group(tmp_path: Path, monkeypatch, capsys) -> None:
    """Ctrl+C kuyrukta yakalanır ve süreç grubu SIGTERM ile sonlandırılır."""
    def gen():
        yield b"ilk\n"
        raise KeyboardInterrupt

    proc = _FakeProcess(gen())
    monkeypatch.setattr(ex, "spawn_bytes", lambda cmd, env=None: proc)
    kills: list = []
    monkeypatch.setattr(ex.os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(ex.os, "killpg", lambda pgid, sig: kills.append((pgid, sig)))

    _call_helper(_config(tmp_path))

    assert kills == [(4242, signal.SIGTERM)]
    assert "[İPTAL]" in capsys.readouterr().out


def test_spawn_failure_is_reported(tmp_path: Path, monkeypatch, capsys) -> None:
    """Başlatma hatası yayılmaz; kullanıcıya [HATA] bildirilir."""
    def boom(cmd, env=None):
        raise OSError("yok boyle binary")

    monkeypatch.setattr(ex, "spawn_bytes", boom)
    _call_helper(_config(tmp_path))

    out = capsys.readouterr().out
    assert "[HATA]" in out and "yok boyle binary" in out
