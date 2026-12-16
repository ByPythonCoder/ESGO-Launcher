# Bug Fixes

- 2026-12-16: vapor/Aurora derleme uyarıları temizlendi (upstream)
  - vapor `Cargo.toml`'daki gereksiz `homepage` alanı kaldırıldı (365f89a).
  - Aurora `pads_shm.rs`'deki `fetch_update` uyarısı: Aurora harici upstream repo (mollie2999) olduğu ve `build-vapor.sh` submodule'ü `origin/main`'e çektiği için yerel düzeltme/pin kalıcı olamadı — vapor pin güncellemesi geri alındı (pin 790e7cd'de). Düzeltme Aurora clone'unda `fix/fetch-update-deprecation` dalında PR adayı olarak duruyor; uyarı upstream'de düzelene dek derlemede görünecek.
  - `pads.rs`'deki `dead_code` FFI alanlarına dokunulmadı (ABI gereği). Derleme çıktısında iki uyarı da yok.

- 2026-12-16: Steam Cloud çakışması "crash" sanılıyordu (LEVEL 2)
  - Sorun: vapor launch, bulut çakışmasında çıkış kodu 2 ile duruyor ("needs decision"); ESGO bunu genel crash yolu sayıp "Oyun beklenmedik şekilde kapandı" basıyordu.
  - Çözüm: `_exit2_guidance` cloud/anti-cheat karar durumlarını tanıyıp çözüm komutunu gösteriyor (crash log yine yazılır). Kalıcı çözüm için oyun/genel `steam_cloud_policy` ayarı eklendi (keep-local/keep-cloud/no-cloud; no-cloud = bulut senkronu kapalı), anti-cheat için `steam_accept_anti_cheat` alanı; bayraklar `_build_steam_launch`'ta uygulanıyor, CLI `setting --steam-cloud/--steam-accept-anti-cheat` ve genel ayarlar menüsü (9) ile değiştirilebiliyor.
  - Doğrulama: 4 yeni test (bayrak kurulumu, genel yedek, exit-2 yönlendirmesi, politika döngüsü) + `pytest 132 passed` ✅

- 2026-12-16: Kütüphane kaydı düzeltmesi upstream'e taşındı (vapor)
  - Asıl düzeltme vapor'da yapıldı (`install: register --library folder before downloading`, e04bd46): CLI artık kurulum öncesi `local::add_library` ile kütüphaneyi kaydediyor (libraries.txt + Steam `libraryfolders.vdf` senkronu); kayıt kaldırılıp yeni ikiliyle tekrar kurulumda kaydın vapor'ın kendisince yeniden oluşturulduğu doğrulandı.
  - ESGO tarafındaki `ensure_library_registered` ve manifest taraması, eski vapor kurulumlarıyla kurulmuş oyunlar için idempotent güvenlik ağı olarak korundu; yeni akışta vapor kaydı yaptığı için ESGO çağrıları no-op.

- 2026-12-16: Kayıtsız kütüphanedeki Steam oyunu başlatılamıyor (LEVEL 2)
  - Sorun: ESGO indirme dizinine `--library` ile kurulan oyun (Anomaly Agent) vapor tarafından "is not installed" ile reddediliyordu; doğrulama düzeltmesinden sonra bile başlatma çalışmıyordu çünkü vapor yalnızca kayıtlı Steam kütüphanelerini biliyor ve CLI kurulumu `libraryfolders.vdf`'ye kayıt eklemiyor.
  - Çözüm: `ensure_library_registered` — Steam kurulumu ve oyun başlatması öncesi ESGO kütüphanesi yedekli/atomik şekilde `libraryfolders.vdf`'ye kaydedilir; Steam istemcisi çalışıyorsa atlanır (Steam dosyayı kendi state'inden ezer). Kayıt mevcutsa tekrar dokunulmaz.
  - Doğrulama: gerçek sistemde kayıt sonrası vapor 2 kütüphane görüyor, `launch --dry-run` planı sorunsuz; 3 yeni kayıt testi + `pytest 127 passed` ✅

