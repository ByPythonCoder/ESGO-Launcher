# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
İndirme Yönetimi Sunum Modülü.

ESGO indirme görevlerini otomatik yenilenen dinamik tablo ile listeler;
duraklatma/devam ettirme, iptal etme ve temizleme için CLI arayüzü sağlar.
Tüm indirme mantığı `esgo.core.download_manager.DownloadManager` içinde tutulur;
bu modül yalnızca kullanıcı etkileşimi ve tablo render işlemlerinden sorumludur.

Sorumluluk: `esgo.core.download_manager` verilerini okuma ve kullanıcı
komutlarını ilgili `DownloadTask` yöntemlerine (pause/resume/stop) devretme.
İş mantığı, dosya sistemi veya ağ katmanı bu dosyada uygulanmaz.

Etkileşim: ana menüdeki `get_single_char` düzenine uyar; seçimler Enter
beklemeden tek tuşla alınır (1/2/3/q). Tablo her 1 saniyede aynı ekranda
yerinde yenilenir; yazı yazarken ekran girdiyi silmez.
"""

import select
import sys
from typing import Optional

from esgo.core import logger
from esgo.core.download_manager import DownloadManager, DownloadTask
from esgo.core.i18n import _t

_REFRESH_INTERVAL: float = 1.0


def _read_choice(prompt: str) -> str:
    """
    Kullanıcıdan tek satır giriş okur; Ctrl+C durumunda güvenli çıkış sağlar.

    Bloklayan alt istemler (ID seçimi, onay) için kullanılır.

    Args:
        prompt (str): Kullanıcıya gösterilecek istem metni.

    Returns:
        str: Küçük harfe çevrilmiş ve boşlukları temizlenmiş giriş; kesinti
            durumunda "q" döner.
    """
    try:
        return input(prompt).strip().lower()
    except KeyboardInterrupt:
        print()
        return "q"
    except EOFError:
        return "q"


def _format_tasks_table(tasks: list[DownloadTask]) -> str:
    """
    İndirme görev listesini tek bir metin tablosu olarak formatlar.

    Saf (side-effect-free) fonksiyondur; birim testlerle doğrulanabilir.
    Hiçbir G/Ç yapmaz, yalnızca string üretir.

    Args:
        tasks (list[DownloadTask]): Formatlanacak görev listesi.

    Returns:
        str: Başlık, satırlar ve hata kuyruğu dahil tablo metni.
    """
    lines: list[str] = []
    lines.append(f"=== {_t('downloads_title')} ===")
    if not tasks:
        lines.append(_t('download_none'))
        return "\n".join(lines)
    lines.append(
        f"{'ID':<3} | {_t('download_col_name'):<27} | {'Platform':<12} | "
        f"{_t('download_col_status'):<14} | {_t('download_col_progress'):<8} | "
        f"{_t('download_col_speed'):<12} | {_t('download_col_eta')}"
    )
    lines.append("-" * 105)
    for i, t in enumerate(tasks, 1):
        t_name: str = t.name[:24] + "..." if len(t.name) > 27 else t.name
        lines.append(
            f"{i:<3} | {t_name:<27} | {t.source:<12} | {t.status:<14} | "
            f"{t.progress:<8} | {t.speed:<12} | {t.eta}"
        )
        if "Hata" in t.status and getattr(t, "output_tail", None):
            lines.append(f"    {_t('download_last_output')}: {t.output_tail[-1][:96]}")
    lines.append("-" * 105)
    return "\n".join(lines)


def _render_menu(tasks: list[DownloadTask]) -> str:
    """
    Tablo ve sıralı menü seçeneklerini tek ekran metni olarak üretir.

    Sıralama: 1) Duraklat/Devam, 2) İptal, 3) Temizle, q) Geri.
    Otomatik-yenileme not satırı içermez.

    Args:
        tasks (list[DownloadTask]): Güncel görev listesi.

    Returns:
        str: Ekrana basılacak tam menü metni.
    """
    parts: list[str] = [_format_tasks_table(tasks)]
    if tasks:
        parts.append(f"1) {_t('download_pause_resume')}")
        parts.append(f"2) {_t('download_cancel_delete')}")
        parts.append(f"3) {_t('download_clear_inactive')}")
        parts.append(f"q) {_t('menu_back')}")
    else:
        parts.append(f"\nq) {_t('menu_back')}")
    return "\n".join(parts)


def _draw(tasks: list[DownloadTask]) -> None:
    """
    Menü metnini aynı ekranda imleci başa alıp yerinde çizer.

    Diğer menülerle aynı tampon kullanılır; ayrı ekrana geçilmez.

    Args:
        tasks (list[DownloadTask]): Güncel görev listesi.

    Returns:
        None
    """
    if sys.stdout.isatty():
        sys.stdout.write("\033[H\033[J")
    sys.stdout.write(_render_menu(tasks))
    sys.stdout.write(f"\n{_t('choice')}: ")
    sys.stdout.flush()


def _drain_esc_sequence() -> None:
    """
    ESC ile başlayan kontrol dizisinin kalan baytlarını yutar.

    Ok tuşu / tekerlek olayları menü girdisini kirletmesin diye çağrılır.

    Returns:
        None
    """
    for _ in range(8):
        try:
            ready, _, _ = select.select([sys.stdin], [], [], 0.02)
        except (OSError, ValueError):
            return
        if not ready:
            return
        try:
            sys.stdin.read(1)
        except (OSError, KeyboardInterrupt):
            return


def _read_key_timeout(timeout: float) -> Optional[str]:
    """
    Cbreak modda tek tuşu timeout ile okur; süre dolarsa None döner.

    ESC dizileri yutulup None olarak bildirilir (yeniden çizim tetikler).

    Args:
        timeout (float): Saniye cinsinden bekleme süresi.

    Returns:
        Optional[str]: Basılan tuş (küçük harf) veya timeout/ESC durumunda None.
    """
    try:
        ready, _, _ = select.select([sys.stdin], [], [], timeout)
    except (OSError, ValueError):
        return None
    if not ready:
        return None
    try:
        ch: str = sys.stdin.read(1)
    except (OSError, KeyboardInterrupt):
        return "q"
    if ch == "":
        return "q"
    if ch == "\x03":
        return "q"
    if ch == "\x1b":
        _drain_esc_sequence()
        return None
    if ch in ("\r", "\n"):
        return None
    return ch.lower()


def _handle_pause_resume(tasks: list[DownloadTask]) -> None:
    """
    ID ile görev duraklatır, devam ettirir veya yarım işi yeniden başlatır.

    Süreç canlıysa SIGSTOP/SIGCONT arasında geçiş yapar; süreç ölmüşse
    (elektrik kesintisi/çıkış sonrası) aynı komut yeniden koşulur.
    Tamamlanmış görevler yeniden başlatılmaz.

    Args:
        tasks (list[DownloadTask]): Güncel görev listesi anlık görüntüsü.

    Returns:
        None
    """
    t_idx: str = input(f"{_t('download_pause_prompt')}: ").strip()
    if t_idx.isdigit() and 1 <= int(t_idx) <= len(tasks):
        t: DownloadTask = tasks[int(t_idx) - 1]
        if t.is_live():
            if t.status == "Duraklatıldı":
                t.resume()
            elif t.status in ["İndiriliyor", "Başlatılıyor"]:
                t.pause()
            else:
                print(f"[{_t('warning')}] {_t('download_current_status').format(status=t.status)}")
        elif t.status == "Tamamlandı":
            print(f"[{_t('warning')}] {_t('download_current_status').format(status=t.status)}")
        else:
            print(f"[{_t('info')}] {t.name} ({t.progress})")
            t.restart()
    else:
        print(f"[{_t('error')}] {_t('download_invalid_id')}")


def _handle_cancel(dm: DownloadManager, tasks: list[DownloadTask]) -> None:
    """
    Kullanıcı onayıyla indirme görevini durdurup listeden kaldırır.

    Args:
        dm (DownloadManager): Singleton indirme yöneticisi.
        tasks (list[DownloadTask]): Güncel görev listesi anlık görüntüsü.

    Returns:
        None
    """
    t_idx: str = input(f"{_t('download_cancel_prompt')}: ").strip()
    if t_idx.isdigit() and 1 <= int(t_idx) <= len(tasks):
        t: DownloadTask = tasks[int(t_idx) - 1]
        confirm: str = input(f"{_t('download_cancel_confirm').format(name=t.name)}: ").strip().lower()
        if confirm in ('e', 'y'):
            t.stop()
            dm.remove_task(t)
            print(f"[{_t('info')}] {_t('download_cancelled')}")
    else:
        print(f"[{_t('error')}] {_t('download_invalid_id')}")


def _handle_clear_inactive(dm: DownloadManager) -> None:
    """
    Tamamlanan, durdurulan ve hatalı görevleri listeden temizler.

    Args:
        dm (DownloadManager): Singleton indirme yöneticisi.

    Returns:
        None
    """
    removed: int = dm.clear_inactive()
    print(f"[{_t('info')}] {_t('download_inactive_cleared').format(count=removed)}")


def _menu_loop_static(dm: DownloadManager) -> None:
    """
    Tty olmayan ortamlar için bloklayan klasik menü döngüsü.

    Args:
        dm (DownloadManager): Singleton indirme yöneticisi.

    Returns:
        None
    """
    while True:
        tasks: list[DownloadTask] = dm.get_downloads()
        print(_render_menu(tasks))
        ans: str = _read_choice(f"\n{_t('choice')}: ")
        if ans == 'q':
            break
        elif ans == '1':
            _handle_pause_resume(tasks)
        elif ans == '2':
            _handle_cancel(dm, tasks)
        elif ans == '3':
            _handle_clear_inactive(dm)


def _run_sub_prompt_cooked(action: str, dm: DownloadManager, tasks: list[DownloadTask], cooked_settings: object) -> None:
    """
    Alt istem süresince terminali cooked moda alıp bloklayan giriş yapar.

    Cbreak modda `input()` sağlıklı çalışmadığı için dışarıda saklanan
    temiz ayarlara geçici restorasyon gerekir.

    Args:
        action (str): "1", "2" veya "3" aksiyon kodu.
        dm (DownloadManager): Singleton indirme yöneticisi.
        tasks (list[DownloadTask]): Güncel görev listesi anlık görüntüsü.
        cooked_settings (object): Dinamik döngüye girmeden önce alınmış
            `termios.tcgetattr` çıktısı (cooked/echo açık).

    Returns:
        None
    """
    import termios

    fd: int = sys.stdin.fileno()
    try:
        termios.tcsetattr(fd, termios.TCSADRAIN, cooked_settings)  # type: ignore[arg-type]
        print()
        if action == '1':
            _handle_pause_resume(tasks)
        elif action == '2':
            _handle_cancel(dm, tasks)
        elif action == '3':
            _handle_clear_inactive(dm)
        if sys.stdin.isatty():
            try:
                input(f"\n{_t('press_enter_continue')}")
            except (KeyboardInterrupt, EOFError):
                # Kullanıcı Enter beklemeden çıktı; terminal finally'de geri yüklenir.
                pass
    finally:
        import tty

        try:
            tty.setcbreak(fd)
        except (OSError, ValueError) as exc:
            logger.debug(f"Terminal geri yuklenemedi: {exc}")


def _menu_loop_dynamic(dm: DownloadManager) -> None:
    """
    Tty terminallerde tek tuşla çalışan otomatik yenilemeli menü döngüsü.

    Diğer menülerle aynı ekranda kalır; tekerlek/ok olayları yutulur.

    Args:
        dm (DownloadManager): Singleton indirme yöneticisi.

    Returns:
        None
    """
    import termios
    import tty

    fd: int = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            tasks: list[DownloadTask] = dm.get_downloads()
            _draw(tasks)
            key: Optional[str] = _read_key_timeout(_REFRESH_INTERVAL)
            if key is None:
                continue
            if key == 'q':
                break
            if tasks and key in ('1', '2', '3'):
                _run_sub_prompt_cooked(key, dm, tasks, old_settings)
            elif not tasks and key in ('1', '2', '3'):
                continue
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def menu_downloads() -> None:
    """
    Dinamik otomatik yenilemeli indirme yönetimi menüsünü çalıştırır.

    Tty'de tek tuşla aynı ekranda yeniler; pipe/test ortamında
    bloklayan klasik döngüye düşer.

    Returns:
        None: Kullanıcı geri dönene kadar döngüde kalır.
    """
    dm = DownloadManager()
    try:
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                _menu_loop_dynamic(dm)
                return
            except (OSError, ValueError) as exc:
                logger.debug(f"Dinamik menu acilamadi, statik menuye dusuluyor: {exc}")
        _menu_loop_static(dm)
    except KeyboardInterrupt:
        print()
