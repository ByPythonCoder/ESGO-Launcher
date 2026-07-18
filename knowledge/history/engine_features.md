# Engine Features
- 2026-07-18: Enforced `esgo_cli.py` type hints, docstrings (10/10 score), and SPDX header. Added memory-bank structure.
- 2026-07-18: Fixed DLL Overrides formatting (changed `,` to `;`) to strictly adhere to Wine standards. Added automatic migration logic for older config strings.
- 2026-07-18: Added `winecfg` support to the game configuration menu using `run_in_game_prefix`, fully supporting `STEAM_COMPAT_DATA_PATH` (Proton) and `WINEPREFIX`.
