# ESGO Launcher

**Dil:** Türkçe | [English](README.en.md)

**Tek terminalden çok platformlu oyun başlatıcı.** Epic, GOG, Amazon
Games, itch.io ve Steam kütüphanelerinizi ESGO üzerinden yönetin;
oyunları Wine/Proton ile yapılandırıp başlatın, indirmeleri arka
planda takip edin, kurulu oyunları tek listede toplayın.

ESGO, her platform için o platformun topluluk aracını kullanır
(legendary, gogdl, nile, butler, vapor) ve bu araçları sizin adınıza
indirip günceller. Kendi tescilli başlatıcıyı kurmanıza gerek kalmadan
hesabınıza giriş yapar, oyun listeletin, indirir, doğrular ve başlatır.

## Platformlar ve Araçlar

| Platform | Araç | Not |
|---|---|---|
| Epic Games | [Legendary](https://github.com/derrod/legendary) | Giriş, liste, kurulum, doğrulama |
| GOG | [gogdl](https://github.com/Heroic-Games-Launcher/heroic-gogdl) | Heroic'in GOG indiricisi |
| Amazon Games | [Nile](https://github.com/imLinguin/nile) | |
| itch.io | [Butler](https://itch.io/docs/butler/) | API key ile kütüphane |
| Steam | [Vapor](https://github.com/ByPythonCoder/vapor) | Aurora motoru üzerinde CLI; `steamhost` helper'ı ile DRM oyunları |
| Wine / Proton | Soda, Proton-GE | prefix yönetmeli başlatma |

Araçların hepsi `esgo update-tools` ile `~/.local/share/esgo/bin/`
altına indirilir ve sürümleri takip edilir.

## Öne Çıkanlar

- **Tek kütüphane:** Tüm platformlardan oyunlar tek listede; kurulu
  oyunları tek tuşla ESGO'ya aktarın.
- **İndirme yöneticisi:** Arka plan indirme kuyruğu, kalıcılık
  (yarım kalan indirme kaldığı yerden devam eder), duraklat/sil.
- **Başlatma:** Oyun başına prefix, Wine/Proton seçimi, MangoHud,
  GameMode, Gamescope, sanal masaüstü, DLL override ve daha fazlası.
- **Steam alt menüleri:** Başarımlar, bulut kayıtları
  (listele/senkronize et/sil), arkadaşlar, mağaza arama, mesaj
  gönderme ve ürün anahtarı kullanma.
- **Sağlık kontrolü:** `esgo doctor` kurulumu, araçları ve yolları denetler.
- **Yardım sistemi:** `esgo help <konu>` ile seçenek rehberi.
- **Log görüntüleyici:** Oyun ve indirme loglarına menüden hızlı erişim.
- **Kill yönetimi:** ESGO ile başlayan oyunları listele/sonlandır.

## Kurulum

### Hazır Binary (önerilen)

Releases sayfasından `esgo` binary'sini indirip çalıştırın. İlk
açılışta ayarları (indirme dizini, prefix dizini vb.) yapın; sonra
`esgo update-tools` ile platform araçlarını indirin.

### Kaynaktan Derlemek

```sh
git clone https://github.com/ByPythonCoder/ESGO-Launcher.git
cd ESGO-Launcher
./build.sh          # venv + PyInstaller ile dist/esgo üretir
./dist/esgo --help
```

> Kaynak derlemesi Python 3.10+ ve `venv` ister; `build.sh`
> PyInstaller ve psutil'i venv'e sizin için kurar.

## Hızlı Başlangıç

```sh
esgo                  # interaktif ana menü
esgo update-tools     # tüm platform araçlarını indir/güncelle
esgo doctor           # kurulum sağlık kontrolü
```

Platform akışı (ör. Steam için):

1. Ana menü → **Platform Yönetimi** → platformu seçin (örn. **5) Steam**)
2. **Giriş Yap** — Steam için terminalde vapor açılır; şifrenizi
   yazın veya QR kodunu Steam mobil uygulamasıyla okutun.
3. **Kütüphanedeki Oyunları Listele** → seçtiğiniz oyunu indirin
4. **Kurulu oyunları ESGO'ya aktar** → oyun ana listenize düşer

Not: Steam oturumu Aurora GUI ile paylaşılır; birinden giriş
yapmak diğerinde de oturum açıldığını gösterir. Oyun başlatırken
`steamhost` helper'ının vapor'un yanında olması gerekir
(`update-tools steamhost` bunu da indirir); yoksa DRM'li oyunlar
resmi Steam istemcisini açarak başlar.

## Komutlar

| Komut | Açıklama |
|---|---|
| `esgo run <oyun>` | Belirtilen oyunu başlatır (ID veya isim) |
| `esgo menu <oyun>` | Bir oyunun aksiyon menüsünü doğrudan açar |
| `esgo list` | Kütüphanedeki tüm oyunları numaralarıyla listeler |
| `esgo add` | Yeni oyunu manuel ekleme sihirbazı |
| `esgo setting <oyun>` | Bir oyunun ayarlarını düzenler |
| `esgo settings` | ESGO genel ayarları |
| `esgo uninstall <oyun>` | Oyunu kütüphaneden ve diskten kaldırır |
| `esgo verify <oyun>` | Dosya bütünlüğü doğrulama (şimdilik Epic) |
| `esgo downloads` | İndirme yöneticisi menüsü |
| `esgo logs` | Log görüntüleme menüsü |
| `esgo kill` | Çalışan oyunları listele/sonlandır |
| `esgo doctor` | Kurulum, araçlar ve yollar için sağlık kontrolü |
| `esgo update-tools [araç]` | Araçları indir/güncelle (argümansız: hepsi) |
| `esgo epic \| gog \| amazon \| itch \| steam` | Platform kısayolları (`--login`, `--logout`, `--list`, `--import`) |
| `esgo help [konu]` | Komut/konu yardımı |
| `esgo dead` | (geliştirme aşamasında) |

Platform kısayollarına örnek:

```sh
esgo epic --login
esgo gog --list
esgo update-tools vapor steamhost
```

## Geliştirme

Proje yapısı:

```
esgo/
├── cli/          # menüler ve platform yönetimi sunumu
├── core/         # config, library, download_manager, tool_downloader, i18n...
├── platforms/    # BasePlatform adaptörleri: epic, gog, nile, itch, steam
├── runners/      # başlatma (executor), proton bulma, winetricks
└── models/       # GameEntry veri modeli
```

- Testler: `./venv/bin/python -m pytest` (122 test)
- Derleme: `./build.sh` → `dist/esgo` (tek dosya PyInstaller binary)
- Katkıdan önce `AI_GUIDELINES.md`'deki kuralları okuyun.

## Not

ESGO bağımsız bir projedir; Epic Games, GOG, Amazon, itch.io ve
Valve ile bağlantısı yoktur. Bu proje amatörce ve AI yardımı ile
geliştiriliyor; tek kişi test ettiği için farklı dağıtımlarda sorun
yaşanabilir. Hata bildirimi için Telegram: https://t.me/SadeceNormalBiri
