import os
import re
import signal
import threading
import subprocess
import copy
from esgo.core import logger

class DownloadTask:
    def __init__(self, name, source, cmd, post_check=None, post_install=None):
        self.name = name
        self.source = source
        self.cmd = cmd
        self.post_check = post_check
        self.post_install = post_install
        self.process = None
        self.status = "Başlatılıyor"
        self.progress = "0%"
        self.speed = "-"
        self.eta = "-"
        self.output_tail = []
        self.output_failure = None
        
    def start(self):
        try:
            self.process = subprocess.Popen(
                self.cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                start_new_session=True
            )
            threading.Thread(target=self._monitor, daemon=True).start()
        except Exception as e:
            self.status = "Hata"
            self.progress = str(e)
            logger.error(f"Indirme baslatilmadi: {e}")

    def pause(self):
        """İndirmeyi geçici olarak duraklatır (SIGSTOP)."""
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGSTOP)
                self.status = "Duraklatıldı"
                logger.info(f"Indirme duraklatildi: {self.name}")
            except Exception as e:
                logger.error(f"Duraklatma hatasi: {e}")

    def resume(self):
        """Duraklatılmış indirmeyi devam ettirir (SIGCONT)."""
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGCONT)
                self.status = "İndiriliyor"
                logger.info(f"Indirme devam ettiriliyor: {self.name}")
            except Exception as e:
                logger.error(f"Devam etme hatasi: {e}")

    def stop(self):
        """İndirmeyi tamamen durdurur ve süreci sonlandırır."""
        if self.process and self.process.poll() is None:
            try:
                pgid = os.getpgid(self.process.pid)
                os.killpg(pgid, signal.SIGTERM)
                try:
                    self.process.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    os.killpg(pgid, signal.SIGKILL)
                self.status = "Durduruldu"
                logger.info(f"Indirme kullanıcı tarafından zorla durduruldu: {self.name}")
            except Exception as e:
                logger.error(f"Indirme durdurulurken hata: {e}")
        
    def _monitor(self):
        self.status = "İndiriliyor"
        try:
            for line in self.process.stdout:
                line = line.strip()
                if not line: continue
                self.output_tail.append(line)
                self.output_tail = self.output_tail[-8:]
                failure = self._classify_failure_line(line)
                if failure:
                    self.output_failure = failure

                # Yüzdelik (Örn: 45.2% , 15% , gogdl: "Progress: 45.02 12345/...")
                # gogdl formatı: "Progress: 45.02 12345/100000"
                p = re.search(r'Progress:\s*(\d+(?:\.\d+)?)\s+\d+/', line)
                if p:
                    self.progress = p.group(1) + "%"
                else:
                    p = re.search(r'(\d+(?:\.\d+)?%)', line)
                    if p:
                        self.progress = p.group(1)

                # İndirme hızı (Örn: 20.00 MiB/s , gogdl: "5.23 MiB/s (raw)")
                s = re.search(r'(\d+(?:\.\d+)?)\s*([KMGT]?i?B/s)', line)
                if s:
                    self.speed = s.group(1) + " " + s.group(2)

                # ETA (Kalan Süre, gogdl: "ETA: 00:15:00")
                e = re.search(r'ETA:\s*([\d:]+)', line, re.IGNORECASE)
                if e:
                    self.eta = e.group(1)
                    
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
                            logger.warning(f"Otomatik içe aktarma başarısız: {e}")
            else:
                if self.status != "Durduruldu":
                    self.status = f"Hata (Kod: {self.process.returncode})"
                    if self.output_tail:
                        self.eta = self.output_tail[-1][:32]
        except Exception as e:
            self.status = "Beklenmedik Hata"
            logger.error(f"Download_monitor hatasi: {e}")

    def _classify_failure_line(self, line):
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
    _instance = None
    
    def __new__(cls):
        if not cls._instance:
            cls._instance = super(DownloadManager, cls).__new__(cls)
            cls._instance.downloads = []
        return cls._instance
        
    def add_download(self, name, source, cmd, post_check=None, post_install=None):
        task = DownloadTask(name, source, cmd, post_check=post_check, post_install=post_install)
        self.downloads.append(task)
        task.start()
        return task
        
    def get_downloads(self):
        return self.downloads
