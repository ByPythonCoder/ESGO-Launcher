import os
import subprocess
import shutil
from esgo.core import logger

_HAS_WINETRICKS = shutil.which("winetricks") is not None

def is_winetricks_available() -> bool:
    return _HAS_WINETRICKS

def run_winetricks(prefix_path: str, proton_path: str, packages: list[str] = None, use_gui: bool = False):
    """
    Belirtilen wine prefix üzerinde winetricks çalıştırır.
    use_gui=True ise komut satırına argüman vermeden çalışarak Zenity/YAD arayüzünü açar.
    packages listesi doluysa bu paketleri sessizce / komutla kurar (örn: ['dxvk', 'corefonts']).
    """
    if not is_winetricks_available():
        logger.error("Winetricks sistemde kurulu değil.")
        return False, "Winetricks sistemde bulunamadı (lütfen yükleyin: sudo pacman -S winetricks vb.)."

    env = os.environ.copy()
    if prefix_path:
        env["WINEPREFIX"] = prefix_path
        
    # Eğer özel bir proton_path (wine aracı) seçiliyse, winetricks'in o wine'ı kullanmasını sağlayalım
    if proton_path:
        act_wine = proton_path
        if os.path.isdir(proton_path):
            if os.path.exists(os.path.join(proton_path, "files/bin/wine")): # Proton yapısı
                 act_wine = os.path.join(proton_path, "files/bin/wine")
            elif os.path.exists(os.path.join(proton_path, "bin/wine")):
                 act_wine = os.path.join(proton_path, "bin/wine")
            elif os.path.exists(os.path.join(proton_path, "wine")):
                 act_wine = os.path.join(proton_path, "wine")
        
        if os.path.exists(act_wine):
            env["WINE"] = act_wine

    cmd = ["winetricks"]
    
    if use_gui:
        # argümansız çalışınca zenity gui çıkar
        pass
    elif packages:
        # Sessiz/katılımsız kurulum önerisi '-q' eklenebilir, fakat progressi görmek için opsiyonel bırakıyoruz.
        cmd.extend(packages)
    else:
        # gui de yok arguman da yok
        pass

    try:
        logger.info(f"Winetricks baslatiliyor: {cmd} (Prefix: {prefix_path})")
        # subprocess.run çalışırken eğer gui ise kullanıcının gui ile işi bitene kadar bekler
        if use_gui:
            subprocess.run(cmd, env=env)
        else:
            # Arka planda veya terminalde paket kurarken Microsoft sunucularının yanıt vermemesi/donması riskine karşı:
            try:
                subprocess.run(cmd, env=env, timeout=1800)
            except subprocess.TimeoutExpired:
                logger.error("Winetricks isleme devam edemedi (Zaman Asimi - 30 Dk).")
                return False, "İşlem çok uzun sürdüğü için (zaman aşımı) iptal edildi. İnternet bağlantınızı veya sunucuyu kontrol edin."
        return True, "İşlem tamamlandı."
    except Exception as e:
        logger.error(f"Winetricks calistirilamadi: {e}")
        return False, str(e)
