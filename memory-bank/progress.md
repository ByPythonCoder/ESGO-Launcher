# Progress: ESGO Launcher

## Tamamlanan Özellikler ve Geliştirmeler
* [x] `esgo_cli.py` komut satırı ayrıştırma ve yönlendirme optimizasyonu.
* [x] Epic Games (`legendary`), GOG (`gogdl`), Amazon (`nile`), Itch.io (`butler`) entegrasyonları.
* [x] Native Proton ve `umu-run` (Steam Linux Runtime) başlatma yöntemi desteği.
* [x] PID/SID tabanlı oyun süreci ve yetim (orphan) süreç takip sistemi.
* [x] Güvenli dosya yedekleme (`create_file_backup`) ve atomik JSON kaydetme (`safe_json_save`).
* [x] Winetricks paket yönetimi ve yeni prefixlerde otomatik `wineboot` başlatma.
* [x] Çok dilli destek (Türkçe / İngilizce).
* [x] `AI_GUIDELINES.md` anayasasının oluşturulması.

## AI_GUIDELINES Uyum Süreci

* [x] **Aşama 1 (Level 0):** Memory Bank ve dokümantasyon bütünlüğü — Antigravity tarafından zenginleştirildi (2026-08-26).
* [x] **Aşama 2 (Level 1-2):** Tüm `esgo/` Python dosyalarında SPDX ve telif başlıkları mevcut. ✅ (2026-08-30: 7 eksik eklendi)
* [x] **Aşama 3 (Level 1-2):** Sessiz `except` temizliği, `Any` kaldırma, tip güvenliği. ✅ (2026-08-30: `installed_games` 4 nokta + 12 dosya Any→object)
* [x] **Aşama 4 (Level 0-2):** 8-10/10 fonksiyon ve sınıf docstringleri. ✅ (2026-08-30: 4 modül + downloads/main_menu)
* [x] **Aşama 5 (Level 2):** `tests/` dizini, pytest izolasyonu, 0 hata doğrulaması. ✅ (2026-08-30: 11 test passed)
* [x] **Aşama 5b (Level 1-2):** SIGINT/SIGTERM graceful shutdown ✅
* [x] **Bakım (2026-10-01):** Kullanılan Python yazılımları güncellendi — venv Python 3.14.7 ile onarıldı, `PyInstaller→6.22.3`, `hooks-contrib→2026.8`, `setuptools→84.0.0`, `packaging→26.3`, `pip→26.2.1`, `pytest→9.1.1` (kod değişikliği yok).
* [x] **Epic import (2026-10-01, LEVEL 1):** Harf duyarsız exe eşleşmesi (`installed_games.py`); Witcher 3 içe aktarıldı, `pytest 20 passed`.
* [ ] **Aşama 6 (Level 3):** 100+ satırlık monolitik fonksiyonların güvenle modülerleştirilmesi (ayrı onay gerekli).

## Bilinen Sorunlar / Teknik Borç

| Dosya | Sorun | Öncelik | Durum |
|-------|-------|---------|-------|
| `cli/installed_games.py` | 5 adet `except Exception: pass` sessiz yutma | Yüksek | ✅ 2026-08-30 düzeltildi |
| 12+ dosya | `from typing import Any` — somut tipler kullanılmalı | Orta | ✅ 2026-08-30 `object` ile değiştirildi |
| Kök dizin | 3 ad-hoc test scripti — hardcoded path, pytest uyumsuz | Yüksek | ✅ 2026-08-30 silindi, `tests/` kuruldu |
| `cli/installed_games.py` | `edit_game_ui` 242→94 (helperlar) | Düşük | ✅ 2026-08-31 tamam |
| `runners/executor.py` | `launch_game` 420→187 (6 helper: _validate_exe, _resolve_proton_prefix, _configure_launch_env, _build_base_command, _setup_logging_file, _apply_epic_wrapper) | Yüksek | ✅ Faz 2 tamam (Rule 10 iyileşme, <100 için ek iterasyon planlı) |

| Tüm esgo/ | `os.path.join` → `pathlib.Path` (60 kalan) | Düşük | 🔄 Faz 1 tamam (7 dosya), Faz 2 bekliyor |
| Tüm esgo/ | `mypy` CI ve `pathlib` tam geçişi | Düşük | ⏳ Planlandı |

## Doğrulama Durumu (2026-10-01)

```
venv/bin/python -m pytest tests/ -v → 20 passed (0 error) ✅
venv/bin/python -m py_compile      → esgo/ tamamı syntax OK ✅
venv/bin/python -c "import psutil" → 7.2.2 ✅
venv/bin/pyinstaller --version     → 6.22.3 ✅
mypy                               → kurulu değil, atlandı (yeni bağımlılık eklenmedi) ⚠️
```

## Sonraki Onay Gerektiren Adımlar

* `os.path.join` → `pathlib.Path` toplu modernizasyonu (Level 3, multi-module)
* `executor.py` / `installed_games.py` monolitik fonksiyon bölünmesi (Level 4, mimari)

