# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""Log dizin birleşimi ve görüntüleyici testleri."""

import os

import esgo.core.logger as logger_mod
from esgo.cli.logs_menu import _candidate_log_dirs, _iter_log_files, _tail_lines


def _reset_logger_state():
    """Logger tekil durumunu test sonu temizliği için saklar."""
    was_setup: bool = bool(getattr(logger_mod._logger, "_is_setup", False))
    return was_setup


def test_log_dir_is_xdg(monkeypatch, tmp_path) -> None:
    """Oturum log dizini her zaman XDG altında olmalıdır."""
    monkeypatch.setenv("HOME", str(tmp_path))
    logger_mod._LOG_DIR_CACHE = None
    for h in list(logger_mod._logger.handlers):
        try:
            h.close()
        except OSError:
            pass
        logger_mod._logger.removeHandler(h)
    if hasattr(logger_mod._logger, "_is_setup"):
        delattr(logger_mod._logger, "_is_setup")
    try:
        path: str = logger_mod._get_log_dir()
        assert path == str(tmp_path / ".config" / "esgo" / "logs")
        logger_mod.setup_logger()
        assert os.path.isfile(os.path.join(path, "esgo_session.log"))
    finally:
        logger_mod._LOG_DIR_CACHE = None
        for h in list(logger_mod._logger.handlers):
            try:
                h.close()
            except OSError:
                pass
            logger_mod._logger.removeHandler(h)
        if hasattr(logger_mod._logger, "_is_setup"):
            delattr(logger_mod._logger, "_is_setup")
        _reset_logger_state()


def test_candidate_dirs_exist(monkeypatch, tmp_path) -> None:
    """Aday dizinler mevcut olmalı ve XDG'yi içermelidir."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".config" / "esgo" / "logs").mkdir(parents=True)
    dirs = _candidate_log_dirs()
    assert str(tmp_path / ".config" / "esgo" / "logs") in dirs
    assert all(os.path.isdir(d) for d in dirs)


def test_iter_and_tail(monkeypatch, tmp_path) -> None:
    """Planted log listelenip kuyruğu okunmalıdır."""
    monkeypatch.setenv("HOME", str(tmp_path))
    logdir = tmp_path / ".config" / "esgo" / "logs"
    logdir.mkdir(parents=True)
    target = logdir / "sample.log"
    target.write_text("\n".join(f"satir{i}" for i in range(1, 51)), encoding="utf-8")
    files = _iter_log_files()
    assert any(p == str(target) for _m, p, _s in files)
    tail = _tail_lines(str(target), 10)
    assert len(tail) == 10
    assert tail[-1] == "satir50"
    assert _tail_lines(str(tmp_path / "yok.log"))[0].startswith("[HATA]")
