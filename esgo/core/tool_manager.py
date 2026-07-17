import os
import shutil
import sys
from esgo.core import logger

# ESGO'nun araçlarını saklayacağı kullanıcı dizini
USER_BIN_DIR = os.path.expanduser("~/.local/share/esgo/bin")

if getattr(sys, 'frozen', False):
    # Paketliyse, araçlar _MEIPASS (geçici klasör) içindedir
    INTERNAL_DIR = getattr(sys, '_MEIPASS')
    TOOLS_DIR = os.path.join(INTERNAL_DIR, "esgo", "tools")
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    TOOLS_DIR = os.path.join(BASE_DIR, "esgo", "tools")

def get_tool_path(tool_name: str) -> str:
    """
    Belirtilen aracın tam yolunu akıllıca bulur:
    1. Kullanıcı özel dizini (~/.local/share/esgo/bin) - En güncel manuel indirmeler için
    2. Sistem PATH'i (shutil.which) - Sistem paketleri için
    3. ESGO Gömülü araçlar (TOOLS_DIR) - Fallback

    Not: Dönen yol her zaman bir executable dosyaya işaret eder.
    Eğer araç bir dizinse (örneğin soda/proton), içindeki wine binary'si döndürülür.
    """
    
    # 1. Kullanıcı dizini (En öncelikli - Güncellemeler buraya inecek)
    user_path = os.path.join(USER_BIN_DIR, tool_name)
    if os.path.lexists(user_path):
        if os.path.islink(user_path) and not os.path.exists(user_path):
            # Kirik sembolik baglanti - temizle ve bir sonraki yönteme geç
            logger.warning(f"Kirik sembolik baglanti temizleniyor: {user_path}")
            try:
                os.unlink(user_path)
            except OSError:
                pass
        elif os.path.isfile(user_path) and os.access(user_path, os.X_OK):
            return user_path
        # Dizinse içinde wine/proton binary'si ara (soda, proton gibi araçlar için)
        if os.path.isdir(user_path):
            wine_bin = find_wine_binary(user_path)
            if wine_bin:
                return wine_bin
    
    # 2. Sistem PATH'i
    system_path = shutil.which(tool_name)
    if system_path:
        return system_path
        
    # 3. ESGO Gömülü araçlar (Fallback / Klasik yöntem)
    # Önce tools/name/name (eski yapı)
    embedded_path = os.path.join(TOOLS_DIR, tool_name, tool_name)
    if os.path.exists(embedded_path):
        return embedded_path
    
    # Sonra tools/name (flat yapı)
    embedded_flat = os.path.join(TOOLS_DIR, tool_name)
    if os.path.exists(embedded_flat):
        return embedded_flat
        
    logger.error(f"Bagimli arac bulunamadi: {tool_name}")
    return ""


def find_wine_binary(search_dir: str) -> str:
    """Bir dizin altında wine/proton çalıştırılabilirini递归 olarak arar."""
    if not os.path.isdir(search_dir):
        return ""

    # Önce yaygın konumları dene
    candidates = [
        os.path.join(search_dir, "proton"),
        os.path.join(search_dir, "bin", "wine"),
        os.path.join(search_dir, "wine"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c

    # Alt dizinlerde recursive ara
    try:
        for root, dirs, files in os.walk(search_dir):
            for f in files:
                if f in ("wine", "proton", "wine64"):
                    fp = os.path.join(root, f)
                    if os.access(fp, os.X_OK):
                        return fp
    except (PermissionError, OSError):
        pass

    return ""


def find_any_wine_in_esgo_bin() -> str:
    """~/.local/share/esgo/bin altında herhangi bir wine/proton binary'si arar."""
    if not os.path.isdir(USER_BIN_DIR):
        return ""

    # Önce soda, sonra proton dizinlerine bak
    for tool in ("soda", "proton"):
        d = os.path.join(USER_BIN_DIR, tool)
        if os.path.isdir(d) or (os.path.islink(d) and os.path.exists(d)):
            result = find_wine_binary(d)
            if result:
                return result

    # Hiçbiri yoksa tüm dizini tara (proton_bak vb.)
    return find_wine_binary(USER_BIN_DIR)
