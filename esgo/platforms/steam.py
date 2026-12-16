# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Steam Platform Entegrasyonu Modülü.

`vapor` CLI aracını (Aurora'nın legendary tarzı komut arayüzü) kullanarak
Steam kütüphanesine bağlanma, oturum açma/kapatma, oyunları listeleme,
indirme, doğrulama ve kurulu oyunları tespit etme işlemlerini yürütür.

Vapor, legendary/gogdl ile aynı desende harici bir araçtır: makine çıktısı
`--json` ile stdout'tan alınır, ilerleme/promptlar stderr'de kalır.
"""

import json
import os
import random
import re
from pathlib import Path
from typing import List, Optional

from esgo.core import logger
from esgo.core.i18n import _t
from esgo.core.process_runner import run_capture, run_inherit
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform


def _loads_json(text: str):
    """
    Vapor çıktısındaki JSON'u ayrıştırır.

    Vapor `--json` modunda stdout'a yalnızca JSON basar; yine de çıktıda
    karışık metin olabileceği durumlara karşı ilk köşeli ayraç bloğuna düşer.

    Args:
        text (str): Ayrıştırılacak metin.

    Returns:
        object: Ayrıştırılmış JSON verisi veya None.
    """
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        # Düz JSON değilse ayraç bloğu çıkarımı denenir (aşağıda).
        pass
    for opener, closer in (("[", "]"), ("{", "}")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except ValueError:
                continue
    return None


_ACF_KV_RE = re.compile(r'"(appid|name|installdir|SizeOnDisk)"\s+"([^"]*)"')


def _scan_library_manifests(library_root: str) -> List[dict[str, object]]:
    """
    `<library_root>/steamapps/appmanifest_*.acf` dosyalarından kurulu oyunları çıkarır.

    vapor `list-installed` yalnızca kayıtlı Steam kütüphanelerini taradığı için
    ESGO'nun indirme dizinine `--library` ile kurulan oyunlar listede görünmez;
    bu tarama manifestlerden onları tamamlar.

    Args:
        library_root: `steamapps` klasörünü içeren kütüphane kökü.

    Returns:
        vapor `list-installed` kaydıyla aynı biçimde sözlükler
        (`app_id`, `name`, `install_dir`, `library`).
    """
    steamapps = Path(library_root) / "steamapps"
    found: List[dict[str, object]] = []
    if not steamapps.is_dir():
        return found
    for manifest in sorted(steamapps.glob("appmanifest_*.acf")):
        app_id_str = manifest.stem.removeprefix("appmanifest_")
        if not app_id_str.isdigit():
            continue
        try:
            text = manifest.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            logger.debug(f"Manifest okunamadi ({manifest}): {e}")
            continue
        fields: dict[str, str] = {}
        for key, value in _ACF_KV_RE.findall(text):
            fields.setdefault(key, value)
        name = fields.get("name") or app_id_str
        install_dir_name = fields.get("installdir") or name
        try:
            size_on_disk = int(fields.get("SizeOnDisk") or 0)
        except ValueError:
            size_on_disk = 0
        found.append({
            "app_id": int(app_id_str),
            "name": name,
            "install_dir": str(steamapps / "common" / install_dir_name),
            "library": str(library_root),
            "size_on_disk": size_on_disk,
        })
    return found


def _steam_libraryfolders_path() -> Optional[Path]:
    """
    Steam `libraryfolders.vdf` dosyasının ilk mevcut konumunu döndürür.

    Returns:
        Mevcut dosya yolu; bilinen konumların hiçbiri yoksa None.
    """
    candidates: List[Path] = []
    steam_root_env = os.environ.get("STEAM_ROOT", "")
    if steam_root_env:
        candidates.append(Path(steam_root_env) / "steamapps" / "libraryfolders.vdf")
    candidates.append(Path.home() / ".local" / "share" / "Steam" / "steamapps" / "libraryfolders.vdf")
    candidates.append(Path.home() / ".steam" / "steam" / "steamapps" / "libraryfolders.vdf")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _steam_client_running() -> bool:
    """
    Resmi Steam istemcisinin çalışıp çalışmadığını söyler.

    Returns:
        `pgrep -x steam` eşleşme bulursa True; pgrep yoksa veya eşleşme yoksa False.
    """
    try:
        res = run_capture(["pgrep", "-x", "steam"], timeout=5)
        return res.returncode == 0
    except Exception as e:
        logger.debug(f"Steam surec kontrolu yapilamadi: {e}")
        return False


def ensure_library_registered(library_root: str) -> bool:
    """
    ESGO kütüphane dizinini Steam'in `libraryfolders.vdf` dosyasına kaydeder.

    vapor yalnızca kayıtlı kütüphaneleri gördüğü için (`list-installed` ve
    `launch`), `--library` kurulumlarının başlatılabilmesi bu kayda bağlıdır.
    Kayıt yoksa yedek alınıp atomik yazılır; Steam istemcisi çalışıyorsa
    (çıkışta dosyayı ezer) veya dosya bulunamazsa kayıt atlanır.

    Args:
        library_root: Kaydedilecek kütüphane kökü (`steamapps` klasörünü içeren).

    Returns:
        Kütüphane kayıtlıysa (önceden veya bu çağrıyla) True.
    """
    if not library_root:
        return False
    root_abs = str(Path(library_root).expanduser().resolve())
    vdf_path = _steam_libraryfolders_path()
    if vdf_path is None:
        logger.debug("libraryfolders.vdf bulunamadi, kayit atlandi.")
        return False
    try:
        text = vdf_path.read_text(encoding="utf-8")
    except OSError as e:
        logger.warning(f"libraryfolders.vdf okunamadi ({vdf_path}): {e}")
        return False
    if root_abs in text:
        return True
    if _steam_client_running():
        print("[UYARI] Steam istemcisi calisiyor; kutuphane kaydi atlandi (Steam kapaninca tekrar deneyin).")
        logger.warning("Steam calisirken libraryfolders.vdf duzenlenmedi.")
        return False

    indices = [int(m) for m in re.findall(r'"(\d+)"\s*\{', text)]
    next_index = (max(indices) + 1) if indices else 0
    apps_lines = ""
    for entry in _scan_library_manifests(root_abs):
        apps_lines += f'\t\t\t"{entry["app_id"]}"\t\t"{entry["size_on_disk"]}"\n'
    new_entry = (
        f'\t"{next_index}"\n'
        f"\t{{\n"
        f'\t\t"path"\t\t"{root_abs}"\n'
        f'\t\t"label"\t\t""\n'
        f'\t\t"contentid"\t\t"{random.getrandbits(63)}"\n'
        f'\t\t"totalsize"\t\t"0"\n'
        f'\t\t"apps"\n'
        f"\t\t{{\n"
        f"{apps_lines}"
        f"\t\t}}\n"
        f"\t}}\n"
    )
    stripped = text.rstrip()
    if not stripped.endswith("}"):
        logger.warning("libraryfolders.vdf beklenen bicimde degil, kayit atlandi.")
        return False
    new_text = stripped[:-1] + new_entry + "}\n"
    try:
        from esgo.core.file_utils import create_file_backup

        create_file_backup(str(vdf_path))
        tmp_path = vdf_path.with_name(vdf_path.name + ".tmp-esgo")
        tmp_path.write_text(new_text, encoding="utf-8")
        tmp_path.replace(vdf_path)
    except OSError as e:
        logger.warning(f"libraryfolders.vdf yazilamadi ({vdf_path}): {e}")
        return False
    print(f"[BİLGİ] ESGO kütüphanesi Steam'e kaydedildi: {root_abs}")
    logger.info(f"Steam kutuphanesi kaydedildi: {root_abs}")
    return True


def _is_game_entry(entry: dict) -> bool:
    """
    Vapor kaydının oyun olarak listelenip listelenemeyeceğini söyler.

    vapor `list` çıktısı oyunlar dışında araçları (Dedicated Server
    ikilileri dahil), videoları, demoları ve uygulamaları da döker;
    `kind` alanı yalnızca oyunları süzer. Alanı olmayan kayıtlar
    (eski biçim) oyun sayılır.

    Args:
        entry: Tek bir vapor uygulama kaydı.

    Returns:
        Kayıt oyun olarak listelenebilirse True.
    """
    kind = entry.get("kind")
    return kind is None or kind == "game"


class SteamPlatform(BasePlatform):
    """
    Vapor CLI aracı üzerinden Steam platformunu yöneten adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        SteamPlatform örneğini başlatır ve vapor aracının dosya yolunu çözümler.
        """
        self.bin_path: str = get_tool_path("vapor")

    def _require_bin(self) -> bool:
        """
        Vapor binary'si yoksa hata basıp False döndürür.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return False
        return True

    def is_authenticated(self) -> bool:
        """
        Kullanıcının Steam hesabında oturum açıp açmadığını kontrol eder.

        Returns:
            bool: Giriş yapılmışsa True, aksi halde False.
        """
        if not self._require_bin():
            return False
        try:
            res = run_capture([self.bin_path, "--json", "status"], timeout=60)
            data = _loads_json(res.stdout)
            return isinstance(data, dict) and bool(data.get("logged_in"))
        except Exception as e:
            logger.debug(f"Steam auth kontrol hatasi: {e}")
            return False

    def login(self) -> None:
        """
        Steam hesabına vapor aracıyla giriş yapar.

        Terminal vapor'a devredilir; şifre (gizli prompt) veya QR kodu
        (Steam mobil uygulaması) ile giriş yapılır. Kayıtlı oturum Aurora
        GUI ile paylaşılır.
        """
        if not self._require_bin():
            return

        print(f"\n--- {_t('steam_login_title')} ---")
        print(_t("steam_login_hint"))
        try:
            choice = input(_t("steam_login_choice")).strip().lower()
        except EOFError:
            choice = ""
        cmd = [self.bin_path, "auth", "--qr"] if choice == "q" else [self.bin_path, "auth"]
        try:
            returncode = run_inherit(cmd)
            if returncode != 0:
                print(f"\n[{_t('error')}] Vapor auth işlemi başarısız oldu (hata kodu: {returncode}).")
        except FileNotFoundError:
            print(f"\n[{_t('error')}] Vapor binary bulunamadı: {self.bin_path}")
        except Exception as e:
            print(f"\n[{_t('error')}] Vapor auth sırasında beklenmeyen bir hata oluştu: {e}")
            logger.error(f"Vapor auth hatası: {e}")

    def logout(self) -> None:
        """
        Steam oturumunu sonlandırır ve yerel kayıtlı oturumu siler.

        Dikkat: Kayıtlı oturum Aurora GUI ile paylaşıldığı için vapor
        `auth --delete` Aurora'da da çıkış yapar.
        """
        if not self._require_bin():
            return

        print(f"\n--- {_t('steam_logout_title')} ---")
        print(_t("steam_logout_warn"))
        try:
            res = run_capture([self.bin_path, "--json", "status"], timeout=60)
            data = _loads_json(res.stdout)
            accounts = data.get("accounts") if isinstance(data, dict) else None
            account = accounts[0].get("account") if accounts else None
            if not account:
                print(f"[{_t('info')}] {_t('no_games')}")
                return
            run_inherit([self.bin_path, "auth", "--delete", str(account)], timeout=30)
            print(_t("logout_success"))
            logger.info("Steam oturumu kapatildi.")
        except Exception as e:
            logger.error(f"Steam logout hatasi: {e}")

    def get_games(self) -> list[dict[str, object]]:
        """
        Steam hesabında bulunan tüm oyunların listesini döndürür.

        Returns:
            list[dict[str, object]]: Oyunların app_name (appid) ve title bilgilerini içeren liste.
        """
        if not self._require_bin():
            return []

        print(_t("steam_fetching_library"))
        try:
            res = run_capture([self.bin_path, "--json", "list", "--slim"], timeout=180)
            data = _loads_json(res.stdout)
            if not isinstance(data, list):
                # Eski vapor ikilileri --slim'i tanımaz (stderr'e hata basar); tam listeye düş.
                res = run_capture([self.bin_path, "--json", "list"], timeout=180)
                data = _loads_json(res.stdout)
            if isinstance(data, list):
                return [
                    {"app_name": str(g.get("app_id")), "title": g.get("name")}
                    for g in data
                    if isinstance(g, dict) and g.get("app_id") is not None and _is_game_entry(g)
                ]
        except Exception as e:
            logger.error(f"Steam listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Vapor tarafından sisteme kurulmuş oyunları listeler.

        Returns:
            list[dict[str, object]]: Kurulu oyunların sözlük listesi.
            `exe` alanı boştur; Steam oyunları vapor üzerinden başlatılır.
        """
        if not self._require_bin():
            return []

        entries: list[dict[str, object]] = []
        try:
            res = run_capture([self.bin_path, "--json", "list-installed"], timeout=60)
            data = _loads_json(res.stdout)
            if isinstance(data, list):
                entries = [g for g in data if isinstance(g, dict)]
        except Exception as e:
            logger.error(f"Steam kurulu oyun listesi alinamadi: {e}")

        # vapor yalnızca kayıtlı Steam kütüphanelerini tarar; ESGO indirme
        # dizinine (--library) kurulan oyunlar manifestlerinden tamamlanır.
        seen_ids = {str(g.get("app_id")) for g in entries}
        try:
            from esgo.core.config import load_config

            download_path = load_config().download_path
        except Exception as cfg_err:
            logger.debug(f"Kurulu oyun taraması için config okunamadi: {cfg_err}")
            download_path = ""
        if download_path:
            for extra in _scan_library_manifests(download_path):
                if str(extra["app_id"]) not in seen_ids:
                    entries.append(extra)

        return [
            {
                "app_name": str(g.get("app_id")),
                "title": g.get("name"),
                "exe": "",
                "path": g.get("install_dir"),
                "prefix": g.get("library", ""),
                "wine": "",
            }
            for g in entries
            if g.get("app_id") is not None and _is_game_entry(g)
        ]

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen Steam oyununu arka plan indirme kuyruğuna ekler ve başlatır.

        Args:
            app_name (str): Oyunun Steam appid tanımlayıcısı.
            install_path (str): Kütüphane dizini (`steamapps` klasörünü içerecek kök).
            title (str, optional): Oyunun başlığı.
        """
        if not self._require_bin():
            return

        from esgo.core.download_manager import DownloadManager

        existing = DownloadManager().find_task_for_app(app_name)
        if existing is not None:
            print(f"[{_t('info')}] {_t('download_already_queued').format(status=existing.status)}")
            return

        if install_path:
            ensure_library_registered(install_path)

        print("\n" + _t("steam_download_started").format(title=title or app_name))
        cmd = [self.bin_path, "install", str(app_name), "-y"]
        if install_path:
            cmd.extend(["--library", install_path])

        def verify_install() -> bool:
            installed_games = self.get_installed_games()
            return any(g.get("app_name") == app_name for g in installed_games)

        DownloadManager().add_download(
            title or app_name,
            "Steam",
            cmd,
            post_check=verify_install,
            resume_meta={"platform": "steam", "app_name": app_name, "title": title, "install_path": install_path},
        )

    def uninstall_game(self, app_name: str) -> None:
        """
        Belirtilen Steam oyununu Vapor üzerinden kaldırır.

        Args:
            app_name (str): Oyunun Steam appid tanımlayıcısı.
        """
        if not self._require_bin():
            return

        print("\n" + _t("steam_uninstalling").format(app_name=app_name))
        try:
            run_inherit([self.bin_path, "uninstall", str(app_name), "-y"])
            logger.info(f"Steam oyunu kaldirildi: {app_name}")
        except Exception as e:
            logger.error(f"Steam kaldirma hatasi ({app_name}): {e}")

    def verify_game(self, app_name: str) -> Optional["DownloadTask"]:
        """
        Oyunun dosya bütünlüğünü vapor ile doğrular.

        Args:
            app_name (str): Oyunun Steam appid tanımlayıcısı.

        Returns:
            Optional[DownloadTask]: Kuyruğa eklenen doğrulama görevi;
                araç yoksa None.
        """
        if not self._require_bin():
            return None

        print("\n" + _t("steam_verifying").format(app_name=app_name))
        cmd = [self.bin_path, "verify", str(app_name)]
        from esgo.core.download_manager import DownloadManager

        return DownloadManager().add_download(
            app_name + f" ({_t('verify_suffix')})",
            "Steam",
            cmd,
            resume_meta={"platform": "steam-verify", "app_name": app_name, "title": app_name, "install_path": ""},
        )

    # -- Steam'e ozel ek islevler (BasePlatform'da yok; Platform Yonetimi menu kollarini besler) --

    def achievements(self, app_ref: str) -> Optional[dict[str, object]]:
        """
        Bir oyunun basarim listesini ve kilit durumunu vapor'dan alir.

        Args:
            app_ref (str): AppID veya oyun adi.

        Returns:
            Optional[dict[str, object]]: vapor JSON objesi; hata/veri yoksa None.
        """
        if not self._require_bin():
            return None
        try:
            res = run_capture([self.bin_path, "--json", "achievements", str(app_ref)], timeout=180)
            data = _loads_json(res.stdout)
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.error(f"Steam basarimlari alinamadi: {e}")
            return None

    def cloud_list(self, app_ref: str) -> Optional[dict[str, object]]:
        """
        Bir oyunun Steam Cloud kayit listesini vapor'dan alir.

        Args:
            app_ref (str): AppID veya oyun adi (kurulu oyun olmali).

        Returns:
            Optional[dict[str, object]]: vapor JSON objesi; hata/veri yoksa None.
        """
        if not self._require_bin():
            return None
        try:
            res = run_capture([self.bin_path, "--json", "cloud-list", str(app_ref)], timeout=180)
            data = _loads_json(res.stdout)
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.error(f"Steam cloud listesi alinamadi: {e}")
            return None

    def cloud_sync(self, app_ref: str, keep: Optional[str] = None) -> int:
        """
        Steam Cloud kayitlarini vapor uzerinden senkronize eder (terminal devralinir).

        Args:
            app_ref (str): AppID veya oyun adi.
            keep (str, optional): Cakismada kullanilacak taraf: "keep-local" veya "keep-cloud".

        Returns:
            int: Vapor cikis kodu (0 basari).
        """
        if not self._require_bin():
            return 1
        cmd = [self.bin_path, "cloud-sync", str(app_ref)]
        if keep in ("keep-local", "keep-cloud"):
            cmd.append(f"--{keep}")
        try:
            return run_inherit(cmd)
        except Exception as e:
            logger.error(f"Steam cloud sync hatasi: {e}")
            return 1

    def cloud_delete(self, app_ref: str, names: list[str]) -> int:
        """
        Buluttan kayit siler (onay ESGO menusunde alinmistir; vapor'a -y verilir).

        Args:
            app_ref (str): AppID veya oyun adi.
            names (list[str]): Silinecek bulut dosyasi adlari (raw).

        Returns:
            int: Vapor cikis kodu (0 basari).
        """
        if not self._require_bin():
            return 1
        if not names:
            return 2
        try:
            return run_inherit([self.bin_path, "cloud-delete", str(app_ref), *names, "-y"])
        except Exception as e:
            logger.error(f"Steam cloud silme hatasi: {e}")
            return 1

    def friends(self) -> Optional[list[dict[str, object]]]:
        """
        Arkadas listesini ve cevrimici durumlarini vapor'dan alir.

        Returns:
            Optional[list[dict[str, object]]]: vapor JSON listesi; hata/veri yoksa None.
        """
        if not self._require_bin():
            return None
        try:
            res = run_capture([self.bin_path, "--json", "friends"], timeout=180)
            data = _loads_json(res.stdout)
            return data if isinstance(data, list) else None
        except Exception as e:
            logger.error(f"Steam arkadas listesi alinamadi: {e}")
            return None

    def search(self, term: str) -> Optional[list[dict[str, object]]]:
        """
        Magazada isimle arama yapar (giris gerekmez).

        Args:
            term (str): Arama terimi.

        Returns:
            Optional[list[dict[str, object]]]: vapor JSON listesi; hata/veri yoksa None.
        """
        if not self._require_bin():
            return None
        try:
            res = run_capture([self.bin_path, "--json", "search", str(term)], timeout=120)
            data = _loads_json(res.stdout)
            return data if isinstance(data, list) else None
        except Exception as e:
            logger.error(f"Steam aramasi basarisiz: {e}")
            return None

    def send_message(self, target: str, text: str) -> int:
        """
        Bir arkadasa tek seferlik mesaj gonderir (terminal devralinir).

        Returns:
            int: Vapor cikis kodu (0 basari).
        """
        if not self._require_bin():
            return 1
        try:
            return run_inherit([self.bin_path, "send", str(target), str(text)])
        except Exception as e:
            logger.error(f"Steam mesaj gonderme hatasi: {e}")
            return 1

    def activate(self, key: str) -> int:
        """
        Steam urun anahtarini hesapta kullanir (terminal devralinir).

        Returns:
            int: Vapor cikis kodu (0 basari).
        """
        if not self._require_bin():
            return 1
        try:
            return run_inherit([self.bin_path, "activate", str(key)])
        except Exception as e:
            logger.error(f"Steam anahtar kullanma hatasi: {e}")
            return 1
