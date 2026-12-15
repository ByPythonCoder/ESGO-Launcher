# Tech Context: ESGO Launcher

## Teknolojiler ve Bağımlılıklar

* **Programlama Dili:** Python 3.10+ (Sistem ve venv: Python 3.14.10 — 2026-12-15 itibarıyla doğrulandı)
* **Temel Kütüphaneler (venv, 2026-10-01 güncel):**
  * `psutil==7.2.2`: Süreç yönetimi, PID/SID kontrolleri ve yetim süreç tespiti (güncel, değişiklik yok).
  * `PyInstaller==6.22.3` + `pyinstaller-hooks-contrib==2026.8` + `altgraph==0.17.5` + `packaging==26.3` + `setuptools==84.0.0` + `pip==26.2.1`: build zinciri.
  * `pytest==9.1.1` (+ `pluggy==1.6.0`, `iniconfig==2.3.0`, `pygments==2.21.0`): Birim ve entegrasyon testleri (önceden venv içinde eksikti, eklendi).
  * `mypy==2.4.1`: yalnızca geliştirme aracı (2026-12-15'te Rule 1/5 ile eklendi); kod tabanı tabanı ~102 hata, CI'da bilgilendirme amaçlı raporlanır.
  * Bağımlılık bildirimleri pinli dosyalarda: `requirements.txt` (runtime), `requirements-build.txt` (PyInstaller), `requirements-dev.txt` (pytest+mypy); `pyproject.toml` yalnızca mypy yapılandırmasını içerir.
  * `pathlib`: Standart ve tip güvenli dosya yolu manipülasyonu (`os.path.join` yalnızca 2 noktada kaldı: `cli/installed_games.py:80`, `core/tool_downloader.py:381` — 2026-12-15 denetimi).
  * `dataclasses`, `json`, `subprocess`, `shlex`, `threading`, `signal`: Standart kütüphane araçları.
  * `pytest`: Birim ve entegrasyon testleri (tests/ dizini Aşama 5 ile eklendi).
  * `PyInstaller`: Tekil çalıştırılabilir Linux binary paketi üretimi (`dist/esgo`).

## Python 3.14 Uyumluluğu

* Tüm `from typing import List, Dict, Optional, Tuple, Set` kullanımları Python 3.9+ built-in generics (`list[str]`, `dict[str, object]`, `X | None`) ile değiştirilebilir.
* `typing.Any` kullanımı kural ihlali — somut tipler veya `TypedDict`/`Protocol` ile değiştirilmeli.
* PyInstaller build konfigürasyonu `esgo.spec` içinde tanımlıdır.

## Entegre Edilen Harici Araçlar

### Oyun Başlatma & Uyumluluk
* `wine` / `wine64` / `wineserver` / `wineboot`
* `proton` (Steam Proton, GE-Proton, Proton-CachyOS)
* `umu-run` (Unified Linux Wine Game Launcher / Steam Linux Runtime)
* `winetricks` (Prefix bileşen yöneticisi)

### Oyun İndirme & Hesap Yönetimi
* `legendary` (Epic Games CLI) — `~/.local/share/esgo/bin/legendary`
* `gogdl` (GOG Downloader CLI) — `~/.local/share/esgo/bin/gogdl`
* `nile` (Amazon Games CLI) — `~/.local/share/esgo/bin/nile`
* `butler` (Itch.io CLI) — `~/.local/share/esgo/bin/butler`
* `vapor` (Steam CLI) + `steamhost` (DRM helper) — `~/.local/share/esgo/bin/`

### Performans & İzolasyon Araçları
* `mangohud`, `gamemoderun`, `gamescope` — wrapper komutları
* `taskset` — CPU çekirdek sabitleme
* `firejail`, `bwrap` — korumalı alan izolasyonu

## Dizin Standartları (XDG)

| Kategori | Yol |
|---------|-----|
| Yapılandırma | `~/.config/esgo/` (config.json, installed_games.json, stats.json, presets.json) |
| Aktif oyun PID dosyaları | `~/.config/esgo/active/*.pid.json` |
| Araçlar & Binary'ler | `~/.local/share/esgo/bin/` |
| Loglar | `<download_path>/.logs/` veya `~/.config/esgo/logs/` |
| Yedekler | Kaynak dosyanın yanındaki `backups/` alt klasörü |

Yollar `esgo/core/xdg.py` üzerinden çözülür; `XDG_CONFIG_HOME` / `XDG_DATA_HOME` mutlak değerleri varsayılanları ezer (boş/göreli değerler yok sayılır).

## Test & Lint Araçları

```bash
# Birim testleri (0 hata hedefi)
python -m pytest tests/ -v --tb=short

# Statik tip kontrolü
python -m mypy esgo/ --ignore-missing-imports

# PyInstaller binary build
bash build.sh
```

## Build Akışı

```
esgo.spec (PyInstaller konfigürasyonu)
  → PyInstaller → dist/esgo (tekil çalıştırılabilir)
  → build.sh (tüm adımları orkestre eder)
```

