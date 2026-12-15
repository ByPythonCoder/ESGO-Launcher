# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Arka Plan İndirme ve Görev Yöneticisi Modülü.

Epic Games, GOG, Amazon ve Itch.io indirme ve doğrulama süreçlerini arka planda
çalıştırır, ilerleme yüzdesi (progress), hız, tahmini süre (ETA) ve duraklatma/devam
ettirme (SIGSTOP / SIGCONT) işlevlerini yönetir.

Kalıcılık: görevlerin komut ve resume metası `~/.config/esgo/downloads.json`
dosyasına atomik yazılır. Launcher yeniden açıldığında bitmemiş görevler
"Yarım" olarak geri yüklenir; kullanıcı menüden devam ettirince aynı komut
tekrar koşulur (araçlar yarım dosyaları doğrulayıp kaldığı yerden devam eder).
Açılışta otomatik süreç başlatılmaz.
"""

import json
import os
import re
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from esgo.core import logger
from esgo.core.file_utils import safe_json_save

DOWNLOADS_FILE: str = os.path.expanduser("~/.config/esgo/downloads.json")

_PENDING_STATUS: str = "Yarım"
_DONE_STATUS: str = "Tamamlandı"
_STOPPED_STATUS: str = "Durduruldu"
_MAX_STORED: int = 50


class StartupBlocked(Exception):
    """
    Başlatma öncesi kontrolün süreci engellediğini bildiren istisna.

    Örn: başka bir Legendary örneği kilidi tutarken yeni kurulum
    başlatılmamalıdır. `pre_start` kancaları bu istisnayı fırlatır.

    Attributes:
        status (str): Göreve yazılacak durum metni.
        detail (str): ETA/süre alanına yazılacak kısa açıklama.
    """

    def __init__(self, status: str, detail: str) -> None:
        super().__init__(f"{status}: {detail}")
        self.status: str = status
        self.detail: str = detail


def _is_inactive_status(status: str) -> bool:
    """
    Görev durumunun temizlenebilir pasif durumda olup olmadığını belirler.

    Args:
        status (str): Görev durum metni.

    Returns:
        bool: Tamamlanmış, durdurulmuş veya hatalıysa True.
    """
    return status in (_DONE_STATUS, _STOPPED_STATUS) or "Hata" in status


def pid_alive(pid: int) -> bool:
    """
    Sürecin hâlâ yaşayıp yaşamadığını kontrol eder.

    Args:
        pid (int): Süreç kimliği.

    Returns:
        bool: Süreç yaşıyorsa True.
    """
    try:
        import psutil

        return psutil.pid_exists(pid)
    except ImportError:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


def reap_pids(pids: List[int]) -> int:
    """
    Verilen süreçleri önce SIGTERM ile, kalanlara SIGKILL ile sonlandırır.

    Durmuş (STOPPED) süreçlere SIGTERM işlemez; o yüzden yanıt vermeyenlere
    SIGKILL uygulanır. Grup öldürme yalnızca süreç kendi grubunun lideriyse
    (ESGO'nun başlattığı oturumlar) uygulanır; aksi halde tekil PID öldürülür.
    Böylece kullanıcının kabuğu gibi yabancı süreç grupları asla hedef alınmaz.

    Args:
        pids (List[int]): Sonlandırılacak süreç kimlikleri.

    Returns:
        int: Sinyal gönderilen süreç sayısı.
    """
    me: int = os.getpid()
    targets: List[int] = [p for p in pids if p != me and p > 1]
    signaled: set[int] = set()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        alive: List[int] = []
        for pid in targets:
            try:
                pgid: int = os.getpgid(pid)
            except OSError:
                continue
            try:
                if pgid == pid:
                    os.killpg(pgid, sig)
                else:
                    os.kill(pid, sig)
                signaled.add(pid)
                alive.append(pid)
            except OSError as e:
                logger.debug(f"Sinyal gonderilemedi ({pid}): {e}")
        if sig == signal.SIGTERM and alive:
            deadline: float = time.time() + 5.0
            while time.time() < deadline:
                alive = [p for p in alive if pid_alive(p)]
                if not alive:
                    break
                time.sleep(0.2)
            targets = alive
    return len(signaled)


def _cmdline_is_own(cmdline: List[str], cmd: List[str]) -> bool:
    """
    Komut satırının verilen indirme komutunun süreci olup olmadığını belirler.

    Yorumlayıcı öneki toleranslıdır (`python3 .../legendary ...` de eşleşir);
    komutun tüm argümanları adayda birebir bulunmalıdır.

    Args:
        cmdline (List[str]): Aday süreç komut satırı parçaları.
        cmd (List[str]): Görevin komut ve argüman listesi.

    Returns:
        bool: Aynı işin süreci ise True.
    """
    if not cmdline or len(cmd) < 2:
        return False
    own_base: str = os.path.basename(cmd[0]).lower()
    cand: List[str] = [str(c) for c in cmdline]
    head: str = (cand[0] + " " + (cand[1] if len(cand) > 1 else "")).lower()
    if own_base not in head:
        return False
    return all(arg in cand for arg in cmd[1:])


def _find_own_cmd_pids(cmd: List[str]) -> List[int]:
    """
    Aynı indirme komutunu çalıştıran canlı süreçleri bulur.

    Args:
        cmd (List[str]): Görevin komut ve argüman listesi.

    Returns:
        List[int]: Eşleşen süreç kimlikleri (bulunamazsa boş).
    """
    try:
        import psutil
    except ImportError:
        return []
    me: int = os.getpid()
    found: List[int] = []
    try:
        for proc in psutil.process_iter(["pid", "cmdline"]):
            if proc.pid == me:
                continue
            try:
                cmdline = proc.info.get("cmdline") or []
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if not isinstance(cmdline, list):
                continue
            if _cmdline_is_own([str(c) for c in cmdline], cmd):
                found.append(proc.pid)
    except (OSError, ValueError) as e:
        logger.debug(f"Oz komut taramasi yarim kaldi: {e}")
    return found


def _reap_own_cmd(cmd: List[str]) -> bool:
    """
    Aynı indirme komutunun yetim süreçlerini biçer (tüm araçlar için).

    Eşleşme için komutun tüm argümanları gerekir; yanlış hedef riski yoktur.

    Args:
        cmd (List[str]): Görevin komut ve argüman listesi.

    Returns:
        bool: Eşleşen süreç kalmadıysa True.
    """
    pids: List[int] = _find_own_cmd_pids(cmd)
    if pids:
        logger.info(f"Ayni komutun yetim surecleri biciliyor: {pids}")
        reap_pids(pids)
        pids = _find_own_cmd_pids(cmd)
    return not pids


class DownloadTask:
    """
    Tek bir indirme veya doğrulama sürecini temsil eden görev sınıfı.

    Attributes:
        name (str): Oyun veya görev adı.
        source (str): Platform adı ('Epic Games', 'GOG', 'Amazon Games' vb.).
        cmd (List[str]): Çalıştırılacak komut ve argüman listesi.
        post_check (Optional[Callable[[], bool]]): İndirme bittiğinde kurulumu doğrulayan fonksiyon.
        post_install (Optional[Callable[['DownloadTask'], None]]): Başarılı indirme sonrası otomatik içe aktarma çağrısı.
        resume_meta (dict[str, str]): Kalıcılık için platform/app_name/yol metası (JSON-safe).
        added_at (str): Görevin oluşturulma zamanı (ISO benzeri).
        process (Optional[subprocess.Popen]): Çalışan alt süreç nesnesi.
        status (str): Mevcut görev durumu ('İndiriliyor', 'Duraklatıldı', 'Tamamlandı', 'Hata' vb.).
        progress (str): İlerleme yüzdesi (örn: '45.2%').
        speed (str): İndirme hızı (örn: '15.4 MiB/s').
        eta (str): Tahmini kalan süre (örn: '00:04:12').
        output_tail (List[str]): Sürecin son konsol çıktı satırları.
        output_failure (Optional[Tuple[str, str]]): Hata sınıflandırma bilgisi (Durum, Detay).
    """

    def __init__(
        self,
        name: str,
        source: str,
        cmd: List[str],
        post_check: Optional[Callable[[], bool]] = None,
        post_install: Optional[Callable[["DownloadTask"], None]] = None,
        resume_meta: Optional[dict[str, str]] = None,
        pre_start: Optional[Callable[[], None]] = None,
        pre_stop: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.name: str = name
        self.source: str = source
        self.cmd: List[str] = list(cmd)
        self.post_check: Optional[Callable[[], bool]] = post_check
        self.post_install: Optional[Callable[["DownloadTask"], None]] = post_install
        self.resume_meta: dict[str, str] = dict(resume_meta) if resume_meta else {}
        self.pre_start: Optional[Callable[[], None]] = pre_start
        self.pre_stop: Optional[Callable[[], bool]] = pre_stop
        self.added_at: str = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.process: Optional[subprocess.Popen[str]] = None
        self.status: str = "Başlatılıyor"
        self.progress: str = "0%"
        self.speed: str = "-"
        self.eta: str = "-"
        self.output_tail: List[str] = []
        self.output_failure: Optional[Tuple[str, str]] = None
        self._on_change: Optional[Callable[[], None]] = None

    def _emit_change(self) -> None:
        """
        Durum değişikliğini yöneticiye bildirir (kalıcılık için).

        Returns:
            None
        """
        hook: Optional[Callable[[], None]] = self._on_change
        if hook is not None:
            hook()

    def is_live(self) -> bool:
        """
        Görevin alt sürecinin hâlâ çalışıp çalışmadığını kontrol eder.

        Returns:
            bool: Süreç canlıysa True.
        """
        return self.process is not None and self.process.poll() is None

    def to_dict(self) -> dict[str, object]:
        """
        Görevi JSON-serileştirilebilir sözlüğe dönüştürür.

        Canlı süreç handle'ı ve callback'ler yazılmaz; resume için
        `cmd` ve `resume_meta` yeterlidir.

        Returns:
            dict[str, object]: Kayıt sözlüğü.
        """
        return {
            "name": self.name,
            "source": self.source,
            "cmd": list(self.cmd),
            "resume_meta": dict(self.resume_meta),
            "status": self.status,
            "progress": self.progress,
            "speed": self.speed,
            "eta": self.eta,
            "added_at": self.added_at,
        }

    @classmethod
    def from_dict(cls, data: object) -> "DownloadTask":
        """
        Kayıt sözlüğünden görev kurar; bitmemiş işleri "Yarım" yapar.

        Callback'ler `resume_meta` üzerinden yeniden üretilir.

        Args:
            data (object): JSON'dan gelen kayıt verisi.

        Returns:
            DownloadTask: Kurulan görev nesnesi.

        Raises:
            ValueError: Kayıt beklenen şemaya uymuyorsa.
        """
        if not isinstance(data, dict):
            raise ValueError("İndirme kaydı sözlük olmalıdır.")
        name: object = data.get("name")
        source: object = data.get("source")
        cmd: object = data.get("cmd")
        if not isinstance(name, str) or not name:
            raise ValueError("İndirme kaydında ad eksik.")
        if not isinstance(source, str) or not source:
            raise ValueError("İndirme kaydında kaynak eksik.")
        if not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd):
            raise ValueError("İndirme kaydında komut eksik.")
        meta_in: object = data.get("resume_meta", {})
        meta: dict[str, str] = {}
        if isinstance(meta_in, dict):
            for k, v in meta_in.items():
                if isinstance(k, str) and isinstance(v, str):
                    meta[k] = v
        post_check, post_install, pre_start, pre_stop = _rebuild_callbacks(meta)
        task = cls(name, source, [str(c) for c in cmd], post_check, post_install, meta, pre_start, pre_stop)
        added: object = data.get("added_at")
        if isinstance(added, str) and added:
            task.added_at = added
        saved_status: object = data.get("status")
        if saved_status == _DONE_STATUS:
            task.status = _DONE_STATUS
            task.progress = str(data.get("progress", "100%")) if isinstance(data.get("progress"), str) else "100%"
            task.speed = str(data.get("speed", "-")) if isinstance(data.get("speed"), str) else "-"
            task.eta = str(data.get("eta", "-")) if isinstance(data.get("eta"), str) else "-"
        else:
            task.status = _PENDING_STATUS
            saved_progress: object = data.get("progress")
            if isinstance(saved_progress, str) and ("%" in saved_progress or saved_progress in ("?", "-")):
                task.progress = saved_progress
            else:
                task.progress = "0%"
            task.speed = "-"
            task.eta = "-"
        return task

    def start(self) -> None:
        """
        İndirme sürecini yeni bir oturum (session) altında başlatır ve izleme iş parçacığını tetikler.

        Önce `pre_start` kancası çalışır; engellenirse süreç başlatılmadan
        durum yazılır.
        """
        try:
            if not _reap_own_cmd(self.cmd):
                raise StartupBlocked("Hata (Zaten çalışıyor)", "Aynı indirme işlemi sürüyor")
            if self.pre_start is not None:
                self.pre_start()
        except StartupBlocked as blocked:
                self.status = blocked.status
                self.progress = "?"
                self.eta = blocked.detail
                logger.warning(f"Indirme baslatilmadi ({self.name}): {blocked}")
                self._emit_change()
                return
        except (OSError, ValueError, TypeError) as e:
            logger.warning(f"Baslangic on-kontrolu atlandi ({self.name}): {e}")
        try:
            self.process = subprocess.Popen(
                self.cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                start_new_session=True,
            )
            threading.Thread(target=self._monitor, daemon=True).start()
            logger.info(f"Indirme baslatildi: {self.name} ({self.source})")
        except (OSError, ValueError) as e:
            self.status = "Hata"
            self.progress = "?"
            self.eta = str(e)[:64]
            logger.error(f"Indirme baslatilamadi ({self.name}): {e}")
        self._emit_change()

    def restart(self) -> bool:
        """
        Yarım kalmış görevi aynı komutla yeniden başlatır.

        Araçlar (legendary/gogdl/nile/butler) yarım dosyaları doğrulayıp
        kaldığı yerden devam eder; sıfırdan indirme yapılmaz.

        Returns:
            bool: Yeniden başlatma denendiyse True, süreç zaten canlıysa False.
        """
        if self.is_live():
            return False
        self.output_tail = []
        self.output_failure = None
        self.status = "Başlatılıyor"
        self.speed = "-"
        self.eta = "-"
        logger.info(f"Yarim indirme devam ettiriliyor: {self.name}")
        self.start()
        return True

    def pause(self) -> None:
        """
        Çalışan indirme sürecini SIGSTOP sinyaliyle geçici olarak duraklatır.
        """
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGSTOP)
                self.status = "Duraklatıldı"
                logger.info(f"Indirme duraklatildi: {self.name}")
            except (OSError, ProcessLookupError) as e:
                logger.error(f"Duraklatma hatasi ({self.name}): {e}")
            self._emit_change()

    def resume(self) -> None:
        """
        Duraklatılmış indirme sürecini SIGCONT sinyaliyle devam ettirir.
        """
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGCONT)
                self.status = "İndiriliyor"
                logger.info(f"Indirme devam ettiriliyor: {self.name}")
            except (OSError, ProcessLookupError) as e:
                logger.error(f"Devam etme hatasi ({self.name}): {e}")
            self._emit_change()

    def stop(self) -> None:
        """
        İndirme sürecini SIGTERM (ve gerekirse SIGKILL) ile tamamen durdurur.

        Süreç tutamacı yoksa (yeniden açılış sonrası) `pre_stop` kancasıyla
        aynı oyunun yetim süreçleri biçilmeye çalışılır.
        """
        if self.process is not None and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGTERM)
                try:
                    self.process.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    os.killpg(pgid, signal.SIGKILL)
                self.status = "Durduruldu"
                logger.info(f"Indirme sonlandirildi: {self.name}")
            except (OSError, ProcessLookupError) as e:
                logger.error(f"Indirme durdurulurken hata ({self.name}): {e}")
            self._emit_change()
            return
        cleared: bool = _reap_own_cmd(self.cmd)
        if cleared and self.pre_stop is not None:
            try:
                cleared = self.pre_stop()
            except (OSError, ValueError, TypeError) as e:
                logger.warning(f"Yetim temizligi atlandi ({self.name}): {e}")
                cleared = False
        if cleared and self.status != _DONE_STATUS:
            self.status = "Durduruldu"
            self._emit_change()

    def _monitor(self) -> None:
        """
        Sürecin stdout çıktısını satır satır okur, ilerleme durumunu ve hataları ayrıştırır.
        """
        self.status = "İndiriliyor"
        try:
            if self.process and self.process.stdout:
                for line in self.process.stdout:
                    line = line.strip()
                    if not line:
                        continue
                    self.output_tail.append(line)
                    self.output_tail = self.output_tail[-8:]
                    failure = self._classify_failure_line(line)
                    if failure:
                        self.output_failure = failure

                    # Yüzdelik kontrolü
                    p = re.search(r"Progress:\s*(\d+(?:\.\d+)?)\s+\d+/", line)
                    if p:
                        self.progress = p.group(1) + "%"
                    else:
                        p2 = re.search(r"(\d+(?:\.\d+)?%)", line)
                        if p2:
                            self.progress = p2.group(1)

                    # İndirme hızı
                    s = re.search(r"(\d+(?:\.\d+)?)\s*([KMGT]?i?B/s)", line)
                    if s:
                        self.speed = s.group(1) + " " + s.group(2)

                    # ETA
                    e = re.search(r"ETA:\s*([\d:]+)", line, re.IGNORECASE)
                    if e:
                        self.eta = e.group(1)

            if self.process:
                self.process.wait()
                if self.output_failure:
                    self.status = self.output_failure[0]
                    self.progress = "?"
                    self.eta = self.output_failure[1]
                elif self.process.returncode == 0:
                    if self.post_check and not self.post_check():
                        self.status = "Hata (Doğrulanmadı)"
                        self.progress = "?"
                        self.eta = "Kurulum bulunamadı"
                    else:
                        self.status = "Tamamlandı"
                        self.progress = "100%"
                        self.speed = "0.00 MB/s"
                        self.eta = "Tamamlandı"
                        if self.post_install:
                            try:
                                self.post_install(self)
                            except (OSError, ValueError, TypeError) as e:
                                logger.warning(f"Otomatik içe aktarma başarısız ({self.name}): {e}")
                else:
                    if self.status != "Durduruldu":
                        self.status = f"Hata (Kod: {self.process.returncode})"
                        if self.output_tail:
                            self.eta = self.output_tail[-1][:32]
        except (OSError, ValueError) as e:
            self.status = "Beklenmedik Hata"
            logger.error(f"Download monitor hatasi ({self.name}): {e}")
        self._emit_change()

    def _classify_failure_line(self, line: str) -> Optional[Tuple[str, str]]:
        """
        Konsol çıktısındaki hata mesajlarını sınıflandırır.

        Args:
            line (str): Ayrıştırılacak çıktı satırı.

        Returns:
            Optional[Tuple[str, str]]: (Hata Durumu, Hata Özeti) veya hata yoksa None.
        """
        lower = line.lower()
        if "failed to acquire installed data lock" in lower:
            return ("Hata (Legendary kilitli)", "Başka işlem çalışıyor")
        if "database is locked" in lower:
            return ("Hata (Butler kilitli)", "Başka işlem çalışıyor")
        if "[cli] critical" in lower or "critical:" in lower:
            return ("Hata (Kritik)", line[:32])
        if "traceback" in lower:
            return ("Hata (Çökme)", line[:32])
        if "error:" in lower or "failed to" in lower:
            return ("Hata", line[:32])
        return None


def _register_imported_game(name: str, source: str, platform_id: str, exe: str) -> bool:
    """
    İndirilen oyunu kütüphaneye otomatik ekler (tekrarları atlar).

    Args:
        name (str): Oyun adı.
        source (str): Kaynak etiketi ('gog', 'itch').
        platform_id (str): Platform oyun kimliği.
        exe (str): Tespit edilen çalıştırılabilir dosya yolu.

    Returns:
        bool: Yeni kayıt eklendiyse True.
    """
    from esgo.core.library import load_games, save_games
    from esgo.models.game_model import GameEntry

    games = load_games()
    if platform_id and any(g.platform_id == platform_id for g in games):
        return False
    if any(g.name == name and g.source == source for g in games):
        return False
    games.append(GameEntry(name=name, exe_path=exe, source=source, platform_id=platform_id))
    save_games(games)
    return True


def _rebuild_callbacks(
    meta: dict[str, str],
) -> Tuple[Optional[Callable[[], bool]], Optional[Callable[["DownloadTask"], None]], Optional[Callable[[], None]], Optional[Callable[[], bool]]]:
    """
    Resume metasından doğrulama, içe aktarma ve başlatma/durdurma kancalarını üretir.

    Platform modülleri tembel içe aktarılır (döngüsel bağımlılık yok).

    Args:
        meta (dict[str, str]): platform/app_name/title/install_path/full_path içerir.

    Returns:
        Tuple: (post_check, post_install, pre_start, pre_stop) — üretilemeyenler None olur.
    """
    platform: str = meta.get("platform", "")
    app_name: str = meta.get("app_name", "")
    if platform in ("epic", "epic-verify") and app_name:
        def _epic_pre_start() -> None:
            from esgo.platforms.epic import ensure_legendary_free

            if not ensure_legendary_free(app_name):
                raise StartupBlocked("Hata (Legendary kilitli)", "Başka işlem çalışıyor")

        def _epic_pre_stop() -> bool:
            from esgo.platforms.epic import reap_same_app_orphans

            return reap_same_app_orphans(app_name)

        if platform == "epic":
            def _epic_check() -> bool:
                try:
                    from esgo.platforms.epic import EpicPlatform

                    return any(g.get("app_name") == app_name for g in EpicPlatform().get_installed_games())
                except (ImportError, OSError, ValueError) as e:
                    logger.debug(f"Resume dogrulama atlandi (epic): {e}")
                    return False

            return _epic_check, None, _epic_pre_start, _epic_pre_stop
        return None, None, _epic_pre_start, _epic_pre_stop
    if platform in ("steam", "steam-verify") and app_name:
        if platform == "steam":
            def _steam_check() -> bool:
                try:
                    from esgo.platforms.steam import SteamPlatform

                    return any(g.get("app_name") == app_name for g in SteamPlatform().get_installed_games())
                except (ImportError, OSError, ValueError) as e:
                    logger.debug(f"Resume dogrulama atlandi (steam): {e}")
                    return False

            return _steam_check, None, None, None
        return None, None, None, None
    if platform == "gog" and app_name:
        title: str = meta.get("title", app_name)
        full_path: str = meta.get("full_path", "")

        def _gog_import(task: "DownloadTask") -> None:
            from esgo.core.i18n import _t

            try:
                from esgo.platforms.gog import GogPlatform

                exe: str = GogPlatform()._find_windows_exe(full_path) if full_path else ""
            except (ImportError, OSError, ValueError) as e:
                logger.warning(f"Resume içe aktarma başarısız (gog): {e}")
                return
            if not exe:
                print(f"[{_t('warning')}] {_t('gog_exe_missing')}")
                return
            if _register_imported_game(title, "gog", app_name, exe):
                print(f"[{_t('success')}] {_t('auto_added_game').format(name=title)}")

        return None, _gog_import, None, None
    if platform == "itch" and app_name:
        title = meta.get("title", app_name)
        target_dir: str = meta.get("full_path", "") or meta.get("install_path", "")

        def _itch_import(task: "DownloadTask") -> None:
            from esgo.core.i18n import _t

            exe = ""
            if target_dir and os.path.isdir(target_dir):
                try:
                    from esgo.platforms.gog import GogPlatform

                    exe = GogPlatform()._find_windows_exe(target_dir)
                except (ImportError, OSError, ValueError) as e:
                    logger.warning(f"Resume içe aktarma başarısız (itch): {e}")
            if not exe:
                print(f"[{_t('warning')}] {_t('itch_exe_missing').format(path=target_dir)}")
                return
            if _register_imported_game(title, "itch", app_name, exe):
                print(f"[{_t('success')}] {_t('auto_added_game').format(name=title)}")

        return None, _itch_import, None, None
    return None, None, None, None


class DownloadManager:
    """
    Tüm indirme görevlerini merkezi olarak yöneten, kalıcı Singleton sınıfı.
    """

    _instance: Optional["DownloadManager"] = None

    def __new__(cls) -> "DownloadManager":
        """
        DownloadManager nesnesinin tekil örneğini oluşturur veya mevcut olanı döndürür.

        İlk kurulumda diskteki kayıtlar "Yarım" olarak geri yüklenir;
        otomatik süreç başlatılmaz.

        Returns:
            DownloadManager: Singleton indirme yöneticisi örneği.
        """
        if not cls._instance:
            inst = super(DownloadManager, cls).__new__(cls)
            inst.downloads: List[DownloadTask] = []
            inst._lock = threading.RLock()
            cls._instance = inst
            inst._load()
            for task in inst.downloads:
                task._on_change = inst._persist
        return cls._instance

    def add_download(
        self,
        name: str,
        source: str,
        cmd: List[str],
        post_check: Optional[Callable[[], bool]] = None,
        post_install: Optional[Callable[[DownloadTask], None]] = None,
        resume_meta: Optional[dict[str, str]] = None,
        pre_start: Optional[Callable[[], None]] = None,
        pre_stop: Optional[Callable[[], bool]] = None,
    ) -> DownloadTask:
        """
        Yeni bir indirme görevi oluşturur, kuyruğa ekler, kalıcı kaydeder ve başlatır.

        Args:
            name (str): Oyun veya görev adı.
            source (str): Platform adı.
            cmd (List[str]): Çalıştırılacak komut argümanları.
            post_check (Optional[Callable[[], bool]], optional): Kurulum doğrulama fonksiyonu.
            post_install (Optional[Callable[[DownloadTask], None]], optional): Kurulum sonrası geri çağırma fonksiyonu.
            resume_meta (Optional[dict[str, str]], optional): Yeniden başlatmada
                callback üretimi için platform/app_name/yol metası.
            pre_start (Optional[Callable[[], None]], optional): Süreç öncesi kontrol
                kancası; engellerse `StartupBlocked` fırlatır.
            pre_stop (Optional[Callable[[], bool]], optional): Tutamaçsız durdurmada
                yetim temizliği; hepsi bittiyse True döner.

        Returns:
            DownloadTask: Oluşturulan ve başlatılan görev nesnesi.
        """
        if resume_meta is None and (post_check is not None or post_install is not None):
            resume_meta = {}
        task = DownloadTask(name, source, cmd, post_check=post_check, post_install=post_install, resume_meta=resume_meta, pre_start=pre_start, pre_stop=pre_stop)
        task._on_change = self._persist
        with self._lock:
            self.downloads.append(task)
            self._prune_locked()
            self._persist()
        task.start()
        return task

    def get_downloads(self) -> List[DownloadTask]:
        """
        Tüm indirme görevlerinin listesini döndürür.

        Returns:
            List[DownloadTask]: Mevcut görev listesi.
        """
        return self.downloads

    def find_task_for_app(self, app_name: str) -> Optional[DownloadTask]:
        """
        Aynı oyunun bitmemiş görevini bulur (mükerrer kayıt önleme).

        Args:
            app_name (str): Platform oyun kimliği.

        Returns:
            Optional[DownloadTask]: Bitmemiş eşleşme varsa görev, yoksa None.
        """
        if not app_name:
            return None
        with self._lock:
            for task in self.downloads:
                if task.resume_meta.get("app_name") == app_name and task.status != _DONE_STATUS:
                    return task
        return None

    def remove_task(self, task: DownloadTask) -> bool:
        """
        Görevi listeden kaldırır ve kaydı günceller.

        Args:
            task (DownloadTask): Kaldırılacak görev.

        Returns:
            bool: Görev listede bulunup kaldırıldıysa True.
        """
        with self._lock:
            try:
                self.downloads.remove(task)
            except ValueError:
                return False
            self._persist()
            return True

    def clear_inactive(self) -> int:
        """
        Pasif (tamamlanan/durdurulan/hatalı) görevleri temizler ve kaydı günceller.

        Returns:
            int: Temizlenen görev sayısı.
        """
        with self._lock:
            before: int = len(self.downloads)
            self.downloads = [t for t in self.downloads if not _is_inactive_status(t.status)]
            removed: int = before - len(self.downloads)
            if removed:
                self._persist()
            return removed

    def _prune_locked(self) -> None:
        """
        Kayıt listesini üst sınırda tutar (önce bitmiş eski kayıtlar atılır).

        Returns:
            None
        """
        while len(self.downloads) > _MAX_STORED:
            for i, task in enumerate(self.downloads):
                if task.status == _DONE_STATUS:
                    del self.downloads[i]
                    break
            else:
                del self.downloads[0]

    def _persist(self) -> None:
        """
        Görev listesini atomik olarak diske yazar; hata asla fırlatmaz.

        Returns:
            None
        """
        try:
            with self._lock:
                payload: dict[str, object] = {"downloads": [t.to_dict() for t in list(self.downloads)]}
            parent: str = str(Path(DOWNLOADS_FILE).parent)
            if parent:
                Path(parent).mkdir(parents=True, exist_ok=True)
            safe_json_save(DOWNLOADS_FILE, payload)
        except (OSError, TypeError, ValueError) as e:
            logger.warning(f"Indirme kaydi yazilamadi: {e}")

    def _load(self) -> None:
        """
        Diskteki kayıtları okuyup bitmemiş işleri "Yarım" olarak geri yükler.

        Bozuk kayıtlar atlanır; dosya yoksa sessizce geçilir.

        Returns:
            None
        """
        if not os.path.exists(DOWNLOADS_FILE):
            return
        try:
            with open(DOWNLOADS_FILE, "r", encoding="utf-8") as f:
                payload: object = json.load(f)
        except (OSError, json.JSONDecodeError, ValueError, UnicodeDecodeError) as e:
            logger.warning(f"Indirme kaydi okunamadi, bos baslatiliyor: {e}")
            return
        records: object = payload.get("downloads", []) if isinstance(payload, dict) else []
        if not isinstance(records, list):
            logger.warning("Indirme kaydi beklenen listeyi icermiyor.")
            return
        loaded: List[DownloadTask] = []
        for record in records[:_MAX_STORED]:
            try:
                loaded.append(DownloadTask.from_dict(record))
            except (ValueError, TypeError) as e:
                logger.warning(f"Bozuk indirme kaydi atlandi: {e}")
        with self._lock:
            self.downloads = loaded
        if loaded:
            logger.info(f"{len(loaded)} yarim/bitmis indirme kaydi geri yuklendi.")
