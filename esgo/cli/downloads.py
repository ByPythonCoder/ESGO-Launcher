# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
İndirme Yönetimi Sunum Modülü.

ESGO indirme görevlerini listeleme, duraklatma/devam ettirme, iptal etme ve
temizleme işlemleri için CLI arayüzü sağlar. Tüm indirme mantığı
`esgo.core.download_manager.DownloadManager` içinde tutulur; bu modül yalnızca
kullanıcı etkileşimi ve tablo render işlemlerinden sorumludur.

Sorumluluk: `esgo.core.download_manager` verilerini okuma ve kullanıcı
komutlarını ilgili `DownloadTask` yöntemlerine (pause/resume/stop) devretme.
İş mantığı, dosya sistemi veya ağ katmanı bu dosyada uygulanmaz.
"""

from esgo.core.download_manager import DownloadManager
from esgo.core.i18n import _t


def _read_choice(prompt: str) -> str:
    """
    Kullanıcıdan tek satır giriş okur; Ctrl+C durumunda güvenli çıkış sağlar.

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

def menu_downloads() -> None:
    """
    İndirme yönetimi ana menüsünü çalıştırır.

    `DownloadManager.get_downloads()` ile görevleri listeler ve kullanıcı
    komutlarına göre yenileme, duraklatma/devam, iptal ve temizleme
    işlemlerini ilgili `DownloadTask` nesnelerine devreder.

    Returns:
        None: Kullanıcı geri dönene kadar döngüde kalır.
    """
    dm = DownloadManager()
    
    while True:
        tasks = dm.get_downloads()
        print(f"\n=== {_t('downloads_title')} ===")
        if not tasks:
            print(_t('download_none'))
            print(f"\nq) {_t('menu_back')}")
            ans = _read_choice(f"{_t('choice')}: ")
            if ans == 'q': break
            continue
            
        print(f"{'ID':<3} | {_t('download_col_name'):<27} | {'Platform':<12} | {_t('download_col_status'):<14} | {_t('download_col_progress'):<8} | {_t('download_col_speed'):<12} | {_t('download_col_eta')}")
        print("-" * 105)
        for i, t in enumerate(tasks, 1):
            t_name = t.name[:24] + "..." if len(t.name) > 27 else t.name
            print(f"{i:<3} | {t_name:<27} | {t.source:<12} | {t.status:<14} | {t.progress:<8} | {t.speed:<12} | {t.eta}")
            if "Hata" in t.status and getattr(t, "output_tail", None):
                print(f"    {_t('download_last_output')}: {t.output_tail[-1][:96]}")
        
        print("-" * 105)
        print(f"1) {_t('download_refresh_list')}")
        print(f"2) {_t('download_pause_resume')}")
        print(f"3) {_t('download_cancel_delete')}")
        print(f"4) {_t('download_clear_inactive')}")
        print(f"q) {_t('menu_back')}")
        
        ans = _read_choice(f"\n{_t('choice')}: ")
        if ans == 'q':
            break
        elif ans == '1':
            continue
        elif ans == '2':
            t_idx = input(f"{_t('download_pause_prompt')}: ").strip()
            if t_idx.isdigit() and 1 <= int(t_idx) <= len(tasks):
                t = tasks[int(t_idx)-1]
                if t.status == "Duraklatıldı":
                    t.resume()
                elif t.status in ["İndiriliyor", "Başlatılıyor"]:
                    t.pause()
                else:
                    print(f"[{_t('warning')}] {_t('download_current_status').format(status=t.status)}")
            else:
                print(f"[{_t('error')}] {_t('download_invalid_id')}")
        elif ans == '3':
            t_idx = input(f"{_t('download_cancel_prompt')}: ").strip()
            if t_idx.isdigit() and 1 <= int(t_idx) <= len(tasks):
                t = tasks[int(t_idx)-1]
                confirm = input(f"{_t('download_cancel_confirm').format(name=t.name)}: ").strip().lower()
                if confirm in ('e', 'y'):
                    t.stop()
                    dm.downloads.remove(t)
                    print(f"[{_t('info')}] {_t('download_cancelled')}")
        elif ans == '4':
            to_remove = [t for t in tasks if t.status in ["Tamamlandı", "Durduruldu"] or "Hata" in t.status]
            for t in to_remove:
                dm.downloads.remove(t)
            print(f"[{_t('info')}] {_t('download_inactive_cleared').format(count=len(to_remove))}")
