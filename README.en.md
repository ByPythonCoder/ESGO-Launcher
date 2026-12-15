# ESGO Launcher

**Language:** [Türkçe](README.md) | English

**A multi-platform game launcher from a single terminal.** Manage your
Epic, GOG, Amazon Games, itch.io and Steam libraries through ESGO;
configure and launch games with Wine/Proton, track downloads in the
background, and gather installed games in a single list.

ESGO uses each platform's community tool (legendary, gogdl, nile,
butler, vapor) and downloads and updates these tools on your behalf.
Without installing any proprietary launcher, it logs you in, lists
games, downloads, verifies and launches them.

## Platforms and Tools

| Platform | Tool | Notes |
|---|---|---|
| Epic Games | [Legendary](https://github.com/derrod/legendary) | Login, list, install, verify |
| GOG | [gogdl](https://github.com/Heroic-Games-Launcher/heroic-gogdl) | Heroic's GOG downloader |
| Amazon Games | [Nile](https://github.com/imLinguin/nile) | |
| itch.io | [Butler](https://itch.io/docs/butler/) | Library via API key |
| Steam | [Vapor](https://github.com/ByPythonCoder/vapor) | CLI built on the Aurora engine; DRM games via the `steamhost` helper |
| Wine / Proton | Soda, Proton-GE | Prefix-managed launching |

All tools are downloaded with `esgo update-tools` into
`~/.local/share/esgo/bin/` (or `$XDG_DATA_HOME/esgo/bin`) and their
versions are tracked.

## Highlights

- **Single library:** Games from every platform in one list; import
  installed games into ESGO with a single action.
- **Download manager:** Background download queue, persistence
  (an interrupted download resumes where it left off), pause/delete.
- **Launching:** Per-game prefix, Wine/Proton selection, MangoHud,
  GameMode, Gamescope, virtual desktop, DLL overrides and more.
- **Steam submenus:** Achievements, cloud saves
  (list/sync/delete), friends, store search, sending messages and
  redeeming product keys.
- **Health check:** `esgo doctor` audits the installation, tools
  and paths.
- **Help system:** Option guide via `esgo help <topic>`.
- **Log viewer:** Quick access to game and download logs from the menu.
- **Kill management:** List/terminate games started by ESGO.

## Installation

### Prebuilt Binary (recommended)

Download the `esgo` binary from the Releases page and run it. On
first launch, configure the settings (download directory, prefix
directory, etc.); then download the platform tools with
`esgo update-tools`.

### Building from Source

```sh
git clone https://github.com/ByPythonCoder/ESGO-Launcher.git
cd ESGO-Launcher
./build.sh          # produces dist/esgo with venv + PyInstaller
./dist/esgo --help
```

> Building from source requires Python 3.10+ and `venv`; `build.sh`
> installs PyInstaller and psutil into the venv for you.

## Quick Start

```sh
esgo                  # interactive main menu
esgo update-tools     # download/update all platform tools
esgo doctor           # installation health check
```

Platform flow (e.g. for Steam):

1. Main menu → **Platform Management** → pick a platform (e.g. **5) Steam**)
2. **Log in** — for Steam, vapor opens in the terminal; type your
   password or scan the QR code with the Steam mobile app.
3. **List games in library** → download the game you want
4. **Import installed games into ESGO** → the game lands in your main list

Note: The Steam session is shared with the Aurora GUI; signing in
on one shows you as signed in on the other. When launching games,
the `steamhost` helper must sit next to vapor
(`update-tools steamhost` downloads it too); otherwise DRM games
launch by opening the official Steam client.

## Commands

| Command | Description |
|---|---|
| `esgo run <game>` | Launches the specified game (ID or name) |
| `esgo menu <game>` | Opens a game's action menu directly |
| `esgo list` | Lists every game in the library with numbers |
| `esgo add` | Manual add-game wizard for a new game |
| `esgo setting <game>` | Edits a game's settings |
| `esgo settings` | ESGO general settings |
| `esgo uninstall <game>` | Removes a game from the library and disk |
| `esgo verify <game>` | File integrity verification (Epic for now) |
| `esgo downloads` | Download manager menu |
| `esgo logs` | Log viewer menu |
| `esgo kill` | List/terminate running games |
| `esgo doctor` | Health check for installation, tools and paths |
| `esgo update-tools [tool]` | Download/update tools (no argument: all) |
| `esgo epic \| gog \| amazon \| itch \| steam` | Platform shortcuts (`--login`, `--logout`, `--list`, `--import`) |
| `esgo help [topic]` | Command/topic help |
| `esgo dead` | (under development) |

Examples for platform shortcuts:

```sh
esgo epic --login
esgo gog --list
esgo update-tools vapor steamhost
```

## Development

Project structure:

```
esgo/
├── cli/          # menus and platform management presentation
├── core/         # config, library, download_manager, tool_downloader, i18n...
├── platforms/    # BasePlatform adapters: epic, gog, nile, itch, steam
├── runners/      # launching (executor), proton discovery, winetricks
└── models/       # GameEntry data model
```

- Tests: `./venv/bin/python -m pytest` (122 tests)
- Build: `./build.sh` → `dist/esgo` (single-file PyInstaller binary)
- Before contributing, read the rules in `AI_GUIDELINES.md`.

## Note

ESGO is an independent project; it is not affiliated with Epic
Games, GOG, Amazon, itch.io or Valve. This project is developed
amateurishly with AI assistance; since it is tested by a single
person, issues may occur on different distributions. For bug
reports: Telegram https://t.me/SadeceNormalBiri
