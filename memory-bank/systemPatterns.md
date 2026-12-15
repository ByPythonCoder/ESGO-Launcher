# System Patterns: ESGO Launcher

## Mimari Katmanlar

```
┌─────────────────────────────────────────────────┐
│  Entrypoint: esgo_cli.py                        │  argparse → komut yönlendirme
└────────────────────┬────────────────────────────┘
                     │
         ┌───────────▼────────────┐
         │  CLI & Presentation    │  esgo/cli/
         │  (installed_games, ... │  Yalnızca UI; iş mantığı yok
         └──┬─────────────────────┘
            │ çağırır
     ┌──────▼──────────────────────────────────┐
     │        Core Services (esgo/core/)        │
     │  config, library, game_tracker,          │
     │  process_tracker, file_utils,            │
     │  download_manager, presets_manager,      │
     │  stats, logger, i18n, tool_manager,    │
     │  process_runner                          │
     └──┬───────────────────────────────────────┘
        │ kullanır
   ┌────▼──────────────────────────────────────┐
   │   Runners (esgo/runners/)                 │
   │   executor.py  ← oyun başlatma motoru     │
   │   proton_finder.py ← sürüm tespiti        │
   │   winetricks_mgr.py ← prefix yönetimi     │
   └────┬──────────────────────────────────────┘
        │ kullanır
   ┌────▼──────────────────────────────────────┐
   │   Platforms (esgo/platforms/)             │
   │   BasePlatform → Epic, GOG, Nile, Itch, Steam │

   │   Harici CLI araçlarıyla subprocess       │
   └───────────────────────────────────────────┘
        │ hepsi
   ┌────▼──────────────────────────────────────┐
   │   Models (esgo/models/)                   │
   │   GameEntry dataclass                     │
   └───────────────────────────────────────────┘
```

## Bağımlılık Yönleri (Katı Sınır)

```
CLI → Core, Runners, Platforms, Models   ✅ izinli
Core → Models, logger                    ✅ izinli
Runners → Core, Models                   ✅ izinli
Platforms → Core, Models                 ✅ izinli
Core → CLI                               ❌ yasak
Runners → CLI                            ❌ yasak
Platforms → CLI                          ❌ yasak
```

## Temel Tasarım İlkeleri

### Single Responsibility Principle (SRP)
Her modül tek bir alana odaklanır; UI mantığı ve iş mantığı kesinlikle ayrılmıştır.

### Atomik JSON Yazma Deseni
`file_utils.safe_json_save()`:
1. Geçici `.tmp_*.json` dosyasına yazar
2. `fsync` ile diske senkronize eder
3. `os.replace()` ile atomik olarak hedefin üzerine yazar
4. Hata durumunda geçici dosyayı temizler

### Süreç İzolasyon Deseni (SID-based)
- Oyunlar `start_new_session=True` ile bağımsız Session ID (SID) altında başlatılır
- `~/.config/esgo/active/<safe_name>.pid.json` dosyasına PID/SID/exe/prefix kaydedilir
- `kill` komutu SID eşleşmesi + exe yolu + prefix env ile güvenli hedefleme yapar
- Yetim süreç tespiti: `launcher_pid` hâlâ yaşıyor mu? → `psutil.pid_exists()`

### Güvenli Silme Zinciri
`validate_safe_delete_path()` → kritik dizin listesi + min. yol uzunluğu + sembolik link kontrolü
→ `safe_rmtree()` → `shutil.rmtree()` yalnızca doğrulama geçerse çağrılır

### Önbellekleme Deseni
- `load_config()` → `_config_cache` global değişkeni
- `load_games()` → `_GAMES_CACHE` global değişkeni
- Singleton: `PresetsManager`, `StatsTracker`
- Önbellek `save_*()` çağrısında senkronize edilir

### Executor Komut Zinciri (executor.py)
```
launch_game()
  ├── _resolve_launch_method()    → native / umu-run seçimi
  ├── _build_env()                → ortam değişkenleri oluşturma
  ├── _apply_user_env()           → kullanıcı env değişkenleri
  ├── _prepare_proton_prefix()    → prefix başlatma / wineboot
  ├── _apply_winetricks()         → Winetricks paket kurulumu
  ├── _build_cmd()                → komut listesi oluşturma
  │     ├── _wrap_gamescope()
  │     ├── _wrap_gamemode()
  │     ├── _wrap_mangohud()
  │     ├── _wrap_taskset()
  │     └── _wrap_sandbox()
  └── _run_process()              → subprocess.Popen + yaşam döngüsü
        ├── write_pid_file()
        ├── bekleme döngüsü
        ├── remove_pid_file()
        └── record_session()
```

## Kritik Güvenlik Sınırları

* `shell=True` YASAK — tüm süreçler liste argümanıyla başlatılır
* Kullanıcı girdisi doğrudan komuta enjekte edilmez (shlex.split + doğrulama)
* Hardcoded `/home/<user>/` YASAK — `os.path.expanduser()` zorunlu
* Kritik sistem dizinleri silme koruması: `_DANGEROUS_DELETE_TARGETS` frozenset
* PE (MZ header) kontrolü: `_is_pe_exe()` cache'li kontrol ile Wine gerekliliğini belirler

