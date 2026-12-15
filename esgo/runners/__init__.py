# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Çalıştırıcılar ve Uyumluluk Katmanları Paketi (Runners).

Proton/Wine bulma, Winetricks bileşen yönetimi ve oyun süreçlerini (GameScope, MangoHud,
Bubblewrap sandbox, Wine/Proton) yürüten motor bileşenlerini barındırır.
"""

from esgo.runners.executor import GameExecutor
from esgo.runners.proton_finder import ProtonFinder
from esgo.runners.winetricks_mgr import WinetricksManager

__all__ = ["GameExecutor", "ProtonFinder", "WinetricksManager"]
