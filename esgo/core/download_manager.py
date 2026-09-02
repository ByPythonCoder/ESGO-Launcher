# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Arka Plan İndirme ve Görev Yöneticisi Modülü.

Epic Games, GOG, Amazon ve Itch.io indirme ve doğrulama süreçlerini arka planda
çalıştırır, ilerleme yüzdesi (progress), hız, tahmini süre (ETA) ve duraklatma/devam
ettirme (SIGSTOP / SIGCONT) işlevlerini yönetir.
"""

import os
import re
import signal
import subprocess
import threading
from typing import Callable, List, Optional, Tuple

from esgo.core import logger


class DownloadTask:
    """
    Tek bir indirme veya doğrulama sürecini temsil eden görev sınıfı.

    Attributes:
        name (str): Oyun veya görev adı.
        source (str): Platform adı ('Epic Games', 'GOG', 'Amazon Games' vb.).
        cmd (List[str]): Çalıştırılacak komut ve argüman listesi.
        post_check (Optional[Callable[[], bool]]): İndirme bittiğinde kurulumu doğrulayan fonksiyon.
        post_install (Optional[Callable[['DownloadTask'], None]]): Başarılı indirme sonrası otomatik içe aktarma çağrısı.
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
    ) -> None:
        self.name: str = name
        self.source: str = source
        self.cmd: List[str] = cmd
        self.post_check: Optional[Callable[[], bool]] = post_check
        self.post_install: Optional[Callable[["DownloadTask"], None]] = post_install
        self.process: Optional[subprocess.Popen[str]] = None
        self.status: str = "Başlatılıyor"
        self.progress: str = "0%"
        self.speed: str = "-"
        self.eta: str = "-"
        self.output_tail: List[str] = []
        self.output_failure: Optional[Tuple[str, str]] = None

    def start(self) -> None:
        """
        İndirme sürecini yeni bir oturum (session) altında başlatır ve izleme iş parçacığını tetikler.
        """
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
        except Exception as e:
            self.status = "Hata"
            self.progress = str(e)
            logger.error(f"Indirme baslatilamadi ({self.name}): {e}")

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
            except Exception as e:
                logger.error(f"Duraklatma hatasi ({self.name}): {e}")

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
            except Exception as e:
                logger.error(f"Devam etme hatasi ({self.name}): {e}")

    def stop(self) -> None:
        """
        İndirme sürecini SIGTERM (ve gerekirse SIGKILL) ile tamamen durdurur.
        """
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGTERM)
                try:
                    self.process.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    os.killpg(pgid, signal.SIGKILL)
                self.status = "Durduruldu"
                logger.info(f"Indirme sonlandirildi: {self.name}")
            except Exception as e:
                logger.error(f"Indirme durdurulurken hata ({self.name}): {e}")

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
                            except Exception as e:
                                logger.warning(f"Otomatik içe aktarma başarısız ({self.name}): {e}")
                else:
                    if self.status != "Durduruldu":
                        self.status = f"Hata (Kod: {self.process.returncode})"
                        if self.output_tail:
                            self.eta = self.output_tail[-1][:32]
        except Exception as e:
            self.status = "Beklenmedik Hata"
            logger.error(f"Download monitor hatasi ({self.name}): {e}")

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
        if "[cli] critical" in lower or "critical:" in lower:
            return ("Hata (Kritik)", line[:32])
        if "traceback" in lower:
            return ("Hata (Çökme)", line[:32])
        if "error:" in lower or "failed to" in lower:
            return ("Hata", line[:32])
        return None


class DownloadManager:
    """
    Tüm indirme görevlerini merkezi olarak yöneten Singleton sınıfı.
    """

    _instance: Optional["DownloadManager"] = None

    def __new__(cls) -> "DownloadManager":
        """
        DownloadManager nesnesinin tekil örneğini oluşturur veya mevcut olanı döndürür.

        Returns:
            DownloadManager: Singleton indirme yöneticisi örneği.
        """
        if not cls._instance:
            cls._instance = super(DownloadManager, cls).__new__(cls)
            cls._instance.downloads: List[DownloadTask] = []
        return cls._instance

    def add_download(
        self,
        name: str,
        source: str,
        cmd: List[str],
        post_check: Optional[Callable[[], bool]] = None,
        post_install: Optional[Callable[[DownloadTask], None]] = None,
    ) -> DownloadTask:
        """
        Yeni bir indirme görevi oluşturur, kuyruğa ekler ve başlatır.

        Args:
            name (str): Oyun veya görev adı.
            source (str): Platform adı.
            cmd (List[str]): Çalıştırılacak komut argümanları.
            post_check (Optional[Callable[[], bool]], optional): Kurulum doğrulama fonksiyonu.
            post_install (Optional[Callable[[DownloadTask], None]], optional): Kurulum sonrası geri çağırma fonksiyonu.

        Returns:
            DownloadTask: Oluşturulan ve başlatılan görev nesnesi.
        """
        task = DownloadTask(name, source, cmd, post_check=post_check, post_install=post_install)
        self.downloads.append(task)
        task.start()
        return task

    def get_downloads(self) -> List[DownloadTask]:
        """
        Tüm indirme görevlerinin listesini döndürür.

        Returns:
            List[DownloadTask]: Mevcut görev listesi.
        """
        return self.downloads

