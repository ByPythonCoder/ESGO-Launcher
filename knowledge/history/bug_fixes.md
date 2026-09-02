# Bug Fixes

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
