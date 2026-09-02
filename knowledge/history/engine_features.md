# Engine Features
- 2026-08-31: Proton kaynağı GE-Proton + akıllı güncelleme
  - Modül: `esgo/core/tool_downloader.py:30,188`
  - Değişiklik: `proton` reposu `CachyOS/proton-cachyos` → `GloriousEggroll/proton-ge-custom` (GE-Proton11-6 tar.gz, aarch64/x86_64); indirme artık `tag_name` ile `.version` dosyasında sürüm takibi yapıp zaten güncelse atlar, `force=True` ile zorla yeniler.

- 2026-08-31: Level 3 Pathlib/XDG Modernizasyonu — Faz 1 (kritik modüller)
  - Modüller: `esgo/core/config.py`, `esgo/core/file_utils.py`, `esgo/core/library.py`, `esgo/core/logger.py`, `esgo/core/game_tracker.py`, `esgo/cli/dead.py`, `esgo/cli/installed_games.py`, `esgo/cli/winetricks_menu.py`
  - Değişiklikler: `tool_downloader.py` supply chain: `USER_BIN_DIR` pathlib, `_verify_sha256` GitHub digest doğrulaması, link/mimari filtre mock testleri (4 test).
  - Değişiklikler: `build.sh` stabilite iyileştirmesi (set -euo pipefail, venv doğru binary, esgo.spec korunması, hiddenimports=['psutil'], smoke test) + binary 12M doğrulandı.
  - Değişiklikler: `launch_game` 420→268→187 satıra düşürüldü (`_build_base_command`, `_setup_logging_file`, `_apply_epic_wrapper` eklendi) (`_validate_exe`, `_resolve_proton_prefix`, `_configure_launch_env` helperları); `edit_game_ui` 242→93 satıra bölündü (`_apply_preset_to_game`, `_select_launch_method`, `_edit_dll_overrides`, `_edit_compat_menu` helperları); Small Function Rule uyumu.
  - Değişiklikler: XDG `CONFIG_DIR/GAMES_FILE` ve log dizinleri `pathlib.Path` ile kuruldu; `os.path.join` → `Path(...) / ...` (kritik 12+ nokta); `_DANGEROUS_DELETE_TARGETS` Path.resolve ile; 11 test hâlâ 0 hata.

- 2026-08-30: AI_GUIDELINES v2026.1 Uyumlaştırma — Faz 1-2 (Tip Güvenliği, Dokümantasyon, Test Altyapısı, Sinyal)
  - Modüller: `esgo/cli/downloads.py`, `esgo/cli/main_menu.py`, `esgo/cli/platform_management.py`, `esgo/cli/presets_menu.py`, `esgo/cli/settings.py`, `esgo/cli/stats_menu.py`, `esgo/cli/winetricks_menu.py`, `esgo/core/game_tracker.py`, `esgo/core/presets_manager.py`, `esgo/core/stats.py`, `esgo/core/tool_downloader.py`, `esgo/platforms/*`, `esgo/runners/executor.py`, `tests/`
  - Değişiklikler: 7 CLI modülüne SPDX header + 8/10 modül docstring eklendi; `Any` → `object`/`list[dict[str, object]]` tip modernizasyonu (12+ dosya); `Popen[Any]` → `Popen[bytes]`; `SIGINT` handler `executor._sigterm_handler` ile birleştirildi; `tests/` izole pytest altyapısı (11 test, tmp_path, mock) kuruldu ve ad-hoc hardcoded `/home/cachyos` testleri kaldırıldı.
- 2026-07-18: Enforced `esgo_cli.py` type hints, docstrings (10/10 score), and SPDX header. Added memory-bank structure.
- 2026-07-18: Fixed DLL Overrides formatting (changed `,` to `;`) to strictly adhere to Wine standards. Added automatic migration logic for older config strings.
- 2026-07-18: Added `winecfg` support to the game configuration menu using `run_in_game_prefix`, fully supporting `STEAM_COMPAT_DATA_PATH` (Proton) and `WINEPREFIX`.
- 2026-08-14: Native Proton / umu-run Başlatma Sistemi Seçeneği
  - Modüller: `esgo/core/config.py`, `esgo/models/game_model.py`, `esgo/cli/settings.py`, `esgo/cli/installed_games.py`, `esgo/runners/executor.py`, `esgo/core/translations.py`
  - Özellik: Kullanıcılar artık oyunları başlatırken "Native Proton" veya "umu-run" seçebilir. Global ayarlar menüsünden (seçenek 8) ve oyun düzenleme menüsünden (seçenek B) yapılandırılabilir. umu-run, oyunları Steam Linux Runtime konteynırında izole bir şekilde çalıştırır. Oyun özelindeki ayar boşsa global ayar kullanılır.
