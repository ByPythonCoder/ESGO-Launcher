# Bug Fixes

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

- 2026-07-18: Sabit Wine Süreçlerini Öldürme (Bug) Düzeltmesi
  - Modül: `esgo/core/game_tracker.py`
  - Sorun: `kill_game_by_pid_file` fonksiyonu hedeflenen oyuna bakılmaksızın tüm `wine`, `wine64` ve `wineserver` süreçlerini körlemesine kapatıyordu (System-wide Wine process kill).
  - Çözüm: Ortam değişkenleri (`environ()`) üzerinden `WINEPREFIX` veya `STEAM_COMPAT_DATA_PATH` değerleri ile hedef oyunun prefix'i karşılaştırılarak (strict isolation) kill komutunun sadece hedef oyuna gitmesi sağlandı.
