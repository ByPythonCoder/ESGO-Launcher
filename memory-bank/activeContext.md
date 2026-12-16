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

* **2026-12-16 — Steam Proton build seçimi (LEVEL 2):** Oyun başına `steam_proton` alanı `vapor launch --proton`a bağlandı (önceden ESGO seçeneği geçiremiyordu); `setting --steam-proton <build|default>` CLI ayarı ve bilinmeyen build için exit-2 yönlendirmesi eklendi. Yerel build'ler: proton_experimental, Proton-GE. `pytest 136 passed` ✅.

* **2026-12-16 — Steam Cloud/anti-cheat başlatma politikası (LEVEL 2):** vapor exit-2 karar durumları artık crash gibi sunulmuyor; oyun/genel `steam_cloud_policy` (keep-local/keep-cloud/no-cloud) ve `steam_accept_anti_cheat` alanları başlatma bayraklarına bağlandı. Anomaly Agent'a kullanıcı isteğiyle `no-cloud` (bulut kapalı) uygulandı — dry-run'da doğrulandı. `pytest 132 passed` ✅.

* **2026-12-16 — vapor `--slim` + ESGO benimsemesi (LEVEL 2-3):** vapor `list --slim` eklendi (773KB→20KB, kimlik alanları); kayıt adımı `register_library` yardımcısına çıktı ve testlere bağlandı (vapor dc0cea3). ESGO `get_games` önce slim deniyor, eski ikilide tam listeye düşüyor. `pytest 128 passed` ✅.

* **2026-12-16 — Kütüphane kaydı upstream'e taşındı (vapor e04bd46):** Asıl kök neden vapor CLI'daydı: `install --library` kütüphaneyi kaydetmiyordu. Vapor artık kurulum öncesi `add_library` çağırıyor (libraries.txt + libraryfolders senkronu); kayıt silinip yeni ikiliyle yeniden kurularak doğrulandı. ESGO tarafındaki ensure/manifest yamaları eski kurulumlar için güvenlik ağı olarak korundu.

* **2026-12-16 — Steam kütüphane kaydı düzeltmesi (LEVEL 2):** Kayıtsız dizine kurulan oyun vapor tarafından başlatılamıyordu (`is not installed`). Artık ESGO, kurulum ve başlatma öncesi indirme dizinini Steam'in `libraryfolders.vdf`'sine yedekli kaydediyor (Steam çalışıyorsa atlıyor). Anomaly Agent gerçek sistemde kaydedildi; vapor artık 2 kütüphaneyi görüyor ve `launch --dry-run` sorunsuz. `pytest 127 passed` ✅.

* **2026-12-16 — Özel kütüphane Steam doğrulama düzeltmesi (LEVEL 2):** vapor `list-installed` yalnızca kayıtlı kütüphaneleri gördüğü için `--library` ile ESGO dizinine kurulan oyunlar (Anomaly Agent) "kurulum bulunamadı" hatası alıyordu. `get_installed_games` artık indirme dizinindeki manifestleri de birleştiriyor; Anomaly Agent kütüphaneye aktarıldı (liste: 4 epic düzeni + Bannerlord + Anomaly). `pytest 124 passed` ✅.

* **2026-12-16 — Steam listesi filtre düzeltmesi (LEVEL 1-2):** vapor `list` çıktısındaki tool/video/demo kayıtları (Dedicated Server'lar dahil, 209 kayıttan 160'ı) artık oyun listesine girmiyor; `_is_game_entry` yalnızca `kind="game"` kayıtlarını geçiriyor. Gerçek çıktıyla doğrulandı: 49 oyun, 0 Dedicated Server. `pytest 123 passed` ✅.

* **2026-12-15 — Test izolasyonu düzeltmesi (LEVEL 2):** `test_import_all`'un mock'lanmamış steam içe aktarması, her tam koşuda gerçek `installed_games.json`'ı tek oyunla eziyordu (kullanıcı kütüphanesi 5→1 oldu). Kütüphane yedekten geri yüklendi; test üç aktarıcıyı da mock'luyor ve yeni `tests/conftest.py` tüm kullanıcı dosyalarını test başına izole ediyor. Doğrulama: tam koşu öncesi/sonrası gerçek dosya sağ özetleri aynı, `pytest 122 passed` ✅.

