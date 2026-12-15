# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""İndirme kalıcılığı (kayıt + geri yükleme) testleri."""

import json
import time

import esgo.core.download_manager as dm_mod
from esgo.core.download_manager import DownloadManager, DownloadTask


def _reset_manager(monkeypatch, path) -> DownloadManager:
    """Singleton'ı izole kayıt dosyasıyla sıfırlar."""
    monkeypatch.setattr(dm_mod, "DOWNLOADS_FILE", str(path))
    DownloadManager._instance = None
    manager = DownloadManager()
    assert manager.get_downloads() == []
    return manager


def _wait_status(manager: DownloadManager, wanted: str, timeout: float = 5.0) -> None:
    """Monitor thread terminal duruma geçene kadar bekler."""
    end: float = time.time() + timeout
    while time.time() < end:
        if any(t.status == wanted for t in manager.get_downloads()):
            return
        time.sleep(0.05)
    raise AssertionError(f"Durum '{wanted}' olmadı: {[t.status for t in manager.get_downloads()]}")


def _wait_file_status(path, wanted: str, timeout: float = 5.0) -> None:
    """Kayıt dosyasına istenen durum yazılana kadar bekler (bellek/disk yarışı için)."""
    import json as _json

    end: float = time.time() + timeout
    while time.time() < end:
        try:
            payload = _json.loads(path.read_text(encoding="utf-8"))
            if any(r.get("status") == wanted for r in payload.get("downloads", [])):
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.05)
    raise AssertionError(f"Dosyada '{wanted}' görülmedi.")


def test_task_dict_roundtrip() -> None:
    """to_dict/from_dict komut ve metayı korumalıdır."""
    task = DownloadTask(
        name="Oyun",
        source="Epic Games",
        cmd=["legendary", "install", "App", "-y"],
        resume_meta={"platform": "epic", "app_name": "App"},
    )
    restored = DownloadTask.from_dict(task.to_dict())
    assert restored.name == "Oyun"
    assert restored.cmd == ["legendary", "install", "App", "-y"]
    assert restored.resume_meta == {"platform": "epic", "app_name": "App"}
    assert restored.process is None
    assert callable(restored.post_check)


def test_unknown_platform_has_no_callbacks() -> None:
    """Bilinmeyen platform metasında callback'ler None olmalıdır."""
    task = DownloadTask(name="X", source="Y", cmd=["true"], resume_meta={"platform": "bilinmez"})
    restored = DownloadTask.from_dict(task.to_dict())
    assert restored.post_check is None
    assert restored.post_install is None


def test_persist_and_reload_completed(monkeypatch, tmp_path) -> None:
    """Tamamlanan görev dosyaya yazılıp yeniden açılışta geri gelmelidir."""
    try:
        manager = _reset_manager(monkeypatch, tmp_path / "downloads.json")
        manager.add_download("Hizli", "Test", ["true"], resume_meta={"platform": "nile", "app_name": "A"})
        _wait_status(manager, "Tamamlandı")
        _wait_file_status(tmp_path / "downloads.json", "Tamamlandı")
        assert (tmp_path / "downloads.json").exists()

        DownloadManager._instance = None
        reloaded = DownloadManager()
        tasks = reloaded.get_downloads()
        assert len(tasks) == 1
        assert tasks[0].name == "Hizli"
        assert tasks[0].status == "Tamamlandı"
        assert tasks[0].cmd == ["true"]
    finally:
        DownloadManager._instance = None


def test_interrupted_reloads_as_pending(monkeypatch, tmp_path) -> None:
    """Yarım kalan kayıt 'Yarım' olarak yüklenmeli, süreçsiz olmalıdır."""
    try:
        path = tmp_path / "downloads.json"
        path.write_text(
            json.dumps({"downloads": [{
                "name": "Yarim", "source": "Epic Games",
                "cmd": ["legendary", "install", "App", "-y"],
                "resume_meta": {"platform": "epic", "app_name": "App"},
                "status": "İndiriliyor", "progress": "45.2%",
                "speed": "1 MiB/s", "eta": "00:01:00", "added_at": "2026-01-01T00:00:00",
            }]}),
            encoding="utf-8",
        )
        monkeypatch.setattr(dm_mod, "DOWNLOADS_FILE", str(path))
        DownloadManager._instance = None
        manager = DownloadManager()
        tasks = manager.get_downloads()
        assert len(tasks) == 1
        assert tasks[0].status == "Yarım"
        assert tasks[0].progress == "45.2%"
        assert tasks[0].process is None
        assert callable(tasks[0].post_check)
    finally:
        DownloadManager._instance = None


