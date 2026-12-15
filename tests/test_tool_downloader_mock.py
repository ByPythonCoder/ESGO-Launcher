# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Tool downloader için izole mock testleri.

Ağ ve dosya sistemi tmp_path ile izole edilir; gerçek GitHub API çağrısı yapılmaz.
"""

import hashlib
import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

from esgo.core import tool_downloader


def _fake_assets(names: list[str]) -> list[dict[str, str]]:
    """Sahte GitHub asset listesi oluşturur."""
    return [
        {
            "name": n,
            "browser_download_url": f"https://github.com/fake/repo/releases/download/v1/{n}",
            "digest": f"sha256:{hashlib.sha256(n.encode()).hexdigest()}",
        }
        for n in names
    ]


def test_architecture_filter_x86_picks_correct(tmp_path: Path, monkeypatch) -> None:
    """x86_64 sistemde armdan önce x86 asseti seçilmeli (regression test)."""
    monkeypatch.setattr(tool_downloader, "USER_BIN_DIR", str(tmp_path / "bin"))
    monkeypatch.setattr(tool_downloader.platform, "machine", lambda: "x86_64")

    fake_data = {
        "assets": _fake_assets(
            ["legendary_linux_arm64", "legendary_linux_x86_64", "legendary_macOS_x86_64"]
        )
    }
    fake_json = json.dumps(fake_data).encode()

    # Mock urlopen for API + download
    def fake_urlopen(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = lambda s, *a: False
        if "api.github.com" in url:
            mock_resp.read.return_value = fake_json
        else:
            # download content
            mock_resp.read.return_value = b"fakebinary"
            # for copyfileobj, need file-like
            mock_resp.read.side_effect = None
        # For _download_file we use copyfileobj with response object; need read side
        # Simpler: mock copyfileobj indirectly by patching _download_file
        return mock_resp

    # Patch _download_file to just create file
    def fake_download(url: str, target: str) -> None:
        Path(target).write_bytes(b"fakebinary")

    with patch.object(tool_downloader, "_download_file", side_effect=fake_download):
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            # internal loop: we test via download_tool returns True and picks x86 file name in print?
            # Instead test asset selection directly by inspecting download_url chosen
            # We can capture download_url via fake_download
            captured: dict[str, str] = {}

            def capturing_download(url: str, target: str) -> None:
                captured["url"] = url
                Path(target).write_bytes(b"fakebinary")

            with patch.object(tool_downloader, "_download_file", side_effect=capturing_download):
                # For legendary, is_x86 true, should pick x86_64 not arm64
                # Need to ensure platform.machine mocked as x86_64
                result = tool_downloader.download_tool("legendary")
                # download_tool will create target_path and succeed (no zip)
                assert "legendary_linux_x86_64" in captured["url"]
                assert "arm64" not in captured["url"]


def test_butler_linux_filter(tmp_path: Path, monkeypatch) -> None:
    """Butler için sadece linux assetleri seçilmeli."""
    monkeypatch.setattr(tool_downloader, "USER_BIN_DIR", str(tmp_path / "bin"))
    monkeypatch.setattr(tool_downloader.platform, "machine", lambda: "x86_64")

    fake_data = {
        "assets": _fake_assets(
            ["butler-darwin-amd64.zip", "butler-linux-amd64.zip", "butler-linux-arm64.zip"]
        )
    }
    fake_json = json.dumps(fake_data).encode()

    captured: dict[str, str] = {}

    def fake_download(url: str, target: str) -> None:
        captured["url"] = url
        # Create minimal zip with butler binary
        import zipfile

        with zipfile.ZipFile(target, "w") as zf:
            zf.writestr("butler", b"fakebutler")

    def fake_urlopen(req, timeout=30):
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = lambda s, *a: False
        mock_resp.read.return_value = fake_json
        return mock_resp

    with patch.object(tool_downloader, "_download_file", side_effect=fake_download):
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = tool_downloader.download_tool("butler")
            assert "butler-linux-amd64.zip" in captured["url"]
            assert "darwin" not in captured["url"]


def test_zip_slip_protection(tmp_path: Path) -> None:
    """Zip Slip saldırısı engellenmeli."""
    base = str(tmp_path / "bin")
    # Dizin dışına çıkmaya çalışan member
    assert tool_downloader._safe_zip_member_path(base, "../../etc/passwd") is None
    assert tool_downloader._safe_zip_member_path(base, "butler") is not None
    assert tool_downloader._safe_archive_member_path(base, "../../etc/passwd") is None


def test_sha256_verification(tmp_path: Path) -> None:
    """SHA256 doğrulama helper'ı doğru çalışmalı."""
    f = tmp_path / "payload.bin"
    f.write_bytes(b"hello world")
    expected = "sha256:" + hashlib.sha256(b"hello world").hexdigest()
    assert tool_downloader._verify_sha256(str(f), expected) is True
    assert tool_downloader._verify_sha256(str(f), "sha256:deadbeef") is False


def test_select_asset_picks_x86_and_rejects_arm() -> None:
    """Saf seçim: x86_64'te x86 asseti seçilir, ARM ve imza dosyaları elenir."""
    assets = _fake_assets([
        "legendary_linux_arm64",
        "legendary_linux_x86_64.sha256",
        "legendary_linux_x86_64",
        "legendary_macOS_x86_64",
    ])
    selected = tool_downloader._select_asset(assets, "legendary", "x86_64")
    assert selected is not None
    url, is_zip, is_tar = selected
    assert url.endswith("legendary_linux_x86_64")
    assert is_zip is False and is_tar is False


def test_select_asset_disambiguates_vapor_steamhost() -> None:
    """Aynı repodaki vapor/steamhost assetleri araç adına göre ayrılır."""
    assets = _fake_assets(["vapor_linux_x86_64", "steamhost_linux_x86_64"])
    vapor = tool_downloader._select_asset(assets, "vapor", "x86_64")
    host = tool_downloader._select_asset(assets, "steamhost", "x86_64")
    assert vapor is not None and vapor[0].endswith("vapor_linux_x86_64")
    assert host is not None and host[0].endswith("steamhost_linux_x86_64")
    assert tool_downloader._select_asset(assets, "vapor", "aarch64") is None


def test_missing_digest_aborts_download(tmp_path: Path, monkeypatch) -> None:
    """GitHub assetinde digest yoksa indirme iptal edilir, dosya kurulmaz."""
    monkeypatch.setattr(tool_downloader, "USER_BIN_DIR", str(tmp_path / "bin"))
    monkeypatch.setattr(tool_downloader.platform, "machine", lambda: "x86_64")

    fake_data = {
        "assets": [
            {
                "name": "legendary_linux_x86_64",
                "browser_download_url": "https://github.com/fake/repo/releases/download/v1/legendary_linux_x86_64",
            }
        ]
    }
    fake_json = json.dumps(fake_data).encode()

    def fake_download(url: str, target: str) -> None:
        Path(target).write_bytes(b"fakebinary")

    def fake_urlopen(req, timeout=30):
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = lambda s, *a: False
        mock_resp.read.return_value = fake_json
        return mock_resp

    with patch.object(tool_downloader, "_download_file", side_effect=fake_download):
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = tool_downloader.download_tool("legendary")
            assert result is False
            bin_dir = tmp_path / "bin"
            assert not (bin_dir / "legendary").exists()
            assert list(bin_dir.iterdir()) == []