- 2026-12-16: Özel kütüphaneye kurulan Steam oyunu "kurulum bulunamadı" hatası (LEVEL 2)
  - Sorun: vapor `--library` ile ESGO indirme dizinine kurulan oyun (Anomaly Agent) indirme sonrası doğrulamadan geçemiyordu: vapor `list-installed` yalnızca kayıtlı Steam kütüphanelerini tarıyor ve ESGO dizini `libraryfolders.vdf`'ye kayıtlı değil; ayrıca oyun ESGO kütüphanesine de giremiyordu.
  - Çözüm: `SteamPlatform._scan_library_manifests` indirme dizinindeki `appmanifest_*.acf` dosyalarını tarayıp vapor biçiminde kayıtlar üretiyor; `get_installed_games` bunları vapor listesiyle birleştiriyor (mükerrerler vapor kaydında kalıyor). Doğrulama artık özel kütüphane kurulumlarını da buluyor ve içe aktarma bu oyunları kapsıyor.
  - Doğrulama: yeni birleştirme testi + gerçek çıktıda Anomaly Agent listelendi; `pytest 124 passed` ✅

- 2026-12-16: Steam listesinde sahip olunmayan "Dedicated Server" kayıtları (LEVEL 1-2)
  - Sorun: vapor `list` çıktısı yalnızca oyunları değil araçları (Dedicated Server ikilileri dahil), videoları, demoları ve uygulamaları da dönüyor (209 kayıt: 49 game, 126 tool, 24 video...). `SteamPlatform.get_games` hepsini oyun sanıp listeliyordu; sahip olunmayan oyunların server araçları da görünüyordu.
  - Çözüm: `_is_game_entry` yardımcısı `kind` alanına göre süzer (yalnızca `game`; alan yoksa eski biçim olarak dahil). Aynı filtre `get_installed_games`'e de uygulandı. Gerçek çıktıyla doğrulama: liste 209 kayıttan 49 oyuna indi, Dedicated Server sayısı 0.
  - Doğrulama: yeni `test_get_games_filters_non_game_kinds` testi + `pytest 123 passed` ✅

- 2026-12-15: Testin gerçek kullanıcı kütüphanesini ezmesi (LEVEL 2, veri kaybı düzeltmesi)
  - Olay: `tests/test_import_all.py` yalnızca epic/gog aktarıcılarını mock'luyordu; gerçek `import_steam_games` vapor kurulu makinede boş listeye Bannerlord ekleyip gerçek `installed_games.json`'ı tek oyunla **üzerine yazıyordu**. Her tam test koşusu kullanıcının 5 oyunluk kütüphanesini 1 Steam oyununa indirgiyordu (yedek dosyalarındaki zaman deseninden doğrulandı).
  - Onarım: Kütüphane 20:54 öncesi yedekten geri yüklendi (5 oyun: 4 Epic + Bannerlord); ezme öncesi tek oyunluk durum `installed_games_manual_prerestore_20261215.json` olarak saklandı.
  - Kalıcı düzeltme: Test üç aktarıcıyı da mock'luyor; yeni `tests/conftest.py` otomatik fixture'ı tüm kullanıcı dosyası yollarını (`GAMES_FILE`, `CONFIG_FILE`, `DOWNLOADS_FILE`, stats/presets, active) test başına tmp_path'e yönlendiriyor ve önbellekleri sıfırlıyor. Doğrulama: tam koşu öncesi/sonrası gerçek dosya sağ özetleri değişmedi; `pytest 122 passed`.