* **2026-12-15 — İlk CI koşusu düzeltmeleri (LEVEL 1-2):** Push sonrası CI'da iki hata bulundu ve düzeltildi: `test_verify_flow` gerçek legendary varlığına bağımlıydı (sahte bin + `add_download` ile izole edildi); `installed_games.py`'deki eksik `Optional` importu Python ≤3.13'te koleksiyonu düşürüyordu (3.14 tembel anotasyonu gizliyordu). Doğrulama: 3.10.22 taze venv + taze HOME ve 3.14 koşularının tamamında `pytest 122 passed` ✅. CI'ın bu düzeltmelerle tekrar koşması bekleniyor.

* **2026-12-15 — Prefix temizleme/zorla kapatma düzeltmeleri (LEVEL 3):** Sinyal işleyicileri artık `launch_game` dönüşünde geri yükleniyor (önceden oturum boyu takılı kalıyordu); `--prefixclear` silme işlemi Proton doğrulamasından sonraya alındı (geçersiz yapılandırmada prefix silinmiyor); `_cleanup_orphans` doğrudan SIGKILL yerine `reap_pids` TERM zarfı kullanıyor. 8 yeni test eklendi; `pytest 122 passed`, mypy toplamı 102→93 (`executor.py` temiz). Bkz. `knowledge/history/bug_fixes.md`.

* **2026-12-15 — Madde 9E: Menü fonksiyonları bölündü — Madde 9 tamamlandı (LEVEL 4 planı):** `menu_settings` 119→41, `_manage_platform` 148→37, `_game_actions_menu` 115→~35 satır. Doğrulama: `pytest 114 passed`, `py_compile` OK. Yol haritasındaki tüm maddeler (1–9) tamamlandı; kalan işler gelecek adaylar: mypy tabanı (102), geniş `except` daraltma batch'leri, `_cleanup_orphans`/itch `get_games` bölme, zengin `ManagedProcess` değerlendirmesi.

* **2026-12-15 — Madde 9D: `launch_game`/`_run_process` bölündü (LEVEL 4 planı):** 233→102 ve 222→128 satır; 11 yardımcı çıkarıldı (runner komutu, steam başlatma, spawn, bekleme döngüsü, finalize yolları). Doğrulama: executor test ailesi + dry-run smoke + `pytest 114 passed` ✅. Sırada: 9E menüler (son paket).

* **2026-12-15 — Madde 9C: `esgo_cli.main` bölündü (LEVEL 4 planı):** 365→99 satır; `_build_parser()` ve `_cmd_*` handler'ları aynı dosyada. Doğrulama: 19 alt komutta `--help` matrisi + davranış smoke'ları + `pytest 114 passed` ✅. Sırada: 9D `launch_game`/`_run_process` (en riskli), 9E menüler.

* **2026-12-15 — Madde 9B: Executor prefix ikizleri birleştirildi (LEVEL 4 planı):** `run_in_installation_prefix`/`run_in_game_prefix` ortak kuyruğu `_run_and_log_prefix_process` yardımcısına taşındı; sahte süreçli 3 birim testi eklendi (önceden testsizlerdi). Doğrulama: `pytest 114 passed`, `py_compile` OK. Sırada: 9C `esgo_cli.main`, 9D `launch_game`/`_run_process`, 9E menüler.

* **2026-12-15 — Madde 9A: `download_tool` bölündü (LEVEL 4 planı):** 262→82 satır; `_select_asset`/`_is_up_to_date`/`_download_and_verify`/`_install_zip_archive`/`_install_tar_archive`/`_finalize_tool_install` yardımcıları çıkarıldı, davranış korundu. Doğrulama: `pytest 111 passed` ✅. Sırada: 9B executor ikiz birleştirme → 9C `esgo_cli.main` → 9D `launch_game`/`_run_process` → 9E menüler.

