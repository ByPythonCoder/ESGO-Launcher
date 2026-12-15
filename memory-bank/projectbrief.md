# Project Brief: ESGO Launcher

## Genel Bakış
**ESGO Launcher**, Linux ortamında Epic Games, GOG, Amazon Games, Itch.io ve Steam platformlarındaki oyunların yanı sıra manuel eklenen yerel veya Windows (Wine/Proton/umu-run) oyunlarını terminal üzerinden hızlı, güvenli, modüler ve izole bir şekilde yönetmek, indirmek, yapılandırmak ve çalıştırmak için geliştirilmiş Python tabanlı bir CLI oyun başlatıcısıdır.

## Temel Amaç ve Değer Önerisi
* **Hafif ve Hızlı:** Ağır grafiksel arayüzlere ihtiyaç duymadan minimal bellek ve işlemci tüketimiyle oyun kütüphanesine tam erişim.
* **Linux-Native & Uyumluluk Odaklı:** Wine, Proton, GE-Proton, Soda ve `umu-run` (Steam Linux Runtime) entegrasyonlarıyla Windows oyunlarını Linux üzerinde sorunsuz çalıştırma.
* **Çoklu Platform Desteği:** 
  * Epic Games (`legendary`)
  * GOG (`gogdl`)
  * Amazon Games (`nile`)
  * Itch.io (`butler` / API)
  * Steam (`vapor` + `steamhost` helper)
* **Gelişmiş Oyun Optimizasyonları:** MangoHud, GameMode, Gamescope, DXVK/VKD3D ayarları, FSR/DLSS, Wine DLL override'ları, CPU çekirdek sabitleme (taskset), Firejail/Bwrap korumalı alan (sandbox) ve Winetricks entegrasyonu.
* **Katı Güvenlik ve Kararlılık:** AI_GUIDELINES.md ile belirlenmiş %100 tip güvenliği, sıfır sessiz hata yutma, XDG dosya sistemi standartları, izole süreç yaşam döngüsü takibi ve yetki ayrımı.

## Proje Kapsamı ve Kısıtlar
* **Birincil Platform:** Linux (X11 ve Wayland destekli).
* **Dil & Çalışma Zamanı:** Python 3.10+ (Python 3.14 dahil tam uyumluluk).
* **Geliştirici / Telif:** ByPythonCoder / ESGO Launcher. Lisans: MIT.

---

## Modül Sorumluluk Haritası

| Modül | Yol | Birincil Sorumluluk |
|-------|-----|---------------------|
| `esgo_cli.py` | Kök | Entrypoint, argparse yönlendirme |
| `cli/main_menu.py` | esgo/cli/ | Ana menü gösterimi ve yönlendirme |
| `cli/installed_games.py` | esgo/cli/ | Yüklü oyun listesi, düzenleme, çalıştırma, import UI |
| `cli/settings.py` | esgo/cli/ | Global ayarlar menüsü |
| `cli/downloads.py` | esgo/cli/ | İndirme yönetimi UI |
| `cli/stats_menu.py` | esgo/cli/ | İstatistik gösterimi |
| `cli/winetricks_menu.py` | esgo/cli/ | Winetricks yönetimi UI |
| `cli/presets_menu.py` | esgo/cli/ | Hazır ayar şablonları UI |
| `cli/doctor.py` | esgo/cli/ | Sistem doğrulama ve sorun tespiti |
| `cli/dead.py` | esgo/cli/ | Temizlik ve sıfırlama |
| `cli/platform_management.py` | esgo/cli/ | Platform araç yönetimi UI |
| `core/config.py` | esgo/core/ | Global yapılandırma yükleme/kaydetme |
| `core/library.py` | esgo/core/ | Oyun kütüphanesi JSON yönetimi |
| `core/game_tracker.py` | esgo/core/ | PID/SID dosya yönetimi ve süreç izleme |
| `core/process_tracker.py` | esgo/core/ | Aktif süreç tarama ve yetim tespiti |
| `core/file_utils.py` | esgo/core/ | Atomik kayıt, yedekleme, güvenli silme |
| `core/download_manager.py` | esgo/core/ | Platform araçlarıyla indirme yönetimi |
| `core/tool_manager.py` | esgo/core/ | Araç mevcutluğu kontrolü |
| `core/tool_downloader.py` | esgo/core/ | Araç indirme ve güncelleme |
| `core/presets_manager.py` | esgo/core/ | Hazır şablon CRUD |
| `core/stats.py` | esgo/core/ | Oturum süresi ve başlatma istatistikleri |
| `core/logger.py` | esgo/core/ | Yapılandırılabilir dosya/konsol loglama |
| `core/i18n.py` | esgo/core/ | Dil seçimi ve `_t()` yönlendirme |
| `core/translations.py` | esgo/core/ | Türkçe/İngilizce çeviri tablosu |
| `core/cli_utils.py` | esgo/core/ | Tek karakter okuma ve sayı girişi yardımcıları |
| `models/game_model.py` | esgo/models/ | `GameEntry` dataclass (oyun veri modeli) |
| `platforms/base.py` | esgo/platforms/ | `BasePlatform` soyut sınıfı |
| `platforms/epic.py` | esgo/platforms/ | Epic Games / Legendary entegrasyonu |
| `platforms/gog.py` | esgo/platforms/ | GOG / gogdl entegrasyonu |
| `platforms/nile.py` | esgo/platforms/ | Amazon Games / nile entegrasyonu |
| `platforms/itch.py` | esgo/platforms/ | Itch.io / butler entegrasyonu |
| `platforms/steam.py` | esgo/platforms/ | Steam / Vapor entegrasyonu (başarımlar, bulut, arkadaşlar) |
| `cli/logs_menu.py` | esgo/cli/ | Oyun/indirme log görüntüleme menüsü |
| `core/help_topics.py` | esgo/core/ | `esgo help <konu>` seçenek rehberi konuları |
| `runners/executor.py` | esgo/runners/ | Oyun başlatma motoru (Wine/Proton/umu-run) |
| `runners/proton_finder.py` | esgo/runners/ | Sistemdeki Proton/Wine sürümlerini tespit |
| `runners/winetricks_mgr.py` | esgo/runners/ | Prefix'e Winetricks kurma ve yönetme |

## CLI Komut Haritası

```
esgo                          → İnteraktif ana menü
esgo run <ID/İsim>            → Oyunu doğrudan başlat
esgo run <ID/İsim> --log      → Loglama ile başlat
esgo run <ID/İsim> --dry-run  → Önizleme (komut yazdır, çalıştırma)
esgo list                     → Kurulu oyunları listele
esgo kill                     → Çalışan tüm oyunları sonlandır
esgo setting <ID>             → Oyun ayarlarını aç
esgo epic                     → Epic Games alt menüsü
esgo gog                      → GOG alt menüsü
esgo amazon                   → Amazon Games alt menüsü
esgo itch                     → Itch.io alt menüsü
esgo doctor                   → Sistem sorun tespiti
esgo dead                     → ESGO verilerini temizle
esgo update-tools             → Araçları güncelle
```