- 2026-12-15: İlk CI koşusu düzeltmeleri — ortam bağımlı test ve gizli NameError (LEVEL 1-2)
  - **3.14 ayağı:** `test_verify_game_returns_task` gerçek `legendary` ikilisinin varlığına güveniyordu (geliştirici makinesinde geçip temiz ortamda/CI'da düşüyordu). Test artık `bin_path` ve `DownloadManager.add_download` sahteleyerek ortama bağımsız çalışıyor (Rule 24).
  - **3.10 ayağı (exit 2):** `esgo/cli/installed_games.py` `Optional` import etmeden anotasyonda kullanıyordu; Python 3.14'ün tembel anotasyon değerlendirmesi gizliyordu, ≤3.13'te import anında `NameError` → koleksiyon hatası. Eksik import tamamlandı; tüm kod tabanı benzer gizli eksikler için tarandı (başka bulgu yok).
  - Doğrulama: Python 3.10.22 taze venv + taze HOME ile `pytest 122 passed`; 3.14'te normal ve taze HOME koşularında `122 passed` ✅

- 2026-12-15: Prefix temizleme ve zorla kapatma düzeltmeleri (LEVEL 3)
  - **Sinyal işleyicisi geri yüklenmiyor (kritik):** `launch_game` SIGINT/SIGTERM işleyicisini kurup hiç geri yüklemiyordu; aynı oturumda sonraki menü Ctrl+C'leri bayrak işleyicisine takılıp etkisiz kalıyordu (prefix koşu döngüsünde Ctrl+C süreci durduramıyordu). Artık `launch_game` sarmalayıcısı öncekileri saklayıp `finally` ile geri yüklüyor (`_install/_restore_signal_handlers`); erken çıkış ve istisna yolları da kapsanıyor.
  - **Prefixclear sıralaması:** `--prefixclear` silme işlemi Proton doğrulamasından **sonra** yapılıyor; geçersiz yapılandırmada prefix artık silinmiyor (önceden silinip sonra abort ediliyordu).
  - **`_cleanup_orphans` TERM zarfı:** Doğrudan SIGKILL yerine hedef PID'ler toplanıp `reap_pids`'e veriliyor (SIGTERM → 5 sn zarf → SIGKILL); kayıt/shader flush imkânı korunuyor.
  - Doğrulama: 8 yeni test (3 sinyal geri yükleme, 3 prefixclear sıralama, 2 orphan hedef seçimi) + `pytest 122 passed` + dry-run smoke ✅; mypy toplamı 102→93 (`executor.py` 0 hata).
  - Kapsam dışı (bilinen, belgeli): her çıkışta sistem geneli `kill_all_wine_processes` davranışı (2026-10-11 kullanıcı kararı) ve isim-eşleşmesi hedeflemesi değiştirilmedi.

- 2026-12-15: Araç indirmede SHA256 artık zorunlu (LEVEL 1-2)
  - Modül: `esgo/core/tool_downloader.py` (`download_tool`)
  - Sorun: GitHub API asset `digest` alanı yoksa bütünlük doğrulaması sessizce atlanıyordu (yalnızca debug log) — tedarik zinciri bütünlüğü boşluğu.
  - Çözüm: Fail-closed — digest yoksa veya eşleşmezse indirme iptal edilir, kullanıcıya `[HATA]` mesajı verilir, geçici dosya silinir. Tek indirme yolu (GitHub API) olduğu için tüm araçlar kapsanır.
  - Doğrulama: yeni `test_missing_digest_aborts_download` testi + `pytest 106 passed` ✅

- 2026-12-15: Sessiz `except`/`pass` denetimi — 17 nokta (LEVEL 3)
  - Kapsam: `cli/downloads.py`, `cli/logs_menu.py`, `cli/installed_games.py`, `core/process_tracker.py`, `core/tool_downloader.py`, `platforms/steam.py`, `runners/executor.py`. Önceki denetimde 16 sanılan nokta, bağlam okumada 17 çıktı (executor'da 8).
  - Grup A (kasıtlı fallback, yorumla belgelendi): Enter beklemede `KeyboardInterrupt`/`EOFError`, seçim parse'ında geçersiz sayı, JSON ayraç çıkarımı, `wait(timeout=1.0)` polling.
  - Grup B (beklenen yarış/durum): psutil süreç yarışları, eski log/link silme, `commonpath` ve terminal geri yükleme başarısızlıklarına `logger.debug` eklendi; `downloads.py`'ye `logger` importu eklendi.
  - Grup C (daraltma): executor kapanış `print` korumaları `BaseException` → `Exception` (stdout kapalı olabilir; ikinci Ctrl+C `finally` temizliğine yayılır); PID tarama `except` grubundan `KeyboardInterrupt` çıkarıldı (dış temizlik handler'ı devralır).
  - Kapsam dışı: geniş `except Exception` blokları (72 nokta) sonraki batch olarak kaldı; `executor.py:948` `elif dry_run: pass` hata değil.
  - Doğrulama: `py_compile` OK + `pytest 95 passed` ✅

- 2026-10-12: Sanal masaüstü Epic oyunlarında fiilen yoktu (LEVEL 2)
  - Sebep: `_apply_epic_wrapper` komutu sıfırdan kurup `explorer /desktop` parçasını eziyordu; header AKTİF gösteriyordu.
  - Çözüm: `_virtual_desktop_suffix()` ile umu/native wrapper komutlarına explorer parçası eklendi (3 dal).
  - Doğrulama: `py_compile` OK + `pytest 65 passed` (2 yeni wrapper testi) ✅

- 2026-10-12: Çıplak `esgo kill` çöküyordu (LEVEL 1)
  - Sebep: hedefsiz çağrıda `args.target` None kalıp `.lower()` patlıyordu (aktif oyun varken).
  - Çözüm: `_match_kill_targets()` saf fonksiyonu (hedefsiz/all → tümü, kısmi ad + pid dosyası eşleşmesi, bozuk kayıtlar atlanır); liste ve vuruş yollarında `g["..."]` → `.get()` sertleştirmesi.
  - Doğrulama: `py_compile` OK + `pytest 63 passed` (4 yeni eşleşme testi) + `kill --list` smoke ✅

- 2026-10-11: Otomatik içe aktarma yanlış exe seçiyordu (LEVEL 2)
  - Durum: Painkiller kaydına oyun yerine `Exporters/.../ase2mpk.exe` yazıldı; isim eşleşmeyince walk sırasındaki ilk exe alınmış.
  - Çözüm: `_find_windows_exe` sıralı seçime geçti (isim eşleşmesi > en sığ derinlik; Exporters/Editor/Tools dizinleri ve kurulumcu/config exeleri elenir, alfabetik tarama). Itch içe aktarmadaki kopya mantık aynı seçiciye bağlandı. Kullanıcının kaydı yedekli düzeltildi.
  - Doğrulama: `py_compile` OK + `pytest 55 passed` (4 yeni seçici testi) ✅

- 2026-10-10: Tutamacsız stop yetimleri öldürmüyordu (LEVEL 3 devam)
  - Durum: Donmuş yabancı süreç (`c5109...`, T durumunda) Celeste resume'u haklı olarak engelledi; ama menüden iptal de (tutamak yok) süreci öldüremiyordu → kilitlenme.
  - Çözüm: `DownloadTask.pre_stop` kancası; tutamaç yoksa `reap_same_app_orphans()` aynı oyunun süreçlerini biçer, `stop()` Durduruldu yazar. Yabancı işlere dokunulmaz.
  - Doğrulama: `py_compile` OK + `pytest 41 passed` (3 yeni stop testi) ✅
- 2026-10-10: Mükerrer indirme kaydı tuzağı (LEVEL 2)
  - Durum: Platform menüsünden tekrar başlatma, İndirmeler'deki "Yarım" kaydın yanına ikinci kayıt açıyordu.
  - Çözüm: `find_task_for_app()` + 4 platformda kayıt öncesi kontrol ("zaten listede" bilgisi, yeni `download_already_queued` çevirisi).
  - Doğrulama: `py_compile` OK + `pytest 42 passed` ✅

- 2026-10-10: Resume Legendary kilidine takılıyordu (LEVEL 3: epic + download_manager)
  - Durum: Celeste resume ikinci `legendary install`'u koştu ama ilk süreç (PID 22626 + çocukları) duraklatma/kapatma sonrası yetim kalıp kilidi tutuyordu → `Failed to acquire installed data lock`.
  - Çözüm: `DownloadTask.pre_start` kancası + `StartupBlocked`; `ensure_legendary_free()` aynı oyunun yetimlerini biçer (grup-lideri kontrolüyle güvenli), bayat kilidi siler, yabancı kurulum varsa ele dokunmadan engeller. `install_game` kilit reddi de aynı mantığa bağlandı.
  - Doğrulama: `py_compile` OK + `pytest 38 passed` (7 yeni kilit testi) ✅

- 2026-10-10: Fare/tekerlek girdisi menüyü tetikliyordu (LEVEL 1, tek dosya)
  - Modül: `esgo/core/cli_utils.py` (`get_single_char`, `get_number_or_q`, yeni `_drain_available_bytes`)
  - Sorun: Raw okuma her baytı seçim sanıyordu; orta tık yapıştırma ve tekerlek ESC dizileri (`\x1b[...`) menüyü sürekli yeniden bastırıp ekranı dibe atlıyor, liste başına bakılamıyordu.
  - Çözüm: ESC dizileri yutulup gerçek tuş beklenir; tek tuş okumada yapıştırma artçıları atılır. `get_number_or_q` fallback `except Exception` daraltıldı.
  - Doğrulama: `py_compile` OK + `pytest 31 passed` (2 yeni drain testi) ✅

- 2026-10-10: LEVEL 1 geniş except daraltma (core batch 1) — AI_GUIDELINES Rule 1 & 28
  - Modüller: `esgo/core/config.py` (load/save), `esgo/core/library.py` (load/save), `esgo/core/stats.py` (_load/_save), `esgo/core/game_tracker.py` (list/kill pid), `esgo/core/file_utils.py` (safe_json_save)
  - Sorun: `except Exception` kritik hataları (MemoryError, KeyboardInterrupt türevleri) da yutuyor, teşhis zorlaşıyordu.
  - Çözüm: Dosya/JSON yolu `(OSError, ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError)`; kayıt yolu `(OSError, TypeError, ValueError)` ile daraltıldı. Davranış aynı (varsayılana düş / False dön), sadece log + print korundu.
  - Kapsam dışı: `download_manager.py`, `platforms/*`, `runners/executor.py`, `cli/*` — sonraki batch.
  - Doğrulama: `py_compile` OK + `pytest 20 passed` ✅

- 2026-10-01: Epic import harf duyarlılığı — legendary `redprelauncher.exe` / disk `REDprelauncher.exe` eşleşmiyor
  - Modül: `esgo/cli/installed_games.py` (`_resolve_case_insensitive_exe` eklendi, `import_epic_games` tam-yol yerine çözümleyici kullanıyor)
  - Sorun: Linux harf duyarlı olduğundan manifestteki küçük harf exe adı diskteki dosyayla eşleşmiyor, `os.path.exists` başarısız olup oyun uyarıyla atlanıyordu (Witcher 3, 93G veri diskte mevcutken içe aktarılamıyordu).
  - Çözüm: Aynı dizin içinde dosya adına göre harf duyarsız fallback; tam eşleşme öncelikli, yalnızca tek seviyeli basename karşılaştırması (özyinelemeli arama yok). Kapsam dışı `import_gog_games` değiştirilmedi.
  - Kapsam dışı not (kod değişikliği yok, kullanıcı tarafında): Batman (Egret) kaydının dizini (`~/Games/BatmanArkhamCity`) diskte hiç yok — legendary manifest artığı; `legendary uninstall Egret -y` + yeniden kurulum veya kayıt temizliği gerekir. `installed_games.json` içindeki eski Batman girdisi de aynı nedenle ölüdür.
  - Doğrulama: helper 4 durum testi (lowercase→UPPER çözüldü, tam eşleşme, eksik dizin→None, eksik dosya→None) + `pytest 20 passed` + gerçek import: Witcher eklendi (`REDprelauncher.exe`), Batman doğru şekilde atlandı.

- 2026-10-01: Bozuk venv yorumlayıcı yolu onarımı + kullanılan Python paketleri güncellendi — AI_GUIDELINES Rule 23
  - Kapsam: `venv/` (kullanıcı seviyesi, sistem paketlerine dokunulmadı, sudo yok)
  - Sorun: `venv/pyvenv.cfg` eski `command = /usr/bin/python3 -m venv /home/qwerty/...` yolunu taşıyor, `venv/bin/python` eksikti; `venv/bin/pip` ve `venv/bin/pyinstaller` `bad interpreter` ile çalışmıyordu. Ayrıca `pytest` venv içinde kurulu değildi (tests/ için gerekli).
  - Çözüm: `rm -rf venv && python3 -m venv venv` ile Python 3.14.7 üzerinde yeniden kuruldu; `pip install --upgrade psutil pyinstaller pytest` ile kullanılan paketler en son uyumlu sürümlere alındı. Kod değişikliği yok.
  - Doğrulama: `venv/bin/python -m pytest tests/ -v` → 20 passed; `py_compile` OK; `psutil 7.2.2`, `pyinstaller 6.22.3` import/smoke OK. `mypy` kurulu olmadığı için tip kontrolü atlandı (yeni bağımlılık eklenmedi).

- 2026-08-30: Sessiz Hata Yutma (Silent Exception) Düzeltmesi — AI_GUIDELINES Rule 1 & 28
  - Modül: `esgo/cli/installed_games.py:214,404,624,654`
  - Sorun: `except Exception: pass` ve `except Exception:` blokları Zenity dosya seçici hatalarını sessizce yutuyor, kullanıcıya ve loga hiçbir teşhis bırakmıyordu.
  - Çözüm: Tüm bloklar `except (FileNotFoundError, OSError, subprocess.SubprocessError) as e` ile daraltıldı; `logger.warning` + kullanıcıya `[UYARI]` mesajı eklendi ve fallback `input()` akışı korundu.

- 2026-07-19: Winetricks Paketleri Oyun Başlatılırken Uygulanmıyor
  - Modül: `esgo/runners/executor.py`
  - Sorun: `game.winetricks` alanına kaydedilen paketler (`ie8 d3dcompiler_47 corefonts`) sadece kaydediliyor, oyun başlatılmadan önce `run_winetricks` çağrılmıyordu.
  - Çözüm: `launch_game` içinde `game.winetricks` doluysa oyun başlamadan hemen önce `run_winetricks` çağrılıp paketler prefix'e kuruluyor.

- 2026-07-19: `run_in_installation_prefix` Yeni Prefix'te wineboot Atlanması
  - Modül: `esgo/runners/executor.py`
  - Sorun: Yeni oluşturulan prefix'te `wineboot` çağrılmadığı için `kernel32.dll` yüklenemiyor, `wine: could not load kernel32.dll, status c0000135` hatası alınıyordu.
  - Çözüm: Prefix yeni oluşturulduğunda (`prefix_newly_created` flag'i) otomatik olarak `wineboot -u` çalıştırılıp Wine prefix'inin temel bileşenleri başlatılıyor.

- 2026-07-19: `_run_process` Crash Buffer `bytes`/`str` Uyumsuzluğu
  - Modül: `esgo/runners/executor.py`
  - Sorun: `_drain_output` fonksiyonu `proc.stdout`'tan `bytes` satırları `crash_buffer`'a ekliyor, ancak crash durumunda `cf.writelines(crash_buffer)` `str` beklerken `bytes` alıyordu. `write() argument must be str, not bytes` hatası fırlatıyordu.
  - Çözüm: `buf.append(line)` yerine `buf.append(line.decode("utf-8", errors="replace"))` ile satırlar `str` olarak saklanıyor.

- 2026-07-19: Tüm Araçlarda ARM64/x86_64 Asset Seçim Hatası
  - Modül: `esgo/core/tool_downloader.py`
  - Sorun: Asset seçim mantığındaki `elif name == tool_name or tool_name in name` koşulu, x86_64 sistemde `"legendary" in "legendary_linux_arm64"` True döndürdüğü için ARM64 binary'leri indiriliyordu. Aynı hata `nile`, `gogdl`, `butler` (macOS Mach-O) için de geçerliydi. Cryptodome `.abi3.so` dosyaları ARM64 ELF olarak derlendiğinden x86_64 sistemde yüklenemiyor ve `OSError: Cannot load native module` hatası alınıyordu.
  - Çözüm: Asset döngüsünde önce mimari kontrolü (is_x86/is_arm) yapılıp uymayan assetler `continue` ile atlanacak şekilde yeniden yazıldı. Butler için macOS (`darwin`) assetlerini elemek üzere `butler` özel kontrolü güçlendirildi. Stale vendored önbellek (`~/.cache/legendary/vendored/`) temizlenip tüm araçlar (`legendary`, `nile`, `butler`, `gogdl`) doğru x86_64 sürümleriyle yeniden indirildi.

- 2026-08-10: PyInstaller Build'te `psutil` Modülü Eksik
  - Modül: `esgo.spec` / build ortamı
  - Sorun: `psutil` paketi venv'de yüklü değildi ve PyInstaller build sırasında modülü bundle'a dahil edemedi. Binary çalıştırıldığında `ModuleNotFoundError: No module named 'psutil'` hatası fırlatıyordu.
  - Çözüm: `psutil` venv'e pip ile kuruldu. PyInstaller'ın contrib hook'ları (`hook-psutil.py`) modülü otomatik algılayarak bundle'a dahil etti.

- 2026-08-10: Legendary Auth Empty Input Crash Hatası
  - Modül: `esgo/platforms/epic.py`
  - Sorun: Legendary `0.20.43`'in `auth` fonksiyonunda empty string guard eksikliği nedeniyle, kullanıcı auth code girmediğinde (Enter'a basıp geçtiğinde) `auth_code[0]` erişimi `IndexError: string index out of range` fırlatıyordu. ESGO'nun `login()` metodu bu hatayı yakalamıyordu.
  - Çözüm: `subprocess.run` çağrısı `try/except` bloğuna alındı. Returncode kontrolü eklenerek başarısız girişimlerde kullanıcıya anlamlı hata mesajı ve alternatif çözüm yolu (`legendary auth --code <KOD>`) öneriliyor. `FileNotFoundError` ve genel `Exception` durumları da yakalanıyor.

- 2026-07-18: Sabit Wine Süreçlerini Öldürme (Bug) Düzeltmesi
  - Modül: `esgo/core/game_tracker.py`
  - Sorun: `kill_game_by_pid_file` fonksiyonu hedeflenen oyuna bakılmaksızın tüm `wine`, `wine64` ve `wineserver` süreçlerini körlemesine kapatıyordu (System-wide Wine process kill).
  - Çözüm: Ortam değişkenleri (`environ()`) üzerinden `WINEPREFIX` veya `STEAM_COMPAT_DATA_PATH` değerleri ile hedef oyunun prefix'i karşılaştırılarak (strict isolation) kill komutunun sadece hedef oyuna gitmesi sağlandı.

- 2026-08-14: Python 3.14 Proton Uyumsuzluğu ve umu-run Desteği
  - Modül: `esgo/runners/executor.py`, `esgo/core/config.py`, `esgo/models/game_model.py`
  - Sorun: Proton'un `proton` scripti `#!/usr/bin/env python3` ile sistem Python'unu kullanıyordu. Python 3.14'teki `array` C extension modülünde `_PyType_AllocNoTrack` sembolü uyumsuzluğu nedeniyle `ImportError` ile crash oluşuyordu.
  - Çözüm: Başlatma sistemi seçeneği eklendi ("native" / "umu-run"). Kullanıcı isterse umu-run ile Steam Linux Runtime konteynırında çalıştırabilir. `EsgoConfig.launch_method` ve `GameEntry.custom_launch_method` alanları eklendi. Global ve oyun özelinde başlatma yöntemi seçilebilir.
