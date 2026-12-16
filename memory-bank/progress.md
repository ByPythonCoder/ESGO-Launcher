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
* [x] **İnceleme + Level 0 temizlik (2026-12-15):** Kapsamlı inceleme yapıldı; kökteki ilgisiz `index.html` (1fichier sayfası, ilk commit'ten beri) kaldırıldı, memory-bank güncel duruma senkronlandı (95 test, Python 3.14.10, Steam belgeleri). Sıralı yol haritası `activeContext.md` ve `engine_features.md`'de (kod değişikliği yok).
* [x] **Adım 2 — sessiz `except`/`pass` denetimi (2026-12-15, LEVEL 3):** 7 modülde 17 nokta; `BaseException` sıfırlandı, kalan `pass`'ler belgeli kasıtlı fallback'ler. `pytest 95 passed` ✅ (bkz. `knowledge/history/bug_fixes.md`).
* [x] **Adım 3 Faz A+B — merkezî process katmanı (2026-12-15, LEVEL 4 onaylı):** `core/process_runner.py` eklendi (`run_capture`/`run_inherit`, string komut reddi, istisna yayılımı); `steam.py` pilot geçişi (15 nokta) + yamalar yönlendirildi. `pytest 102 passed` ✅ (bkz. `knowledge/history/engine_features.md`). Faz C (26 nokta) ve Faz D (5 `Popen`) sırada.
* [x] **Adım 3 Faz C — kalan geçişler (2026-12-15, LEVEL 3):** epic/nile/itch/gog/winetricks/zenity/executor-kısa 26 nokta daha runner'da; doğrudan `subprocess.run` yalnızca `process_runner.py`'de. `pytest 102 passed` ✅ (bkz. `knowledge/history/engine_features.md`). Faz D (5 `Popen`) ayrı onay bekliyor.
* [x] **Adım 3 Faz D — ince spawn katmanı (2026-12-15, LEVEL 4 onaylı):** `spawn_bytes`/`spawn_text_stream` eklendi; executor 4 + download_manager 1 `Popen` noktası taşındı. Tüm subprocess çağrıları artık yalnızca `process_runner.py`'de. `pytest 109 passed` ✅ (bkz. `knowledge/history/engine_features.md`).
* [x] **Madde 9A — `download_tool` bölme (2026-12-15, LEVEL 4 planı):** 262→82 satır, 6 yardımcı; davranış korundu. `pytest 111 passed` ✅ (bkz. `knowledge/history/engine_features.md`). 9B–9E paketleri sırada.
* [x] **Madde 9B — executor prefix ikizleri (2026-12-15, LEVEL 4 planı):** Ortak kuyruk `_run_and_log_prefix_process`'te birleşti; sahte süreçli 3 yeni test (daha önce testsizdi). `pytest 114 passed` ✅
* [x] **Madde 9C — `esgo_cli.main` bölme (2026-12-15, LEVEL 4 planı):** 365→99 satır; `_build_parser` + 10 komut handler'ı (aynı dosya). `--help` smoke matrisi (19 komut) + `pytest 114 passed` ✅
* [x] **Madde 9D — `launch_game`/`_run_process` bölme (2026-12-15, LEVEL 4 planı):** 233→102 ve 222→128 satır; 11 yardımcı çıkarıldı, iki küçük kapıyla doğrulandı. `pytest 114 passed` ✅ (bilinen flaky indirme testi tekrarında yeşil)
* [x] **Madde 9E — menü fonksiyonları + Madde 9 tamamlandı (2026-12-15, LEVEL 4 planı):** `menu_settings` 119→41, `_manage_platform` 148→37, `_game_actions_menu` 115→~35. `pytest 114 passed` ✅. Kalan büyükler (gelecek aday): `_cleanup_orphans` 137, itch `get_games` 102 vb.
* [x] **Prefix temizleme/zorla kapatma düzeltmeleri (2026-12-15, LEVEL 3):** Sinyal işleyici geri yükleme, prefixclear doğrulama-sırası, `_cleanup_orphans` TERM zarfı; 8 yeni test. `pytest 122 passed` ✅, mypy 93 (executor temiz).
* [x] **İlk CI koşusu düzeltmeleri (2026-12-15, LEVEL 1-2):** Ortama bağımlı verify testi izole edildi; eksik `Optional` importu (≤3.13 koleksiyon hatası) tamamlandı. 3.10.22 + 3.14 taze ortamlarda `pytest 122 passed` ✅ (bkz. `knowledge/history/bug_fixes.md`).
* [x] **Test izolasyonu düzeltmesi (2026-12-15, LEVEL 2):** `test_import_all` mock eksikliği kullanıcı kütüphanesini eziyordu; kütüphane yedekten geri yüklendi (5 oyun), `tests/conftest.py` ile tüm kullanıcı dosyaları test başına izole edildi. Sağ özet doğrulamasıyla koşu sonrası dosyalar değişmiyor ✅
* [x] **Steam listesi filtre düzeltmesi (2026-12-16, LEVEL 1-2):** vapor `list` çıktısındaki tool/video/demo kayıtları (Dedicated Server'lar) `kind` alanıyla eleniyor; liste 209→49 kayıt. `pytest 123 passed` ✅
* [x] **Özel kütüphane doğrulama düzeltmesi (2026-12-16, LEVEL 2):** `get_installed_games` indirme dizini manifestlerini de birleştiriyor; `--library` kurulumları artık doğrulanıyor ve içe aktarılabiliyor. `pytest 124 passed` ✅
* [x] **Steam kütüphane kaydı düzeltmesi (2026-12-16, LEVEL 2):** ESGO, kurulum/başlatma öncesi indirme dizinini `libraryfolders.vdf`'ye yedekli kaydediyor; kayıtlı olmayan kütüphane oyunları artık başlatılabiliyor. `pytest 127 passed` ✅
* [x] **Steam Cloud/anti-cheat politikası (2026-12-16, LEVEL 2):** Oyun/genel cloud politikası + anti-cheat kabul bayrağı başlatmaya bağlandı; exit-2 yönlendirme metni eklendi. Anomaly Agent `no-cloud` uygulandı (dry-run doğrulandı). `pytest 132 passed` ✅
* [x] **Steam Proton build seçimi (2026-12-16, LEVEL 2):** Oyun başına `--proton` bayrağı (CLI ayarı + exit-2 bilinmeyen build yönlendirmesi) eklendi. `pytest 136 passed` ✅
* [x] **Adım 4 — bağımlılık pinleme + CI + mypy hazırlığı (2026-12-15, LEVEL 2-3):** Pinli `requirements*.txt`, `[tool.mypy]` yapılandırması, GitHub CI (test 3.10/3.14 + bilgilendirme mypy işi), `build.sh` pinli kurulum. mypy tabanı: 102 hata (yeni modül temiz). Taze venv doğrulaması ✅ (bkz. `knowledge/history/engine_features.md`).
* [x] **Epic import (2026-10-01, LEVEL 1):** Harf duyarsız exe eşleşmesi (`installed_games.py`); Witcher 3 içe aktarıldı, `pytest 20 passed`.
* [x] **Aşama 6 (Level 3/4):** 100+ satırlık monolitik fonksiyonların bölünmesi — Madde 9 (9A–9E) ile tamamlandı (2026-12-15). Kalan: `_cleanup_orphans` (137) ve itch `get_games` (102) gelecek adaylar.

## Bilinen Sorunlar / Teknik Borç

| Dosya | Sorun | Öncelik | Durum |
|-------|-------|---------|-------|
| `cli/installed_games.py` | 5 adet `except Exception: pass` sessiz yutma | Yüksek | ✅ 2026-08-30 düzeltildi |
| 12+ dosya | `from typing import Any` — somut tipler kullanılmalı | Orta | ✅ 2026-08-30 `object` ile değiştirildi |
| Kök dizin | 3 ad-hoc test scripti — hardcoded path, pytest uyumsuz | Yüksek | ✅ 2026-08-30 silindi, `tests/` kuruldu |
| `cli/installed_games.py` | `edit_game_ui` 242→94 (helperlar) | Düşük | ✅ 2026-08-31 tamam |
| `runners/executor.py` | `launch_game` 420→187 (6 helper: _validate_exe, _resolve_proton_prefix, _configure_launch_env, _build_base_command, _setup_logging_file, _apply_epic_wrapper); 2026-12-15 denetiminde 233 satır ölçüldü (güvenilirlik turu büyüttü) | Yüksek | 🔄 Faz 2 tamam; <100 için ek iterasyon Aşama 6 kapsamında (onay gerekli) |

| Tüm esgo/ | `os.path.join` → `pathlib.Path` | Düşük | ✅ Tamamlandı (2026-12-15, kalan 0) |
| Tüm esgo/ | `mypy` hata tabanı (93) azaltma; CI'da bilgilendirme amaçlı çalışıyor | Düşük | 🔄 Ölçüldü (2026-12-15), azaltma ayrı iş |

## Doğrulama Durumu (2026-12-15)

```
venv/bin/python -m pytest tests/ -v → 95 passed (0 error) ✅ (2026-12-15 yeniden koşuldu)
venv/bin/python -m py_compile      → esgo/ tamamı syntax OK ✅
./dist/esgo --help                 → OK ✅
mypy                               → kurulu değil, atlandı (yeni bağımlılık eklenmedi) ⚠️
```
(Paket sürümleri 2026-10-01 güncellemesindekilerdir; sürüm sorgusu bu turda tekrarlanmadı.)

## Sonraki Onay Gerektiren Adımlar

* Merkezî process katmanı (Level 4, mimari onay) — Adım 3
* Bağımlılık pinleme + CI/mypy (Level 2-3) — Adım 4
* `executor.py` / `installed_games.py` monolitik fonksiyon bölünmesi (Level 4, mimari)

