# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Legendary kilit/yetim yönetimi testleri."""

import time

import esgo.core.download_manager as dm_mod
import esgo.platforms.epic as epic_mod
from esgo.core.download_manager import DownloadTask, StartupBlocked, _rebuild_callbacks
from esgo.platforms.epic import (
    _cmdline_matches_legendary,
    ensure_legendary_free,
    make_legendary_pre_start,
)


def test_cmdline_matching() -> None:
    """Aynı/başka/alakasız süreçler doğru sınıflanmalıdır."""
    assert _cmdline_matches_legendary(["/bin/legendary", "install", "Salt", "-y"], "Salt") == "same"
    assert _cmdline_matches_legendary(["/bin/legendary", "install", "Other", "-y"], "Salt") == "other"
    assert _cmdline_matches_legendary(["/usr/bin/python3", "esgo"], "Salt") == "no"
    assert _cmdline_matches_legendary(["/bin/legendary", "list", "--json"], "Salt") == "no"


def _lock_file(monkeypatch, tmp_path):
    """HOME'u izole edip bayat kilit dosyası oluşturur."""
    monkeypatch.setenv("HOME", str(tmp_path))
    lock = tmp_path / ".config" / "legendary" / "installed.json.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("", encoding="utf-8")
    return lock


def test_ensure_clears_stale_lock(monkeypatch, tmp_path) -> None:
    """Sahipsiz kilit silinip kuruluma izin verilmelidir."""
    lock = _lock_file(monkeypatch, tmp_path)
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: ([], False))
    assert ensure_legendary_free("Salt") is True
    assert not lock.exists()


def test_ensure_refuses_live_foreign(monkeypatch, tmp_path) -> None:
    """Başka oyunun kurulumu çalışırken ele dokunulmamalıdır."""
    lock = _lock_file(monkeypatch, tmp_path)
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: ([], True))
    assert ensure_legendary_free("Salt") is False
    assert lock.exists()


def test_ensure_reaps_same_orphan(monkeypatch, tmp_path) -> None:
    """Aynı oyunun yetimi biçilip kilit açılmalıdır."""
    _lock_file(monkeypatch, tmp_path)
    calls: list[list[int]] = []
    scans: list[tuple[list[int], bool]] = [([4242], False), ([], False)]
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: scans.pop(0))
    monkeypatch.setattr(dm_mod, "reap_pids", lambda pids: calls.append(list(pids)) or len(pids))
    assert ensure_legendary_free("Salt") is True
    assert calls == [[4242]]


def test_pre_start_blocks_on_live_holder(monkeypatch, tmp_path) -> None:
    """Engelde StartupBlocked fırlatılmalıdır."""
    _lock_file(monkeypatch, tmp_path)
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: ([], True))
    try:
        make_legendary_pre_start("Salt")()
        raise AssertionError("StartupBlocked bekleniyordu")
    except StartupBlocked as blocked:
        assert "Legendary" in blocked.status


def test_task_start_aborts_cleanly_on_block(monkeypatch, tmp_path) -> None:
    """Engellenen başlatma süreç doğurmadan durum yazmalıdır."""
    _lock_file(monkeypatch, tmp_path)
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: ([], True))
    task = DownloadTask(
        name="Celeste",
        source="Epic Games",
        cmd=["true"],
        resume_meta={"platform": "epic", "app_name": "Salt"},
        pre_start=make_legendary_pre_start("Salt"),
    )
    task.start()
    assert task.process is None
    assert task.status == "Hata (Legendary kilitli)"


def test_task_start_passes_when_free(monkeypatch, tmp_path) -> None:
    """Serbest kilitte normal başlatma akmalıdır."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: ([], False))
    task = DownloadTask(
        name="Hizli",
        source="Epic Games",
        cmd=["true"],
        resume_meta={"platform": "epic", "app_name": "Salt"},
        pre_start=make_legendary_pre_start("Salt"),
    )
    task.start()
    end: float = time.time() + 5.0
    while task.status != "Tamamlandı" and time.time() < end:
        time.sleep(0.05)
    assert task.status == "Tamamlandı"


def test_stop_without_handle_reaps_orphans(monkeypatch, tmp_path) -> None:
    """Tutamacsız stop yetimleri biçip Durduruldu yazmalıdır."""
    monkeypatch.setenv("HOME", str(tmp_path))
    calls: list[list[int]] = []
    scans: list[tuple[list[int], bool]] = [([4242], False), ([], False)]
    monkeypatch.setattr(epic_mod, "_find_legendary_holder_pids", lambda app: scans.pop(0))
    monkeypatch.setattr(dm_mod, "reap_pids", lambda pids: calls.append(list(pids)) or len(pids))
    task = DownloadTask(
        name="Yarim",
        source="Epic Games",
        cmd=["true"],
        resume_meta={"platform": "epic", "app_name": "Salt"},
    )
    task.status = "Yarım"
    _, _, _, pre_stop = _rebuild_callbacks(task.resume_meta)
    task.pre_stop = pre_stop
    task.stop()
    assert calls == [[4242]]
    assert task.status == "Durduruldu"


def test_stop_without_handle_keeps_status_on_refusal(monkeypatch, tmp_path) -> None:
    """Biçme başarısızsa durum korunmalıdır."""
    monkeypatch.setenv("HOME", str(tmp_path))
    task = DownloadTask(name="Yarim", source="Epic Games", cmd=["true"])
    task.status = "Yarım"
    task.pre_stop = lambda: False
    task.stop()
    assert task.status == "Yarım"


def test_stop_keeps_completed_status() -> None:
    """Tamamlanan görev stop ile bozulmamalıdır."""
    task = DownloadTask(name="Bitmis", source="Epic Games", cmd=["true"])
    task.status = "Tamamlandı"
    task.stop()
    assert task.status == "Tamamlandı"
