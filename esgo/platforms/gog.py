# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
GOG Platform Entegrasyonu Modülü.

`gogdl` CLI aracı ve GOG Web API'leri üzerinden kullanıcı kütüphanesini çekme,
oturum yönetimi (OAuth token & refresh token), indirme ve kurulu oyunları otomatik içe aktarma işlemlerini yürütür.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional, Set

from esgo.core import logger
from esgo.core.config import CONFIG_DIR, load_config
from esgo.core.file_utils import safe_json_save
from esgo.core.i18n import _t
from esgo.core.tool_manager import get_tool_path
from esgo.platforms.base import BasePlatform

GOGDL_CLIENT_ID: str = os.environ.get("ESGO_GOG_CLIENT_ID", "46899977096215655")
GOGDL_CLIENT_SECRET: str = os.environ.get(
    "ESGO_GOG_CLIENT_SECRET",
    "9d85c43b1482497dbbce61f6e4aa173a433796eeae2ca8c5f6129f2dc4de46d9",
)


class GogPlatform(BasePlatform):
    """
    GOG platformu için gogdl CLI ve REST API adaptör sınıfı.
    """

    def __init__(self) -> None:
        """
        GogPlatform örneğini başlatır ve kimlik doğrulama dosyası yolunu yapılandırır.
        """
        self.bin_path: str = get_tool_path("gogdl")
        self.auth_file: str = str(Path(CONFIG_DIR) / "gog_auth.json")

    def _get_token_data(self) -> dict[str, object]:
        """
        Kimlik doğrulama dosyasından gogdl ile uyumlu token verilerini okur.

        Returns:
            dict[str, object]: Token ve kullanıcı oturum verileri.
        """
        if not os.path.exists(self.auth_file):
            return {}
        try:
            with open(self.auth_file, "r", encoding="utf-8") as f:
                root: dict[str, object] = json.load(f)
            if GOGDL_CLIENT_ID in root and isinstance(root[GOGDL_CLIENT_ID], dict):
                return root[GOGDL_CLIENT_ID]
            return root
        except Exception as e:
            logger.debug(f"GOG token dosyasi okunamadi: {e}")
            return {}

    def _save_token_data(self, data: dict[str, object]) -> None:
        """
        Token verilerini gogdl ile uyumlu biçimde diske atomik kaydeder.

        Args:
            data (dict[str, object]): Kaydedilecek token verileri.
        """
        root: dict[str, object] = {}
        if os.path.exists(self.auth_file):
            try:
                with open(self.auth_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        root = loaded
            except Exception as e:
                logger.debug(f"Eski GOG auth dosyasi okunamadi, yeni olusturuluyor: {e}")
                root = {}

        root[GOGDL_CLIENT_ID] = data
        safe_json_save(self.auth_file, root)
        try:
            os.chmod(self.auth_file, 0o600)
        except OSError as e:
            logger.warning(f"GOG token dosyasi izinleri kisitlanamadi: {e}")

    def _refresh_token_if_needed(self) -> str:
        """
        Mevcut refresh_token'ı kullanarak yeni bir access_token alır ve kaydeder.

        Returns:
            str: Yenilenen access_token veya başarısız olursa boş string.
        """
        token_data = self._get_token_data()
        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            return ""

        url = "https://auth.gog.com/token"
        params = {
            "client_id": GOGDL_CLIENT_ID,
            "client_secret": GOGDL_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
        enc_data = urllib.parse.urlencode(params).encode("utf-8")
        req = urllib.request.Request(url, data=enc_data, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as res:
                new_data = json.loads(res.read().decode("utf-8"))
        except Exception as e:
            logger.error(f"GOG token yenileme hatasi: {e}")
            return ""

        if "access_token" in new_data:
            new_data["loginTime"] = time.time()
            token_data.update(new_data)
            self._save_token_data(token_data)
            return str(new_data["access_token"])
        return ""

    def is_authenticated(self) -> bool:
        """
        Kullanıcının GOG hesabında geçerli bir oturumu olup olmadığını kontrol eder.

        Returns:
            bool: Oturum geçerliyse True, aksi halde False.
        """
        if not self.bin_path:
            return False
        token_data = self._get_token_data()
        access_token = token_data.get("access_token")
        if not access_token:
            return False

        url = "https://embed.gog.com/account/getFilteredProducts?mediaType=1&page=1"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {access_token}")
        req.add_header("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36")
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                if res.status == 200:
                    return True
        except urllib.error.HTTPError as he:
            if he.code == 401:
                new_token = self._refresh_token_if_needed()
                return bool(new_token)
        except Exception as e:
            logger.debug(f"GOG is_authenticated kontrol hatasi: {e}")
        return False

    def login(self) -> None:
        """
        Kullanıcıdan GOG OAuth authorization kodunu alarak oturum açma işlemini tamamlar.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_gogdl')}")
            return

        print(f"\n--- {_t('gog_login_title')} ---")
        login_url = (
            f"https://login.gog.com/auth?client_id={GOGDL_CLIENT_ID}"
            f"&redirect_uri=https%3A%2F%2Fembed.gog.com%2Fon_login_success%3Forigin%3Dclient"
            f"&response_type=code&layout=default"
        )
        print(_t("gog_login_step1"))
        print(f"   {login_url}\n")
        print(_t("gog_login_step2"))
        print(_t("gog_login_step2b"))

        entered = input(f"\n{_t('gog_code_prompt')}: ").strip()
        if not entered:
            print(f"[{_t('cancel')}] {_t('login_cancelled')}")
            return

        code = entered
        if "code=" in entered:
            try:
                parsed = urllib.parse.urlparse(entered)
                queries = urllib.parse.parse_qs(parsed.query)
                if "code" in queries:
                    code = queries["code"][0]
            except Exception as e:
                logger.debug(f"GOG kod parse hatasi: {e}")

        print(f"\n{_t('gog_verifying_login')}")
        cmd = [self.bin_path, "--auth-config-path", self.auth_file, "auth", "--code", code]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if res.returncode == 0:
                print(f"[{_t('success')}] {_t('gog_login_success')}")
                logger.info("GOG giris basarili.")
            else:
                print(f"[{_t('error')}] {_t('gog_login_failed').format(output=res.stderr or res.stdout)}")
        except Exception as e:
            print(f"[{_t('error')}] {_t('gog_login_error').format(error=e)}")
            logger.error(f"GOG login hatasi: {e}")

    def logout(self) -> None:
        """
        GOG oturumunu sonlandırır ve yerel auth dosyasını siler.
        """
        print(f"\n--- {_t('gog_logout_title')} ---")
        if os.path.exists(self.auth_file):
            try:
                os.remove(self.auth_file)
                print(f"[{_t('success')}] {_t('gog_logout_success')}")
                logger.info("GOG oturumu kapatildi.")
            except Exception as e:
                print(f"[{_t('error')}] {_t('gog_logout_failed').format(error=e)}")
                logger.error(f"GOG logout hatasi: {e}")
        else:
            print(f"[{_t('info')}] {_t('gog_no_session')}")

    def get_games(self) -> List[dict[str, object]]:
        """
        GOG API üzerinden kullanıcının sahip olduğu tüm oyunları sayfalayarak çeker.

        Returns:
            List[dict[str, object]]: Oyunların app_name ve title bilgilerini içeren liste.
        """
        if not self.bin_path:
            return []

        token_data = self._get_token_data()
        access_token = token_data.get("access_token", "")

        if not access_token:
            access_token = self._refresh_token_if_needed()

        if not access_token:
            print(f"[{_t('error')}] {_t('gog_invalid_session')}")
            return []

        print(f"\n{_t('gog_fetching_library')}")
        games: List[dict[str, object]] = []
        page = 1
        while True:
            url = f"https://embed.gog.com/account/getFilteredProducts?mediaType=1&page={page}"
            req = urllib.request.Request(url)
            req.add_header("Authorization", f"Bearer {access_token}")
            req.add_header("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36")
            try:
                with urllib.request.urlopen(req, timeout=15) as res:
                    data: dict[str, object] = json.loads(res.read().decode("utf-8"))
            except urllib.error.HTTPError as he:
                if he.code == 401:
                    access_token = self._refresh_token_if_needed()
                    if not access_token:
                        break
                    continue
                logger.error(f"GOG kütüphanesi çekme hatası (Sayfa {page}): {he}")
                break
            except Exception as e:
                logger.error(f"GOG kütüphanesi çekme hatası (Sayfa {page}): {e}")
                break

            products = data.get("products", [])
            if not products:
                break
            for p in products:
                title = str(p.get("title", ""))
                app_name = str(p.get("id", ""))
                games.append({"app_name": app_name, "title": title})
            total_pages = int(data.get("totalPages", 1))
            if page >= total_pages:
                break
            page += 1

        return sorted(games, key=lambda x: x["title"].lower())

    def _candidate_install_dirs(self) -> List[str]:
        """
        GOG oyunlarının kurulu olabileceği varsayılan sistem dizinlerini tarar.

        Returns:
            List[str]: Aday dizin yollarının listesi.
        """
        config = load_config()
        roots = [
            config.download_path,
            os.path.expanduser("~/Games/Heroic"),
            os.path.expanduser("~/Games/GOG"),
            os.path.expanduser("~/GOG Games"),
        ]
        candidates: List[str] = []
        seen: Set[str] = set()

        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            for entry in os.listdir(root):
                path = os.path.realpath(str(Path(root) / entry))
                if path in seen or not os.path.isdir(path):
                    continue
                if entry.startswith("."):
                    continue
                candidates.append(path)
                seen.add(path)
        return candidates

    def _parse_import_output(self, stdout: str) -> dict[str, object]:
        """
        gogdl import komutunun stdout çıktısındaki JSON nesnesini ayrıştırır.

        Args:
            stdout (str): Komut çıktısı.

        Returns:
            dict[str, object]: Ayrıştırılmış JSON sözlüğü.
        """
        if not stdout:
            return {}
        try:
            match = re.search(r"\{.*\}", stdout, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else {}
        except json.JSONDecodeError as e:
            logger.debug(f"GOG import JSON decode hatasi: {e}")
        return {}

    def _find_windows_exe(self, install_path: str) -> str:
        """
        Oyun kurulum klasöründe en uygun ana Windows çalıştırılabilir dosyasını (.exe) tespit eder.

        Sıralama: klasör adıyla eşleşen exe > en sığ derinlikteki exe.
        Araç/editör/yedek dizinleri (`Exporters`, `Editor`, `Tools` vb.) ve
        kurulumcu/yapılandırma exe'leri elenir; dosya sırası belirsizliğe
        bırakılmaz (alfabetik tarama).

        Args:
            install_path (str): Kurulum dizini yolu.

        Returns:
            str: Bulunan EXE dosyasının mutlak yolu veya boş string.
        """
        ignored = {
            "unins000.exe", "unins001.exe", "uninstaller.exe", "uninstall.exe",
            "setup.exe", "install.exe", "dxsetup.exe", "updater.exe", "update.exe",
            "patcher.exe", "repair.exe", "settings.exe", "config.exe", "register.exe",
            "vcredist_x86.exe", "vcredist_x64.exe", "vc_redist.x86.exe", "vc_redist.x64.exe",
            "oalinst.exe", "unitycrashhandler64.exe", "unitycrashhandler32.exe",
        }
        pruned = {
            "__redist", "_redist", "redist", "support", "directx", "__support",
            "tools", "tool", "editor", "editors", "exporter", "exporters",
            "sdk", "docs", "doc", "manual", "server", "servers", "utils", "utilities",
        }
        if not install_path or not os.path.isdir(install_path):
            return ""
        base_token = os.path.basename(os.path.normpath(install_path)).lower().replace(" ", "")
        best = ""
        best_depth = 999
        root_abs = os.path.abspath(install_path)
        for root, dirs, files in os.walk(install_path):
            dirs[:] = [d for d in dirs if d.lower() not in pruned]
            try:
                depth = 0 if os.path.abspath(root) == root_abs else len(Path(root).relative_to(root_abs).parts)
            except (OSError, ValueError):
                continue
            for file_name in sorted(files):
                lower = file_name.lower()
                if not lower.endswith(".exe") or lower in ignored:
                    continue
                exe_path = str(Path(root) / file_name)
                if base_token and base_token in lower.replace(" ", ""):
                    return exe_path
                if depth < best_depth:
                    best = exe_path
                    best_depth = depth
        return best

    def _extract_imported_game(self, install_path: str, data: dict[str, object]) -> dict[str, object]:
        """
        İçe aktarılan GOG oyun meta verilerinden standart kütüphane sözlüğü oluşturur.

        Args:
            install_path (str): Kurulum dizini.
            data (dict[str, object]): Ayrıştırılmış JSON verileri.

        Returns:
            dict[str, object]: Oyun meta veri sözlüğü veya geçersizse boş sözlük.
        """
        game_id = (
            data.get("game_id")
            or data.get("gameId")
            or data.get("id")
            or data.get("product_id")
            or data.get("productId")
        )
        title = (
            data.get("title")
            or data.get("name")
            or data.get("game_title")
            or data.get("product_name")
            or os.path.basename(install_path)
        )
        exe = (
            data.get("exe")
            or data.get("executable")
            or data.get("launchExecutable")
            or data.get("launch_executable")
            or ""
        )

        if exe and not os.path.isabs(exe):
            exe = str(Path(install_path) / exe)
        if not exe or not os.path.exists(exe):
            exe = self._find_windows_exe(install_path)

        if not game_id:
            game_id = str(data.get("app_name") or os.path.basename(install_path))

        if not exe or not os.path.exists(exe):
            return {}

        return {
            "app_name": str(game_id),
            "title": str(title),
            "path": install_path,
            "exe": exe,
            "prefix": "",
            "wine": "",
        }

    def get_installed_games(self) -> List[dict[str, object]]:
        """
        Sistemdeki bilinen dizinleri tarayarak kurulu GOG oyunlarını tespit eder.

        Returns:
            List[dict[str, object]]: Kurulu GOG oyunlarının sözlük listesi.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_gogdl')}")
            return []

        found: List[dict[str, object]] = []
        seen_paths: Set[str] = set()
        for install_path in self._candidate_install_dirs():
            try:
                cmd = [self.bin_path, "--auth-config-path", self.auth_file, "import", install_path]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
                if res.returncode != 0:
                    continue
                data = self._parse_import_output(res.stdout)
                game = self._extract_imported_game(install_path, data)
                if game and game["exe"] not in seen_paths:
                    found.append(game)
                    seen_paths.add(game["exe"])
            except subprocess.TimeoutExpired:
                logger.warning(f"GOG import taraması zaman aşımına uğradı: {install_path}")
            except Exception as e:
                logger.debug(f"GOG import taraması atlandı ({install_path}): {e}")

        return sorted(found, key=lambda x: str(x["title"]).lower())

    def install_game(self, app_name: str, install_path: str, title: str = "") -> None:
        """
        Belirtilen GOG oyununu gogdl ile indirir ve tamamlandığında kütüphaneye otomatik ekler.

        Args:
            app_name (str): Oyunun GOG ürün kimliği (ID).
            install_path (str): Kurulum yapılacak temel dizin.
            title (str, optional): Oyunun başlığı.
        """
        if not self.bin_path:
            print(f"[{_t('error')}] {_t('tool_missing_gogdl')}")
            return

        print("\n" + _t("gog_download_started").format(title=title or app_name))

        from esgo.core.download_manager import DownloadManager

        _existing = DownloadManager().find_task_for_app(app_name)
        if _existing is not None:
            print(f"[{_t('info')}] {_t('download_already_queued').format(status=_existing.status)}")
            return

        safe_title = re.sub(r"[^a-zA-Z0-9]", "_", title or app_name)
        full_path = str(Path(install_path) / safe_title)

        cmd = [
            self.bin_path,
            "--auth-config-path",
            self.auth_file,
            "download",
            app_name,
            "--path",
            full_path,
            "--platform",
            "windows",
        ]

        def _auto_import(task: object) -> None:
            from esgo.core.library import load_games, save_games
            from esgo.models.game_model import GameEntry

            games = load_games()
            if any(g.platform_id == app_name for g in games):
                return
            exe = self._find_windows_exe(full_path)
            if not exe:
                print(f"[{_t('warning')}] {_t('gog_exe_missing')}")
                return
            new_game = GameEntry(
                name=title or app_name,
                exe_path=exe,
                source="gog",
                platform_id=app_name,
            )
            games.append(new_game)
            save_games(games)
            print(f"[{_t('success')}] {_t('auto_added_game').format(name=new_game.name)}")

        from esgo.core.download_manager import DownloadManager

        DownloadManager().add_download(
            title or app_name,
            "GOG (gogdl)",
            cmd,
            post_install=_auto_import,
            resume_meta={"platform": "gog", "app_name": app_name, "title": title, "install_path": install_path, "full_path": full_path},
        )

