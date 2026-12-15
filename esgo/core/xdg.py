# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
XDG Base Directory Çözümleme Modülü.

ESGO'nun tüm kullanıcı dizin yolları (`~/.config/esgo`, `~/.local/share/esgo`
ve türevleri) bu tek modülden çözülür. `XDG_CONFIG_HOME` / `XDG_DATA_HOME`
ortam değişkenleri mutlak yol içeriyorsa esas alınır; boş veya göreli değerler
XDG belirtimine uygun olarak yok sayılır ve varsayılanlar kullanılır.

Sorumluluk: Yalnızca yol çözümleme. Modül başka ESGO modülüne bağımlı değildir
(yaprak modül); bu sayede logger dahil her katman döngüsel bağımlılık olmadan
kullanabilir.

Not: Steam (`~/.local/share/Steam`), Legendary (`~/.config/legendary`) gibi
harici araçların dizinleri bu modülün dışında kalır; onlar ilgili araçların
kendi düzenleridir.
"""

import os
from pathlib import Path
from typing import Mapping, Optional


def _base_dir(env: Mapping[str, str], var: str, default_suffix: str) -> Path:
    """
    Ortam değişkeninden XDG temel dizinini çözer.

    Args:
        env: Okunacak ortam değişkenleri eşlemesi.
        var: XDG değişken adı (`XDG_CONFIG_HOME` veya `XDG_DATA_HOME`).
        default_suffix: Değişken yok/geçersizse ev dizinine eklenecek ön ek
            altı yol (örn. `.config`).

    Returns:
        Mutlak temel dizin yolu.
    """
    raw = env.get(var, "")
    if raw:
        candidate = Path(raw).expanduser()
        if candidate.is_absolute():
            return candidate
    return Path.home() / default_suffix


def config_home(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    Kullanıcı yapılandırma temel dizinini döndürür (`$XDG_CONFIG_HOME` veya `~/.config`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak yapılandırma temel dizini.
    """
    return _base_dir(os.environ if env is None else env, "XDG_CONFIG_HOME", ".config")


def data_home(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    Kullanıcı veri temel dizinini döndürür (`$XDG_DATA_HOME` veya `~/.local/share`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak veri temel dizini.
    """
    return _base_dir(os.environ if env is None else env, "XDG_DATA_HOME", ".local/share")


def esgo_config_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    ESGO yapılandırma dizinini döndürür (`<config_home>/esgo`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak ESGO yapılandırma dizini.
    """
    return config_home(env) / "esgo"


def esgo_data_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    ESGO veri dizinini döndürür (`<data_home>/esgo`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak ESGO veri dizini.
    """
    return data_home(env) / "esgo"


def esgo_bin_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    ESGO platform araçlarının kurulduğu dizini döndürür (`<esgo_data_dir>/bin`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak araç dizini.
    """
    return esgo_data_dir(env) / "bin"


def esgo_log_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    ESGO oturum log dizinini döndürür (`<esgo_config_dir>/logs`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak log dizini.
    """
    return esgo_config_dir(env) / "logs"


def applications_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    Masaüstü kısayolları dizinini döndürür (`<data_home>/applications`).

    Args:
        env: Okunacak ortam eşlemesi; `None` ise süreç ortamı kullanılır.

    Returns:
        Mutlak applications dizini.
    """
    return data_home(env) / "applications"
