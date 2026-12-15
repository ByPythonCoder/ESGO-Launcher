# Product Context: ESGO Launcher

## Kullanıcı Problemleri ve Çözümler

| Problem | Çözüm |
|---------|-------|
| Farklı mağazalar için ayrı ağır istemciler açmak gerekiyor | Tüm platformlar tek `esgo` komutunda toplandı |
| Wine prefix ve Proton ayarları karmaşık, manual uğraş gerekiyor | Oyun bazında preset şablonlar ve zengin ayar menüsü |
| Arka planda unutulan yetim Wine/Proton süreçleri | PID/SID izleme sistemi; `esgo kill` ile tek komut temizlik |
| Hangi DLL override'ın ne işe yaradığı belirsiz | İnteraktif DLL menüsü ile açıklamalı seçimler |
| Gamescope/MangoHud/GameMode kurulumu zorlu | Tek tuş toggle ile etkinleştirme/devre dışı bırakma |
| Sistem dizinlerinin yanlışlıkla silinme riski | `validate_safe_delete_path()` ile kritik dizin koruması |

## Kullanıcı Deneyimi (UX) ve Etkileşim Akışı

```
esgo başlat
    │
    ├── Argüman yok → İnteraktif Ana Menü
    │       1) Yüklü Oyunlar
    │       2) Platform Yönetimi (Epic/GOG/Amazon/Itch/Steam)
    │       3) Ayarlar
    │       4) İstatistikler
    │       5) İndirmeler
    │       q) Çıkış
    │
    ├── esgo run <isim>  → Oyunu doğrudan başlat
    ├── esgo list        → Oyun listesi
    ├── esgo kill        → Tüm aktif oyunları sonlandır
    ├── esgo setting <N> → Oyun ayarları düzenle
    ├── esgo doctor      → Sistem sorun tespiti
    └── esgo dead        → Temizlik/sıfırlama
```

## Oyun Yönetimi Akışı

```
Oyun Ekle
  ├── Manuel (.exe yolu + Wine/Proton ayarları)
  ├── Epic Games İçe Aktarma (legendary ile tespit)
  ├── GOG İçe Aktarma (gogdl ile tespit)
  └── Amazon/Itch/Steam (nile/butler/vapor)

Oyun Başlat
  ├── Wine/Proton ortam hazırlığı
  ├── (Opsiyonel) Winetricks paket kurulumu
  ├── Komut zinciri oluşturma (Gamescope/MangoHud/GameMode)
  ├── SID izolasyonlu başlatma
  └── Oturum istatistikleri kaydı

Oyun Sonlandır
  ├── Doğal kapanma (exit kodu takibi)
  └── esgo kill → SID + exe + prefix eşleşmeli güvenli kill
```

## Çok Dilli Destek (i18n)

* Desteklenen diller: **Türkçe** (`tr`) ve **İngilizce** (`en`)
* Aktif dil `config.json → language` alanıyla ayarlanır
* Çeviriler `esgo/core/translations.py` içindeki sözlükte
* `_t('anahtar')` → `esgo/core/i18n.py` üzerinden çağrılır
* Eksik çeviri anahtarı → anahtar dizesinin kendisi gösterilir (hata vermez)

## Güvenlik UX Prensipleri

* Yıkıcı işlemler (silme, sıfırlama) onay ister
* `--force` bayrağı olmadan kritik silme yapılmaz
* Hata mesajları kullanıcıya anlamlı açıklama sunar (internal detay gizlenir)
* Debug-level teknik bilgi yalnızca log dosyasına yazılır

