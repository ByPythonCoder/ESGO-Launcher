import os
import urllib.request
import urllib.parse
import json
import stat
import platform
import shutil
from esgo.core import logger

USER_BIN_DIR = os.path.expanduser("~/.local/share/esgo/bin")

# Araçların GitHub Repo bilgileri
TOOLS_MAP = {
    "legendary": "Heroic-Games-Launcher/legendary",
    "nile": "imLinguin/nile",
    "butler": "itchio/butler",
    "gogdl": "Heroic-Games-Launcher/heroic-gogdl",
    "proton": "CachyOS/proton-cachyos",
    "soda": "bottlesdevs/wine"
}

# Ağ zaman aşımı süresi (saniye)
_NET_TIMEOUT = 30


def _download_file(url: str, target_path: str):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Güvenli olmayan indirme adresi: {url}")

    req = urllib.request.Request(url, headers={"User-Agent": "ESGO-Launcher"})
    with urllib.request.urlopen(req, timeout=_NET_TIMEOUT) as response:
        with open(target_path, "wb") as out:
            shutil.copyfileobj(response, out)


def _safe_zip_member_path(base_dir: str, member_name: str) -> str | None:
    target_path = os.path.realpath(os.path.join(base_dir, member_name))
    base_real = os.path.realpath(base_dir)
    if os.path.commonpath([base_real, target_path]) != base_real:
        return None
    return target_path


def _safe_archive_member_path(base_dir: str, member_name: str) -> str | None:
    target_path = os.path.realpath(os.path.join(base_dir, member_name))
    base_real = os.path.realpath(base_dir)
    if os.path.commonpath([base_real, target_path]) != base_real:
        return None
    return target_path


def _extract_zip_member(zip_ref, member_name: str, output_path: str):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with zip_ref.open(member_name, "r") as src, open(output_path, "wb") as dst:
        shutil.copyfileobj(src, dst)


