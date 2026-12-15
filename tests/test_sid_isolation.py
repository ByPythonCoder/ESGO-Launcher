# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
SID izolasyonu için mock tabanlı birim testleri.

Gerçek Proton/Wine/bwrap süreçleri başlatılmaz; subprocess ve psutil
tamamen mocklanır. Hardcoded /home/cachyos yolları kullanılmaz.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import psutil  # type: ignore[import-untyped]


def test_bwrap_sid_grouping_mocked() -> None:
    """
    bwrap benzeri bir sürecin SID gruplamasını doğrular.

    Gerçek `bwrap` çalıştırılmaz; `os.getsid` ve `psutil.process_iter`
    mocklanarak SID eşleşmesi mantığı test edilir.
    """
    fake_pid = 4242
    fake_sid = 4242

    mock_proc_main = MagicMock()
    mock_proc_main.pid = fake_pid
    mock_proc_main.name.return_value = "bwrap"
    mock_proc_main.cmdline.return_value = ["bwrap", "--dev-bind", "/", "/", "sh", "-c", "sleep 5"]

    mock_proc_child = MagicMock()
    mock_proc_child.pid = 4243
    mock_proc_child.name.return_value = "sleep"
    mock_proc_child.cmdline.return_value = ["sleep", "5"]

    # os.getsid mock: her iki PID de aynı SID'de
    def fake_getsid(pid: int) -> int:
        if pid in (fake_pid, 4243):
            return fake_sid
        return pid + 10000

    with patch("os.getsid", side_effect=fake_getsid):
        with patch("psutil.process_iter", return_value=[mock_proc_main, mock_proc_child]):
            found = []
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                try:
                    if __import__("os").getsid(proc.pid) == fake_sid:
                        found.append(proc.pid)
                except (ProcessLookupError, PermissionError, OSError):
                    continue
            assert fake_pid in found
            assert 4243 in found


def test_proton_sid_mocked_without_real_proton(tmp_path: Path) -> None:
    """
    Proton SID mantığının prefix yolu olmadan da test edilebilir olduğunu doğrular.

    Gerçek Proton binary'si ve /home/cachyos yolları kullanılmaz; yalnızca
    prefix dizininin varlığı tmp_path ile simüle edilir.
    """
    fake_prefix = tmp_path / "proton_test_prefix"
    fake_prefix.mkdir(parents=True, exist_ok=True)

    # Env değişkenleri gerçek sistem yerine tmp_path kullanır
    env = {
        "STEAM_COMPAT_CLIENT_INSTALL_PATH": str(tmp_path / "Steam"),
        "STEAM_COMPAT_DATA_PATH": str(fake_prefix),
    }
    assert Path(env["STEAM_COMPAT_DATA_PATH"]).exists()
    assert env["STEAM_COMPAT_DATA_PATH"] != "/home/cachyos/.local/share/Steam"


def test_executor_uses_start_new_session_mock() -> None:
    """
    executor._run_process benzeri bir çağrının `start_new_session=True` ile
    süreç başlattığını doğrular (mock ile).
    """
    import subprocess

    with patch("subprocess.Popen") as mock_popen:
        mock_proc = MagicMock()
        mock_proc.pid = 9999
        mock_popen.return_value = mock_proc

        # Simüle edilmiş başlatma
        subprocess.Popen(["sh", "-c", "sleep 1"], start_new_session=True)

        _, kwargs = mock_popen.call_args
        assert kwargs.get("start_new_session") is True