* **2026-12-15 — Adım 3 Faz D: İnce spawn katmanı (LEVEL 4, onaylı):** `spawn_bytes`/`spawn_text_stream` ile son 5 `Popen` noktası da merkezî katmana taşındı; repodaki tüm `subprocess` çağrıları yalnızca `process_runner.py`'de. Zengin yaşam döngüsü sarmalayıcısı, executor bölünmesi (Madde 9) sonrasına ertelendi. Doğrulama: `pytest 109 passed`, `py_compile` OK.

* **2026-12-15 — Level 1-2 paketi (Maddeler 4-8):** `esgo.spec` takip altına alındı ve build doğrulandı; SHA256 digest'i artık zorunlu (fail-closed, geçici dosya temizliği); yeni `core/xdg.py` modülüyle `XDG_CONFIG_HOME`/`XDG_DATA_HOME` desteği ve tüm dizin sabitlerinin tek kaynağa bağlanması; `esgo steam` CLI kısayolu; `BasePlatform.verify_game` dönüş tipi ve `GameEntry` docstring düzeltmeleri; `os.path.join` sıfırlandı. Doğrulama: `pytest 106 passed`, `py_compile` OK, `steam --help` + spec build smoke ✅ (bkz. `knowledge/history/bug_fixes.md` + `engine_features.md`).

* **2026-12-15 — Adım 4: Bağımlılık pinleme + CI + mypy hazırlığı (LEVEL 2-3):** Pinli `requirements.txt`/`requirements-build.txt`/`requirements-dev.txt` eklendi (mypy 2.4.1 yalnızca-dev gerekçesiyle); `pyproject.toml` yalnızca `[tool.mypy]` içerir; GitHub CI iş akışı eklendi (test matrisi 3.10/3.14, mypy bilgilendirme amaçlı — taban 102 hata); `build.sh` pinli dosyalardan kuracak şekilde güncellendi. Doğrulama: taze venv kurulumu + `pytest 102 passed`, `bash -n build.sh` OK (GitHub CI ilk koşusu doğrulanmadı).

* **2026-12-15 — Adım 3 Faz C: Kalan `subprocess.run` geçişi (LEVEL 3):** 26 nokta daha `process_runner`'a taşındı (epic 6, nile 5, itch 3, gog 2, winetricks 2, zenity 5, executor kısa koşular 3); kullanılmayan `import subprocess`'lar kaldırıldı. Doğrudan `subprocess.run` artık yalnızca `process_runner.py`'de (2). Doğrulama: `pytest 102 passed`, `py_compile` OK. Sırada: Faz D (5 `Popen` yaşam döngüsü sarmalayıcı, LEVEL 4 ayrı onay) veya Adım 4 bağımlılık pinleme + CI (LEVEL 2-3).

* **2026-12-15 — Adım 3 Faz A+B: Merkezî process katmanı (LEVEL 4, onaylı):** `esgo/core/process_runner.py` (`run_capture`/`run_inherit`) + 7 sözleşme testi; `platforms/steam.py` pilot geçişi tamamlandı (15 nokta), test yamaları runner'a yönlendirildi. Doğrulama: `pytest 102 passed`, `py_compile` OK. Sırada: Faz C (26 `subprocess.run` noktası, LEVEL 3) → Faz D (5 `Popen` yaşam döngüsü, LEVEL 4 ayrı onay) → Adım 4 bağımlılık pinleme + CI.

* **2026-12-15 — Adım 2: Sessiz `except`/`pass` denetimi (LEVEL 3, 7 modül):** 17 nokta işlendi — kasıtlı fallback'ler yorumla belgelendi, beklenen yarışlara `logger.debug` eklendi, executor `BaseException` korumaları `Exception`a daraltıldı ve PID taramasından `KeyboardInterrupt` çıkarıldı (bkz. `knowledge/history/bug_fixes.md`). Doğrulama: `pytest 95 passed`, `py_compile` OK. Sırada: Adım 3 merkezî process katmanı (LEVEL 4, mimari onay gerekli).

