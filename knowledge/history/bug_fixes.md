# Bug Fixes

- 2026-07-18: Sabit Wine Süreçlerini Öldürme (Bug) Düzeltmesi
  - Modül: `esgo/core/game_tracker.py`
  - Sorun: `kill_game_by_pid_file` fonksiyonu hedeflenen oyuna bakılmaksızın tüm `wine`, `wine64` ve `wineserver` süreçlerini körlemesine kapatıyordu (System-wide Wine process kill).
  - Çözüm: Ortam değişkenleri (`environ()`) üzerinden `WINEPREFIX` veya `STEAM_COMPAT_DATA_PATH` değerleri ile hedef oyunun prefix'i karşılaştırılarak (strict isolation) kill komutunun sadece hedef oyuna gitmesi sağlandı.