def download_tool(tool_name: str) -> bool:
    """GitHub üzerinden ilgili aracın en güncel Linux binary'sini indirir."""
    if tool_name not in TOOLS_MAP:
        print(f"[HATA] {tool_name} için indirme kuralı tanımlanmadı.")
        return False

    repo = TOOLS_MAP[tool_name]
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"

    machine = platform.machine().lower()
    is_x86 = machine in ["x86_64", "amd64", "x64"]
    is_arm = machine in ["arm64", "aarch64"]

    temp_path = None
    try:
        print(f"\n[BİLGİ] {tool_name} için güncel sürüm bilgisi alınıyor (Mimari: {machine})...")
        req = urllib.request.Request(api_url, headers={"User-Agent": "ESGO-Launcher"})
        with urllib.request.urlopen(req, timeout=_NET_TIMEOUT) as response:
            data = json.loads(response.read().decode())

        assets = data.get("assets", [])
        download_url = ""
        is_zip = False

        for asset in assets:
            name = asset["name"].lower()

            # İmza / belge dosyalarını atla
            if any(x in name for x in [".sha", ".asc", ".sig", ".txt", ".md"]):
                continue

            match_arch = False
            if is_x86 and any(x in name for x in ["x86_64", "amd64", "x64"]):
                # v3 veya v4 olanları direkt base ile eşleştirebiliriz ama en güvenlisi ilk bulduğu
                match_arch = True
            elif is_arm and any(x in name for x in ["arm64", "aarch64"]):
                match_arch = True
            elif name == tool_name or tool_name in name:
                match_arch = True

            # Butler için özel kontrol
            if tool_name == "butler" and "linux" in name and "amd64" in name:
                match_arch = True

            if ("linux" in name or tool_name in name) and match_arch:
                # Eger ayni anda hem v3 hem base varsa, genis uyumluluk icin v3 haricini tercih et (ilk buldugu)
                if "v3" in name and not is_arm:
                    # Gelişmiş mimarileri şimdilik pas geçip standart olanı bekleyelim (Eğer isterseniz direkt alabiliriz)
                    pass
                download_url = asset["browser_download_url"]
                is_zip = name.endswith(".zip")
                is_tar = name.endswith(".tar.xz") or name.endswith(".tar.gz")
                if is_zip or is_tar or not ("." in name[-5:]): # .exe vs atlamak icin
                    break

        if not download_url:
            print(f"[HATA] {tool_name} için sisteminize uygun ({machine}) Linux sürümü bulunamadı.")
            return False

        os.makedirs(USER_BIN_DIR, exist_ok=True)
        target_path = os.path.join(USER_BIN_DIR, tool_name)
        
        # Tar dosyası ise uzantısını doğru al
        ext = ".tmp"
        if is_zip: ext = ".zip"
        elif is_tar: ext = ".tar.xz" if "tar.xz" in download_url else ".tar.gz"
        
        temp_path = target_path + ext

        print(f"[SİSTEM] {tool_name} indiriliyor: {os.path.basename(download_url)}")
        _download_file(download_url, temp_path)

        if is_zip:
            print(f"[ARŞİV] {tool_name} (ZIP) dosyaları çıkarılıyor...")
            import zipfile
            with zipfile.ZipFile(temp_path, "r") as zip_ref:
                extracted_name = ""
                for member in zip_ref.namelist():
                    if not member.endswith("/") and (
                        member.lower() == tool_name
                        or member.lower().endswith("/" + tool_name)
                    ):
                        extracted_full_path = _safe_zip_member_path(USER_BIN_DIR, member)
                        if not extracted_full_path:
                            print(f"[UYARI] Güvenli olmayan dosya atlandı: {member}")
                            continue

                        _extract_zip_member(zip_ref, member, extracted_full_path)
                        if os.path.dirname(member):
                            if os.path.exists(target_path):
                                os.remove(target_path)
                            os.rename(extracted_full_path, target_path)
                            try:
                                os.removedirs(os.path.join(USER_BIN_DIR, os.path.dirname(member)))
                            except OSError:
                                pass
                        else:
                            if extracted_full_path != target_path:
                                if os.path.exists(target_path):
                                    os.remove(target_path)
                                os.rename(extracted_full_path, target_path)
                        extracted_name = tool_name
                        break

                if not extracted_name:
                    for member in zip_ref.namelist():
                        if member.endswith("/"): continue
                        extracted_target_path = _safe_zip_member_path(USER_BIN_DIR, member)
                        if extracted_target_path:
                            _extract_zip_member(zip_ref, member, extracted_target_path)
        elif is_tar:
            print(f"[ARŞİV] {tool_name} (TAR) dosyaları çıkarılıyor...")
            import tarfile
            # Eger proton iniyorsa, klasoru dogrudan hedef dizin adiyla cikarmaliyiz
            target_extract_dir = os.path.join(USER_BIN_DIR, tool_name)
            if os.path.exists(target_extract_dir) and os.path.isdir(target_extract_dir):
                shutil.rmtree(target_extract_dir)
                
            os.makedirs(target_extract_dir, exist_ok=True)
            with tarfile.open(temp_path, "r:*") as tar_ref:
                # Klasörün içindeki tüm dosyaları bir üst dizine taşıyarak çıkarmak için
                members = tar_ref.getmembers()
                # Ana klasör adını bul (ilk klasör)
                base_folder = None
                for m in members:
                    if "/" in m.name:
                        base_folder = m.name.split("/")[0]
                        break
                        
                for member in members:
                    if not member.isdir():
                        if member.issym() or member.islnk():
                            print(f"[UYARI] Link içeren arşiv üyesi atlandı: {member.name}")
                            continue
                        # Güvenlik kontrolü
                        if ".." in member.name or member.name.startswith("/"):
                            continue
                        
                        # İçindeki ana klasörü yok sayıp, doğrudan hedefe aç
                        rel_path = member.name
                        if base_folder and rel_path.startswith(base_folder + "/"):
                            rel_path = rel_path[len(base_folder) + 1:]
                            
                        extracted_path = _safe_archive_member_path(target_extract_dir, rel_path)
                        if not extracted_path:
                            print(f"[UYARI] Güvenli olmayan arşiv yolu atlandı: {member.name}")
                            continue
                        os.makedirs(os.path.dirname(extracted_path), exist_ok=True)
                        
                        src = tar_ref.extractfile(member)
                        if src is None:
                            continue
                        with src, open(extracted_path, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                            
                        # Dosya izinlerini koru (özellikle executable için)
                        os.chmod(extracted_path, member.mode)
            
            target_path = target_extract_dir
        else:
            if os.path.exists(target_path):
                if os.path.isdir(target_path):
                    shutil.rmtree(target_path)
                else:
                    os.remove(target_path)
            os.rename(temp_path, target_path)
            temp_path = None

        if os.path.exists(target_path):
            if not os.path.isdir(target_path):
                st = os.stat(target_path)
                os.chmod(target_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            print(f"[BAŞARILI] {tool_name} başarıyla kuruldu: {target_path}")
            return True
        else:
            print(f"[HATA] {tool_name} kurulurken bir sorun oluştu.")
            return False

    except Exception as e:
        logger.error(f"Araç indirilirken hata oluştu ({tool_name}): {e}")
        print(f"[HATA] İndirme başarısız: {e}")
        return False
    finally:
        # Her durumda geçici dosyayı temizle
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
