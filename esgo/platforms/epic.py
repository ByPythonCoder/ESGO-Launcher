# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Epic Games Platform Entegrasyonu Modülü.

`legendary` CLI aracını kullanarak Epic Games kütüphanesine bağlanma, oturum açma/kapatma,
oyunları listeleme, indirme, dosya doğrulama ve kurulu oyunları tespit etme işlemlerini yürütür.
"""

import configparser
import json
import os
import re
import subprocess
from typing import Callable, List, Optional, Tuple

from esgo.core import logger
from esgo.core.i18n import _t
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform


def _legendary_lock_path() -> str:
    """
    Legendary kurulum kilit dosyasının yolunu döndürür.

    Returns:
        str: Kilit dosyası mutlak yolu.
    """
    return os.path.expanduser("~/.config/legendary/installed.json.lock")


def _cmdline_matches_legendary(cmdline: List[str], app_name: str) -> str:
    """
    Komut satırının Legendary kurulum/doğrulama işi olup olmadığını sınıflandırır.

    Args:
        cmdline (List[str]): Süreç komut satırı parçaları.
        app_name (str): Aranan oyun kimliği.

    Returns:
        str: "same" (aynı oyun), "other" (başka legendary işi) veya "no".
    """
    joined: str = " ".join(cmdline).lower()
    if "legendary" not in joined:
        return "no"
    if "install" not in joined and "verify" not in joined and "download" not in joined:
        return "no"
    if app_name.lower() in joined:
        return "same"
    return "other"


def _find_legendary_holder_pids(app_name: str) -> Tuple[List[int], bool]:
    """
    Çalışan Legendary süreçlerini tarar; aynı oyunu kuranları ve başkalarını ayırır.

    Args:
        app_name (str): Başlatılmak istenen oyun kimliği.

    Returns:
        Tuple[List[int], bool]: (aynı oyunun PID listesi, başka iş çalışıyor mu).
            psutil yoksa doğrulanamaz; muhafazakar şekilde (boş, True) döner.
    """
    try:
        import psutil
    except ImportError:
        return [], True
    same: List[int] = []
    foreign: bool = False
    try:
        for proc in psutil.process_iter(["pid", "cmdline"]):
            try:
                cmdline = proc.info.get("cmdline") or []
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if not isinstance(cmdline, list):
                continue
            match: str = _cmdline_matches_legendary([str(c) for c in cmdline], app_name)
            if match == "same":
                same.append(proc.pid)
            elif match == "other":
                foreign = True
    except (OSError, ValueError) as e:
        logger.debug(f"Legendary surec taramasi yarim kaldi: {e}")
    return same, foreign


def ensure_legendary_free(app_name: str) -> bool:
    """
    Legendary kilidinin yeni kurulum için engel olmadığını garantiler.

    Aynı oyunun yetim süreçleri biçilir, sahipsiz kilit silinir. Başka bir
    oyunun kurulumu çalışıyorsa ele dokunulmaz ve False dönülür.

    Args:
        app_name (str): Başlatılmak istenen oyun kimliği.

    Returns:
        bool: Kurulum başlayabilirse True.
    """
    same, foreign = _find_legendary_holder_pids(app_name)
    if same:
        from esgo.core.download_manager import reap_pids

        logger.info(f"Ayni oyunun yetim Legendary surecleri temizleniyor: {same}")
        reap_pids(same)
        same, foreign = _find_legendary_holder_pids(app_name)
    if same or foreign:
        return False
    lock: str = _legendary_lock_path()
    if os.path.exists(lock):
        try:
            os.remove(lock)
            logger.info(f"Bayat Legendary kilidi temizlendi: {lock}")
        except OSError as e:
            logger.warning(f"Bayat kilit silinemedi ({lock}): {e}")
            return False
    return True


def make_legendary_pre_start(app_name: str) -> Callable[[], None]:
    """
    İndirme görevleri için Legendary ön-kontrol kancası üretir.

    Args:
        app_name (str): Kurulacak oyun kimliği.

    Returns:
        Callable[[], None]: `start()` öncesi çağrılır; engelde
            `StartupBlocked` fırlatır.
    """
    def _pre_start() -> None:
        if not ensure_legendary_free(app_name):
            from esgo.core.download_manager import StartupBlocked

            raise StartupBlocked("Hata (Legendary kilitli)", "Başka işlem çalışıyor")

    return _pre_start


def reap_same_app_orphans(app_name: str) -> bool:
    """
    Aynı oyunun çalışır durumdaki Legendary süreçlerini biçer.

    Başka oyunların işlerine dokunulmaz.

    Args:
        app_name (str): Oyunun kimliği.

    Returns:
        bool: Aynı oyuna ait süreç kalmadıysa True.
    """
    same, _foreign = _find_legendary_holder_pids(app_name)
    if same:
        from esgo.core.download_manager import reap_pids

        logger.info(f"Ayni oyunun yetim Legendary surecleri biciliyor: {same}")
        reap_pids(same)
        same, _foreign = _find_legendary_holder_pids(app_name)
    return not same


def make_legendary_pre_stop(app_name: str) -> Callable[[], bool]:
    """
    Tutamaçsız durdurma için Legendary yetim-biçme kancası üretir.

    Args:
        app_name (str): Oyunun kimliği.

    Returns:
        Callable[[], bool]: `stop()` öncesi çağrılır; aynı oyuna ait
            süreç kalmadıysa True döner.
    """
    def _pre_stop() -> bool:
        return reap_same_app_orphans(app_name)

    return _pre_stop


class EpicPlatform(BasePlatform):
    """
    Legendary CLI aracı üzerinden Epic Games platformunu yöneten adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        EpicPlatform örneğini başlatır ve legendary aracının dosya yolunu çözümler.
        """
        self.bin_path: str = get_tool_path("legendary")

    def is_authenticated(self) -> bool:
        """
        Kullanıcının Epic Games hesabında oturum açmış olup olmadığını kontrol eder.

        Returns:
            bool: Giriş yapılmışsa True, aksi halde False.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return False
        try:
            res = subprocess.run([self.bin_path, "status"], capture_output=True, text=True, timeout=10)
            if "<not logged in>" in res.stdout:
                return False
            return "Epic account:" in res.stdout or "Logged in as" in res.stdout or "Account:" in res.stdout
        except Exception as e:
            logger.debug(f"Epic auth kontrol hatasi: {e}")
            return False

    def login(self) -> None:
        """
        Epic Games hesabına legendary aracıyla giriş yapar.

        Tarayıcı üzerinden OAuth authorization kodunu ister ve sisteme kaydeder.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('epic_login_title')} ---")
        print(_t("epic_login_hint"))
        try:
            result = subprocess.run([self.bin_path, "auth"])
            if result.returncode != 0:
                print(f"\n[{_t('error')}] Legendary auth işlemi başarısız oldu (hata kodu: {result.returncode}).")
                print("       Alternatif çözüm: Tarayıcıda Epic Games'e giriş yaptıktan sonra,")
                print("       redirect olan sayfadan 'authorizationCode' değerini kopyalayıp")
                print(f"       şu komutu çalıştırın: {self.bin_path} auth --code <KOD>")
        except FileNotFoundError:
            print(f"\n[{_t('error')}] Legendary binary bulunamadı: {self.bin_path}")
            print("       Lütfen 'esgo update-tools legendary' ile aracı yeniden indirin.")
        except Exception as e:
            print(f"\n[{_t('error')}] Legendary auth sırasında beklenmeyen bir hata oluştu: {e}")
            logger.error(f"Legendary auth hatası: {e}")

    def logout(self) -> None:
        """
        Epic Games oturumunu sonlandırır ve yerel kimlik bilgilerini siler.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print(f"\n--- {_t('epic_logout_title')} ---")
        try:
            subprocess.run([self.bin_path, "auth", "--delete"])
            print(_t("logout_success"))
            logger.info("Epic Games oturumu kapatildi.")
        except Exception as e:
            logger.error(f"Epic logout hatasi: {e}")

    def get_games(self) -> list[dict[str, object]]:
        """
        Epic Games hesabında bulunan tüm oyunların listesini döndürür.

        Returns:
            list[dict[str, object]]: Oyunların app_name ve title bilgilerini içeren liste.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return []

        print(_t("epic_fetching_library"))
        try:
            res = subprocess.run([self.bin_path, "list", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r"\[.*\]", res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                return [{"app_name": g.get("app_name"), "title": g.get("title") or g.get("app_title")} for g in data]
        except Exception as e:
            logger.error(f"Epic listesi alinamadi: {e}")
        return []

    def get_installed_games(self) -> list[dict[str, object]]:
        """
        Legendary tarafından sisteme kurulmuş oyunları ve yapılandırmalarını listeler.

        Returns:
            list[dict[str, object]]: Kurulu oyunların sözlük listesi.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return []

        try:
            res = subprocess.run([self.bin_path, "list-installed", "--json"], capture_output=True, text=True, timeout=30)
            m = re.search(r"\[.*\]", res.stdout, re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                config_path = os.path.expanduser("~/.config/legendary/config.ini")
                leg_conf = configparser.ConfigParser()
                if os.path.exists(config_path):
                    try:
                        leg_conf.read(config_path)
                    except Exception as conf_err:
                        logger.debug(f"Legendary config.ini okunamadi: {conf_err}")

                games: list[dict[str, object]] = []
                for g in data:
                    app_name = g.get("app_name")
                    game_dict: dict[str, object] = {
                        "app_name": app_name,
                        "title": g.get("title") or g.get("app_title"),
                        "exe": g.get("executable"),
                        "path": g.get("install_path"),
                        "prefix": "",
                        "wine": "",
                    }
                    if app_name in leg_conf:
                        if "wine_prefix" in leg_conf[app_name]:
                            game_dict["prefix"] = leg_conf[app_name]["wine_prefix"]
                        if "wine_executable" in leg_conf[app_name]:
                            game_dict["wine"] = leg_conf[app_name]["wine_executable"]
                    games.append(game_dict)
                return games
        except Exception as e:
            logger.error(f"Epic kurulu oyun listesi alinamadi: {e}")
        return []

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen Epic Games oyununu arka plan indirme kuyruğuna ekler ve başlatır.

        Args:
            app_name (str): Oyunun Epic app_name tanımlayıcısı.
            install_path (str): Kurulum yapılacak temel dizin.
            title (str, optional): Oyunun başlığı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        lock_path = _legendary_lock_path()
        from esgo.core.download_manager import DownloadManager

        existing = DownloadManager().find_task_for_app(app_name)
        if existing is not None:
            print(f"[{_t('info')}] {_t('download_already_queued').format(status=existing.status)}")
            return
        if os.path.exists(lock_path) and not ensure_legendary_free(app_name):
            print(f"[{_t('error')}] {_t('epic_lock_exists')}")
            print(f"       {_t('epic_lock_file')}: {lock_path}")
            print(f"       {_t('epic_lock_hint')}")
            return

        print("\n" + _t("epic_download_started").format(title=title or app_name))
        cmd = [self.bin_path, "install", app_name, "-y"]
        if install_path:
            cmd.extend(["--base-path", install_path])

        def verify_install() -> bool:
            installed_games = self.get_installed_games()
            return any(g.get("app_name") == app_name for g in installed_games)

        from esgo.core.download_manager import DownloadManager

        DownloadManager().add_download(
            title or app_name,
            "Epic Games",
            cmd,
            post_check=verify_install,
            resume_meta={"platform": "epic", "app_name": app_name, "title": title, "install_path": install_path},
            pre_start=make_legendary_pre_start(app_name),
            pre_stop=make_legendary_pre_stop(app_name),
        )

    def uninstall_game(self, app_name: str) -> None:
        """
        Belirtilen Epic Games oyununu Legendary üzerinden kaldırır.

        Args:
            app_name (str): Kaldırılacak oyunun app_name tanımlayıcısı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return

        print("\n" + _t("epic_uninstalling").format(app_name=app_name))
        try:
            subprocess.run([self.bin_path, "uninstall", app_name, "-y"], timeout=30)
            logger.info(f"Epic oyunu kaldirildi: {app_name}")
        except Exception as e:
            logger.error(f"Epic kaldirma hatasi ({app_name}): {e}")

    def verify_game(self, app_name: str) -> Optional["DownloadTask"]:
        """
        Oyunun dosya bütünlüğünü Legendary ile doğrular ve onarır.

        Args:
            app_name (str): Doğrulanacak oyunun app_name tanımlayıcısı.

        Returns:
            Optional[DownloadTask]: Kuyruğa eklenen doğrulama görevi;
                araç yoksa None.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_update')}")
            return None

        print("\n" + _t("epic_verifying").format(app_name=app_name))
        cmd = [self.bin_path, "verify", app_name, "-y"]
        from esgo.core.download_manager import DownloadManager

        return DownloadManager().add_download(
            app_name + f" ({_t('verify_suffix')})",
            "Epic Games",
            cmd,
            resume_meta={"platform": "epic-verify", "app_name": app_name, "title": app_name, "install_path": ""},
            pre_start=make_legendary_pre_start(app_name),
            pre_stop=make_legendary_pre_stop(app_name),
        )