* **2026-12-15 — Kapsamlı inceleme + Level 0 temizlik (kod değişikliği yok):** `pytest 95 passed` ile güncel durum doğrulandı (`py_compile` OK, `dist/esgo --help` OK); kökteki ilgisiz `index.html` (1fichier sayfası) kaldırıldı; memory-bank senkronlandı (test sayısı 20→95, `os.path.join` kalanı 60→2, Python 3.14.10, Steam/Vapor eksikleri eklendi). **Sıralı yol haritası:** (2) sessiz `except`/`pass` denetimi (16 nokta, `executor` BaseException dahil — LEVEL 3, plan+onay), (3) merkezî process katmanı (LEVEL 4, mimari onay), (4) bağımlılık pinleme + CI/mypy (LEVEL 2-3), (5) `esgo.spec`/`.gitignore` çelişkisi (LEVEL 1-2), (6) SHA256 zorunluluğu (LEVEL 1-2), (7) XDG env desteği (LEVEL 2), (8) küçük tutarsızlıklar: `build.sh` GUI yorumu, `steam` CLI kısayolu, `BasePlatform.verify_game` dönüş tipi, `GameEntry` docstring (LEVEL 1).

* **2026-10-01 — Kullanılan yazılımlar güncellendi (kod değişikliği yok):** Bozuk venv (`/home/qwerty` yorumlayıcı yolu) Python 3.14.7 ile yeniden kuruldu; `PyInstaller 6.21.0→6.22.3`, `hooks-contrib 2026.6→2026.8`, `setuptools 83→84`, `packaging 26.2→26.3`, `pip 26.1.2→26.2.1`, `pytest eksik→9.1.1`; `psutil 7.2.2`/`altgraph 0.17.5` zaten güncel. `pytest 20 passed`, `py_compile OK`.
* **2026-10-01 — Epic import harf duyarlılığı düzeltmesi (LEVEL 1, tek dosya):** `installed_games.py` içine `_resolve_case_insensitive_exe` eklendi; Witcher 3 (`redprelauncher.exe`→`REDprelauncher.exe`) başarıyla içe aktarıldı. Batman atlanması doğru davranış (dizin diskte yok, legendary artığı).

* **2026-08-30 — AI_GUIDELINES Faz 1-5 Uyumlaştırma:** Sessiz except düzeltmesi, Any temizliği, SPDX/docstring tamamlanması, `tests/` altyapısı, SIGINT handler.
* Native Proton / `umu-run` başlatma yöntemi seçeneği (global + oyun özelinde) eklendi.
* Python 3.14 uyumsuzlukları ve PyInstaller build bağımlılıkları çözüldü.
* Winetricks paket yönetimi ve Wineboot prefix başlatma mantığı sağlamlaştırıldı.
* `AI_GUIDELINES.md` anayasası oluşturuldu ve referans alındı.
* Memory Bank dosyaları Antigravity tarafından zenginleştirildi (2026-08-26).

## Sonraki Adımlar

Sıralı yol haritası (2026-12-15 — bkz. "Son Yapılan Değişiklikler" ilk madde):

1. ~~Sessiz `except`/`pass` denetimi~~ ✅ Tamamlandı (2026-12-15, 17 nokta, LEVEL 3)
2. ~~Merkezî process katmanı~~ ✅ Tamamlandı — Faz A+B+C+D (2026-12-15); zengin yaşam döngüsü sarmalayıcı Madde 9 (executor bölünmesi) sonrasına ertelendi
3. ~~Bağımlılık pinleme + CI + `mypy` hazırlığı~~ ✅ Tamamlandı (2026-12-15, LEVEL 2-3); mypy 102 hata tabanının azaltılması ayrı iş
4. ~~`esgo.spec` / `.gitignore` çelişkisi~~ ✅ Tamamlandı (2026-12-15, Level 1-2)
5. ~~SHA256 digest zorunluluğu~~ ✅ Tamamlandı (2026-12-15, Level 1-2)
6. ~~XDG ortam değişkeni desteği~~ ✅ Tamamlandı (2026-12-15, Level 2)
7. ~~Küçük tutarsızlıklar~~ ✅ Tamamlandı (2026-12-15, Level 1)
8. ~~`os.path.join` kalan 2 nokta~~ ✅ Tamamlandı (2026-12-15, Level 1-2; kalan 0)
9. ~~Monolitik fonksiyon bölme~~ ✅ Tamamlandı (Level 4 planı, 9A–9E — 2026-12-15)