def test_remove_and_clear_persist(monkeypatch, tmp_path) -> None:
    """Silme ve temizleme kayıt dosyasına yansımalıdır."""
    try:
        manager = _reset_manager(monkeypatch, tmp_path / "downloads.json")
        first = manager.add_download("Bir", "Test", ["true"])
        manager.add_download("Iki", "Test", ["true"])
        _wait_status(manager, "Tamamlandı")
        assert manager.remove_task(first) is True
        assert manager.remove_task(first) is False
        assert len(manager.get_downloads()) == 1
        assert manager.clear_inactive() == 1
        assert manager.get_downloads() == []
        payload = json.loads((tmp_path / "downloads.json").read_text(encoding="utf-8"))
        assert payload["downloads"] == []
    finally:
        DownloadManager._instance = None


def test_find_task_for_app(monkeypatch, tmp_path) -> None:
    """Aynı oyunun bitmemiş görevi bulunmalı, bitmiş ve boş aramalar None dönmelidir."""
    try:
        manager = _reset_manager(monkeypatch, tmp_path / "downloads.json")
        assert manager.find_task_for_app("") is None
        assert manager.find_task_for_app("Salt") is None
        task = manager.add_download(
            "Celeste", "Epic Games", ["esgo-nonexistent-bin-xyz"],
            resume_meta={"platform": "epic", "app_name": "Salt"},
        )
        assert task.status == "Hata"
        assert manager.find_task_for_app("Salt") is task
        assert manager.find_task_for_app("Other") is None
        done = manager.add_download(
            "Bitmis", "Test", ["true"], resume_meta={"platform": "epic", "app_name": "SaltDone"},
        )
        _wait_status(manager, "Tamamlandı")
        assert done.status == "Tamamlandı"
        assert manager.find_task_for_app("SaltDone") is None
    finally:
        DownloadManager._instance = None


def test_cmdline_is_own_matches() -> None:
    """Yorumlayıcı önekli süreçler eşleşmelidir."""
    from esgo.core.download_manager import _cmdline_is_own

    cmd = ["/home/u/.local/share/esgo/bin/legendary", "install", "Salt", "-y"]
    assert _cmdline_is_own(["python3", "/home/u/.local/share/esgo/bin/legendary", "install", "Salt", "-y"], cmd) is True
    assert _cmdline_is_own(["/home/u/.local/share/esgo/bin/gogdl", "download", "123"], ["/b/gogdl", "download", "123"]) is True


def test_cmdline_is_own_rejects() -> None:
    """Farklı işler ve launcher'ın kendisi eşleşmemelidir."""
    from esgo.core.download_manager import _cmdline_is_own

    cmd = ["/home/u/.local/share/esgo/bin/legendary", "install", "Salt", "-y"]
    assert _cmdline_is_own(["python3", "esgo_cli.py"], cmd) is False
    assert _cmdline_is_own(["python3", "/home/u/.local/share/esgo/bin/legendary", "install", "Other", "-y"], cmd) is False
    assert _cmdline_is_own([], cmd) is False
    assert _cmdline_is_own(["sleep", "30"], ["sleep"]) is False


def test_reap_own_cmd_kills_marked_process() -> None:
    """Aynı komutun yetimi biçilmelidir."""
    import subprocess
    import sys as _sys

    from esgo.core.download_manager import _reap_own_cmd

    marker: str = "ESGO_TEST_MARKER_9f3c"
    cmd: list[str] = [_sys.executable, "-c", "import time; time.sleep(60)", marker]
    proc = subprocess.Popen(cmd, start_new_session=True)
    try:
        assert _reap_own_cmd(cmd) is True
        assert proc.poll() is not None
    finally:
        try:
            proc.kill()
        except OSError:
            pass


def test_start_reaps_matching_orphan() -> None:
    """start() eski yetimi biçip yenisini başlatmalıdır."""
    import subprocess
    import sys as _sys

    marker = "ESGO_TEST_MARKER_7a1e"
    cmd = [_sys.executable, "-c", "import time; time.sleep(60)", marker]
    orphan = subprocess.Popen(cmd, start_new_session=True)
    task = DownloadTask(name="Generic", source="Test", cmd=cmd)
    try:
        task.start()
        assert orphan.poll() is not None
        assert task.is_live()
        assert task.process is not None and task.process.pid != orphan.pid
    finally:
        task.stop()
        try:
            orphan.kill()
        except OSError:
            pass
