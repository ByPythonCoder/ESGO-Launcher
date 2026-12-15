# Active Context: ESGO Launcher

## Devir Notları (2026-08-26)
Bu proje Antigravity (Google DeepMind) tarafından devralınmıştır. AI_GUIDELINES.md'nin 30 kuralına tam uyum sağlama süreci aktif olarak yürütülmektedir.

## Mevcut Odak — AI_GUIDELINES.md %100 Uyumlaştırma

### Aşama Durumu
| Aşama | Seviye | Konu | Durum |
|-------|--------|------|-------|
| 1 | Level 0 | Memory Bank zenginleştirme | ✅ Tamamlandı (2026-08-30) |
| 2 | Level 1-2 | SPDX başlıkları | ✅ Tamamlandı (7 eksik header eklendi, 2026-08-30) |
| 3 | Level 1-2 | Hata yönetimi + Any temizliği | ✅ Tamamlandı (installed_games sessiz except + 12 dosya Any→object) |
| 4 | Level 0-2 | Docstring kalitesi (8-10/10) | ✅ Tamamlandı (4 modül + downloads/main_menu docstring) |
| 5 | Level 2 | Test altyapısı (tests/ + pytest) | ✅ Tamamlandı (11 test, 0 fail) |
| 6 | Level 3 | Monolitik modül bölünmesi | ⏸ Ayrı onay gerekli (executor 1430 satır korunuyor) |
| 7 | Level 3 | pathlib/XDG modernizasyonu (kritik modüller) | ✅ Tamamlandı (2026-08-31, 7 dosya, 11 test passed) |

## Aktif Kararlar ve Öğrenmeler

### Doğrulanan Durum (2026-08-30 sonrası)
* `esgo/` altındaki **tüm 38 Python dosyası** SPDX başlıklı ✅ (7 eksik eklendi)
* `except Exception: pass` sessiz yutma **düzeltildi**: `installed_games.py:214,404,624,654` artık `FileNotFoundError/OSError/SubprocessError` + logger
* `Any` kullanımı **0** dosya (önce 12+): `dict[str, object]` ve `object` ile değiştirildi; `Popen[Any]` → `Popen[bytes]`
* `game_tracker.py`, `presets_manager.py`, `stats.py` → `dict[str, object]` modernizasyonu tamam
* 4 modül docstring eklendi (`downloads`, `presets_menu`, `stats_menu`, `winetricks_menu`) — 8/10 eşiği sağlandı
* Kökteki 3 ad-hoc test silindi; yerine `tests/` (11 test, tmp_path, mock) kuruldu — `pytest 11 passed`

### Mimari Korunacak Noktalar
* `executor.py` 1.430 satır olsa da katmanlı ve iyi organize — Aşama 6'ya kadar dokunulmayacak
* `installed_games.py` UI sorumluluğu açık — CLI kısıtı korunuyor
* `game_tracker.py` `dict[str, Any]` → JSON parse sonuçları için `Any` teknik olarak savunulabilir; ancak `dict[str, object]` tercih edilmeli

## Son Yapılan Değişiklikler

* **2026-10-01 — Kullanılan yazılımlar güncellendi (kod değişikliği yok):** Bozuk venv (`/home/qwerty` yorumlayıcı yolu) Python 3.14.7 ile yeniden kuruldu; `PyInstaller 6.21.0→6.22.3`, `hooks-contrib 2026.6→2026.8`, `setuptools 83→84`, `packaging 26.2→26.3`, `pip 26.1.2→26.2.1`, `pytest eksik→9.1.1`; `psutil 7.2.2`/`altgraph 0.17.5` zaten güncel. `pytest 20 passed`, `py_compile OK`.
* **2026-10-01 — Epic import harf duyarlılığı düzeltmesi (LEVEL 1, tek dosya):** `installed_games.py` içine `_resolve_case_insensitive_exe` eklendi; Witcher 3 (`redprelauncher.exe`→`REDprelauncher.exe`) başarıyla içe aktarıldı. Batman atlanması doğru davranış (dizin diskte yok, legendary artığı).

* **2026-08-30 — AI_GUIDELINES Faz 1-5 Uyumlaştırma:** Sessiz except düzeltmesi, Any temizliği, SPDX/docstring tamamlanması, `tests/` altyapısı, SIGINT handler.
* Native Proton / `umu-run` başlatma yöntemi seçeneği (global + oyun özelinde) eklendi.
* Python 3.14 uyumsuzlukları ve PyInstaller build bağımlılıkları çözüldü.
* Winetricks paket yönetimi ve Wineboot prefix başlatma mantığı sağlamlaştırıldı.
* `AI_GUIDELINES.md` anayasası oluşturuldu ve referans alındı.
* Memory Bank dosyaları Antigravity tarafından zenginleştirildi (2026-08-26).

## Sonraki Adımlar

1. `os.path.join` → `pathlib.Path` kalan 60 nokta (Level 3 Faz 2, ayrı onay gerekli)
2. `executor.py` ve `installed_games.py` monolitik fonksiyonların parçalanması (Level 4, ayrı onay)
3. `mypy` kurulumu ve CI entegrasyonu
4. `systemPatterns.md` ve `techContext.md` pathlib geçişine göre güncelleme

