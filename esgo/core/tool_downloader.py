# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Harici Araç İndirici ve Güncelleyici Modülü.

GitHub Releases API üzerinden `legendary`, `nile`, `butler`, `gogdl`, `proton` ve `soda`
araçlarının sistem mimarisine uygun (x86_64 / aarch64) en güncel sürümlerini indirir,
arşivlerini (ZIP/TAR) güvenle açar ve `~/.local/share/esgo/bin/` dizinine kurar.
"""

import json
import os
from pathlib import Path
import platform
import shutil
import stat
import tarfile
import urllib.parse
import hashlib
import urllib.request
import zipfile
from typing import Optional, Tuple

from esgo.core import logger
from esgo.core.xdg import esgo_bin_dir

USER_BIN_DIR: str = str(esgo_bin_dir())

# Araçların GitHub Repo bilgileri
TOOLS_MAP: dict[str, str] = {
    "legendary": "Heroic-Games-Launcher/legendary",
    "nile": "imLinguin/nile",
    "butler": "itchio/butler",
    "gogdl": "Heroic-Games-Launcher/heroic-gogdl",
    "proton": "GloriousEggroll/proton-ge-custom",
    "soda": "bottlesdevs/wine",
    "vapor": "ByPythonCoder/vapor",
    "steamhost": "ByPythonCoder/vapor",
}

# Ağ zaman aşımı süresi (saniye)
_NET_TIMEOUT: int = 30


def _download_file(url: str, target_path: str) -> None:
    """
    Belirtilen HTTPS URL'sindeki dosyayı akış halinde hedef yola indirir.

    Args:
        url (str): İndirilecek dosyanın HTTPS URL'si.
        target_path (str): Hedef yerel dosya yolu.

    Raises:
        ValueError: URL HTTPS protokolünü kullanmıyorsa.
        urllib.error.URLError: Ağ bağlantısı veya indirme hatası oluşursa.
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Güvenli olmayan indirme adresi: {url}")

    req = urllib.request.Request(url, headers={"User-Agent": "ESGO-Launcher"})
    with urllib.request.urlopen(req, timeout=_NET_TIMEOUT) as response:
        with open(target_path, "wb") as out:
            shutil.copyfileobj(response, out)


def _verify_sha256(file_path: str, expected_digest: str) -> bool:
    """
    Dosyanın SHA256 özetini doğrular.

    Args:
        file_path (str): Doğrulanacak dosya yolu.
        expected_digest (str): Beklenen digest ("sha256:..." formatında veya ham hex).

    Returns:
        bool: Eşleşiyorsa True, aksi halde False.
    """
    try:
        hex_digest = expected_digest.split(":", 1)[-1].strip().lower()
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        actual = h.hexdigest().lower()
        return actual == hex_digest
    except OSError as e:
        logger.warning(f"SHA256 dogrulama icin dosya okunamadi ({file_path}): {e}")
        return False



def _safe_zip_member_path(base_dir: str, member_name: str) -> Optional[str]:
    """
    ZIP arşiv üyesinin dizin geçişi (Zip Slip) saldırılarına karşı güvenli olduğunu doğrular.

    Args:
        base_dir (str): Çıkarmanın yapılacağı temel dizin.
        member_name (str): Arşiv üyesinin göreceli adı.

    Returns:
        Optional[str]: Güvenliyse hedef mutlak yol; dizin dışına çıkıyorsa None.
    """
    target_path = os.path.realpath(str(Path(base_dir) / member_name))
    base_real = os.path.realpath(base_dir)
    if os.path.commonpath([base_real, target_path]) != base_real:
        return None
    return target_path


def _safe_archive_member_path(base_dir: str, member_name: str) -> Optional[str]:
    """
    TAR arşiv üyesinin güvenli hedef yolunu doğrular.

    Args:
        base_dir (str): Çıkarmanın yapılacağı temel dizin.
        member_name (str): Arşiv üyesinin göreceli adı.

    Returns:
        Optional[str]: Güvenliyse hedef mutlak yol; dizin dışına çıkıyorsa None.
    """
    target_path = os.path.realpath(str(Path(base_dir) / member_name))
    base_real = os.path.realpath(base_dir)
    if os.path.commonpath([base_real, target_path]) != base_real:
        return None
    return target_path


def _extract_zip_member(zip_ref: zipfile.ZipFile, member_name: str, output_path: str) -> None:
    """
    ZIP arşivindeki tek bir üyeyi belirtilen çıktı dosyasına yazar.

    Args:
        zip_ref (zipfile.ZipFile): Açık ZIP dosya nesnesi.
        member_name (str): Çıkarılacak üye adı.
        output_path (str): Hedef dosya yolu.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with zip_ref.open(member_name, "r") as src, open(output_path, "wb") as dst:
        shutil.copyfileobj(src, dst)


def _version_file(tool_name: str) -> str:
    """
    Aracın kurulu sürüm bilgisinin saklandığı dosya yolunu döndürür.

    Args:
        tool_name (str): Araç adı.

    Returns:
        str: Versiyon dosyasının mutlak yolu (örn: ~/.local/share/esgo/bin/legendary.version).
    """
    return str(Path(USER_BIN_DIR) / f"{tool_name}.version")


def _read_installed_version(tool_name: str) -> Optional[str]:
    """
    Yerelde kurulu aracın sürüm etiketini okur.

    Returns:
        Optional[str]: Kayıtlı etiket veya dosya yoksa None.
    """
    vf = _version_file(tool_name)
    if os.path.isfile(vf):
        try:
            with open(vf, "r", encoding="utf-8") as f:
                v = f.read().strip()
                return v or None
        except OSError as e:
            logger.debug(f"Versiyon dosyası okunamadı ({vf}): {e}")
    return None


def _write_version(tool_name: str, tag: str) -> None:
    """
    Aracın sürüm etiketini kalıcı olarak kaydeder.

    Args:
        tool_name (str): Araç adı.
        tag (str): GitHub release tag (örn: GE-Proton11-6).
    """
    vf = _version_file(tool_name)
    try:
        os.makedirs(os.path.dirname(vf), exist_ok=True)
        with open(vf, "w", encoding="utf-8") as f:
            f.write(tag.strip())
    except OSError as e:
        logger.debug(f"Versiyon dosyası yazılamadı ({vf}): {e}")


def _is_up_to_date(tool_name: str, tag: str, force: bool) -> bool:
    """
    Kurulu sürümün kayıttaki sürüm etiketiyle aynı ve ikili mevcutsa True döndürür.

    Güncelleme mevcutsa bilgilendirme basar ancak False döndürür (indirme sürer).

    Args:
        tool_name: Araç adı.
        tag: Release etiketi; boşsa sürüm karşılaştırması yapılmaz.
        force: True ise zorla indirme istenmiştir, kontrol atlanır.

    Returns:
        Araç güncel sayılıyorsa True.
    """
    if force or not tag:
        return False
    installed = _read_installed_version(tool_name)
    exists = os.path.exists(str(Path(USER_BIN_DIR) / tool_name))
    if installed == tag and exists:
        print(f"[BİLGİ] {tool_name} zaten güncel ({tag}) — indirme atlandı.")
        logger.info(f"{tool_name} güncel, atlandı: {tag}")
        return True
    if installed and installed != tag:
        print(f"[BİLGİ] {tool_name} güncellemesi mevcut: {installed} → {tag}")
    return False


def _select_asset(
    assets: list[dict[str, object]], tool_name: str, machine: str
) -> Optional[Tuple[str, bool, bool]]:
    """
    Release assetleri arasından sisteme uygun Linux ikiliğini seçer.

    İmza/belge dosyaları ve uyumsuz mimari assetleri elenir; butler için
    yalnızca linux, vapor/steamhost için aynı repodaki diğer araç hariç tutulur.
    Uzantı koşuluna uyan ilk asset anında döner; hiçbiri uymazsa koşula uymayan
    son dış eşleşme korunur (mevcut davranış).

    Args:
        assets: GitHub API asset kayıtları.
        tool_name: İndirilecek aracın adı.
        machine: Küçük harf mimari bilgisi (örn. `x86_64`).

    Returns:
        (İndirme URL'si, zip mi, tar mı) üçlüsü; dış koşula uyan asset yoksa None.
    """
    is_x86 = machine in ["x86_64", "amd64", "x64"]
    is_arm = machine in ["arm64", "aarch64"]
    candidate: Optional[Tuple[str, bool, bool]] = None
    for asset in assets:
        name = str(asset.get("name") or "").lower()

        # İmza / belge dosyalarını atla
        if any(x in name for x in [".sha", ".asc", ".sig", ".txt", ".md"]):
            continue

        # Önce mimari kontrolü yap - sadece sistemle uyumlu assetleri al
        if is_x86:
            if not any(x in name for x in ["x86_64", "amd64", "x64"]):
                continue
        elif is_arm:
            if not any(x in name for x in ["arm64", "aarch64"]):
                continue
        else:
            continue

        # Butler için özel kontrol
        if tool_name == "butler" and "linux" not in name:
            continue

        # Vapor/Steamhost ayni repodan gelir; "linux" token'i ikisi icin de
        # gectiginden dogru binary'yi arac adina gore ayirt et
        if tool_name in ("vapor", "steamhost") and tool_name not in name:
            continue

        if "linux" in name or tool_name in name:
            is_zip = name.endswith(".zip")
            is_tar = name.endswith(".tar.xz") or name.endswith(".tar.gz")
            candidate = (str(asset.get("browser_download_url") or ""), is_zip, is_tar)
            if is_zip or is_tar or not ("." in name[-5:]):  # .exe vs atlamak için
                return candidate
    return candidate


def _download_and_verify(
    download_url: str, temp_path: str, assets: list[dict[str, object]], tool_name: str
) -> bool:
    """
    Aracı indirir ve SHA256 bütünlüğünü zorunlu olarak doğrular.

    GitHub API digest sunmazsa veya özet eşleşmezse indirme iptal edilir ve
    geçici dosya silinir.

    Args:
        download_url: İndirilecek dosyanın URL'si.
        temp_path: İndirilecek geçici dosya yolu.
        assets: Digest araması için release asset kayıtları.
        tool_name: Araç adı (mesajlarda kullanılır).

    Returns:
        Doğrulama başarılıysa True.
    """
    print(f"[SİSTEM] {tool_name} indiriliyor: {os.path.basename(download_url)}")
    _download_file(download_url, temp_path)
    # SHA256 doğrulama zorunludur: GitHub API digest sunmazsa indirme iptal edilir.
    expected_digest = ""
    for _a in assets:
        if _a.get("browser_download_url") == download_url:
            expected_digest = str(_a.get("digest") or "")
            break
    if not expected_digest or not _verify_sha256(temp_path, expected_digest):
        if expected_digest:
            print(f"[HATA] {tool_name} SHA256 doğrulaması başarısız — indirme bütünlüğü bozulmuş olabilir.")
            logger.error(f"SHA256 mismatch for {tool_name}: expected {expected_digest}")
        else:
            print(f"[HATA] {tool_name} için SHA256 özeti bulunamadı — bütünlüğü doğrulanamayan indirme iptal edildi.")
            logger.error(f"SHA256 digest bulunamadı, indirme iptal edildi: {tool_name}")
        try:
            os.remove(temp_path)
        except OSError as exc:
            logger.debug(f"Geçici indirme dosyası silinemedi ({temp_path}): {exc}")
        return False
    logger.info(f"SHA256 doğrulandı: {tool_name}")
    return True


def _install_zip_archive(temp_path: str, tool_name: str, target_path: str) -> None:
    """
    ZIP arşivindeki araç ikilisini bulup hedef yola kurar.

    Önce araç adıyla eşleşen üye tercih edilir; bulunamazsa tüm üyeler
    güvenli yollarla çıkarılır. Arşiv üyesi yolları daima `_safe_zip_member_path`
    üzerinden doğrulanır (zip-slip koruması).

    Args:
        temp_path: İndirilen ZIP dosyasının yolu.
        tool_name: Araç adı.
        target_path: Kurulacak ikilinin hedef yolu.
    """
    print(f"[ARŞİV] {tool_name} (ZIP) dosyaları çıkarılıyor...")
    with zipfile.ZipFile(temp_path, "r") as zip_ref:
        extracted_name = ""
        for member in zip_ref.namelist():
            if not member.endswith("/") and (
                member.lower() == tool_name or member.lower().endswith("/" + tool_name)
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
                        os.removedirs(str(Path(USER_BIN_DIR) / os.path.dirname(member)))
                    except OSError as e:
                        logger.debug(f"Arşiv temizliğinde klasör silinemedi: {e}")
                else:
                    if extracted_full_path != target_path:
                        if os.path.exists(target_path):
                            os.remove(target_path)
                        os.rename(extracted_full_path, target_path)
                extracted_name = tool_name
                break

        if not extracted_name:
            for member in zip_ref.namelist():
                if member.endswith("/"):
                    continue
                extracted_target_path = _safe_zip_member_path(USER_BIN_DIR, member)
                if extracted_target_path:
                    _extract_zip_member(zip_ref, member, extracted_target_path)


def _install_tar_archive(temp_path: str, tool_name: str) -> str:
    """
    TAR/TAR.XZ arşivini araç dizinine güvenli şekilde açar.

    Üst dizin soyulur, yol kaçışları ve mutlak/bağıl dışarı kaçan linkler
    elenir; dosya izinleri arşivdeki mod korunarak yazılır.

    Args:
        temp_path: İndirilen tar dosyasının yolu.
        tool_name: Araç adı (kurulum dizini adı olarak kullanılır).

    Returns:
        Kurulum dizini yolu (araç bu dizinin tamamıdır).
    """
    print(f"[ARŞİV] {tool_name} (TAR) dosyaları çıkarılıyor...")
    target_extract_dir = str(Path(USER_BIN_DIR) / tool_name)
    if os.path.exists(target_extract_dir) and os.path.isdir(target_extract_dir):
        shutil.rmtree(target_extract_dir)

    os.makedirs(target_extract_dir, exist_ok=True)
    with tarfile.open(temp_path, "r:*") as tar_ref:
        members = tar_ref.getmembers()
        base_folder = None
        for m in members:
            if "/" in m.name:
                base_folder = m.name.split("/")[0]
                break

        for member in members:
            if not member.isdir():
                if ".." in member.name or member.name.startswith("/"):
                    continue

                rel_path = member.name
                if base_folder and rel_path.startswith(base_folder + "/"):
                    rel_path = rel_path[len(base_folder) + 1:]

                extracted_path = _safe_archive_member_path(target_extract_dir, rel_path)
                if not extracted_path:
                    print(f"[UYARI] Güvenli olmayan arşiv yolu atlandı: {member.name}")
                    continue
                os.makedirs(os.path.dirname(extracted_path), exist_ok=True)

                if member.issym() or member.islnk():
                    # Güvenli symlink/hardlink çıkarımı: hedef mutlak yol veya dışarı kaçış içermemeli
                    link_target = member.linkname
                    if os.path.isabs(link_target):
                        logger.debug(f"Mutlak link hedefi atlandı: {member.name} -> {link_target}")
                        continue
                    # Bağıl hedefi çözümle ve base dışına çıkıp çıkmadığını kontrol et
                    link_dir = os.path.dirname(extracted_path)
                    resolved = os.path.normpath(str(Path(link_dir) / link_target))
                    base_real = os.path.realpath(target_extract_dir)
                    # commonpath kontrolü: symlink hedefi base dışına çıkmamalı (eğer dosya henüz yoksa normpath yeterli)
                    try:
                        if os.path.commonpath([base_real, os.path.abspath(resolved)]) != base_real:
                            # Hedef base dışına çıkmıyorsa bile, protonfixes gibi içsel linkler genelde güvenlidir;
                            # sadece mutlak dışarı kaçışı engelle, bağıl iç linklere izin ver
                            if link_target.startswith("..") and ".." in os.path.relpath(resolved, base_real):
                                logger.debug(f"Şüpheli link atlandı: {member.name} -> {link_target}")
                                continue
                    except ValueError as exc:
                        logger.debug(f"commonpath denetimi atlandi ({member.name}): {exc}")
                    # Eski dosya/symlink varsa temizle
                    if os.path.lexists(extracted_path):
                        try:
                            os.unlink(extracted_path)
                        except OSError as exc:
                            logger.debug(f"Eski link/dosya silinemedi ({extracted_path}): {exc}")
                    try:
                        os.symlink(link_target, extracted_path)
                    except OSError as e:
                        logger.debug(f"Symlink oluşturulamadı ({member.name}): {e}")
                    continue

                src = tar_ref.extractfile(member)
                if src is None:
                    continue
                with src, open(extracted_path, "wb") as dst:
                    shutil.copyfileobj(src, dst)

                os.chmod(extracted_path, member.mode)

    return target_extract_dir


def _finalize_tool_install(tool_name: str, target_path: str, tag: str) -> bool:
    """
    Kurulu aracı sonlandırır: çalıştırma izinleri ve sürüm kaydı yazar.

    Args:
        tool_name: Araç adı.
        target_path: Kurulan ikili veya dizin yolu.
        tag: Release etiketi; boşsa sürüm dosyası yazılmaz.

    Returns:
        Hedef mevcutsa ve kurulum tamamlandıysa True.
    """
    if os.path.exists(target_path):
        if not os.path.isdir(target_path):
            st = os.stat(target_path)
            os.chmod(target_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        # Sürüm etiketini kalıcı kaydet (bir sonraki güncellemede karşılaştırma için)
        if tag:
            _write_version(tool_name, tag)
        logger.info(f"Arac basariyla kuruldu: {target_path} ({tag or 'unknown'})")
        print(f"[BAŞARILI] {tool_name} başarıyla kuruldu: {target_path}")
        return True

    print(f"[HATA] {tool_name} kurulurken bir sorun oluştu.")
    return False


def download_tool(tool_name: str, force: bool = False) -> bool:
    """
    GitHub Releases üzerinden belirtilen aracın en son sürümünü indirir ve kurar.

    Yalnızca yeni sürüm varsa indirme yapılır; zaten güncel ise atlanır.
    Zorla yeniden indirme için `force=True` kullanılabilir.

    Args:
        tool_name (str): İndirilecek aracın adı ('legendary', 'nile', 'butler', 'gogdl', 'proton', 'soda').
        force (bool, optional): True ise sürüm kontrolü atlanır ve yeniden indirilir.

    Returns:
        bool: İndirme ve kurulum başarılıysa veya zaten güncelse True, aksi halde False.
    """
    if tool_name not in TOOLS_MAP:
        print(f"[HATA] {tool_name} için indirme kuralı tanımlanmadı.")
        return False

    repo = TOOLS_MAP[tool_name]
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"

    machine = platform.machine().lower()

    temp_path: Optional[str] = None
    try:
        print(f"\n[BİLGİ] {tool_name} için güncel sürüm bilgisi alınıyor (Mimari: {machine})...")
        req = urllib.request.Request(api_url, headers={"User-Agent": "ESGO-Launcher"})
        with urllib.request.urlopen(req, timeout=_NET_TIMEOUT) as response:
            data: dict[str, object] = json.loads(response.read().decode("utf-8"))

        # Sürüm kontrolü — zaten güncelse indirme atlanır (force hariç)
        tag = str(data.get("tag_name") or data.get("name") or "")
        if _is_up_to_date(tool_name, tag, force):
            return True

        assets = data.get("assets", [])
        selected = _select_asset(assets, tool_name, machine)
        if selected is None:
            print(f"[HATA] {tool_name} için sisteminize uygun ({machine}) Linux sürümü bulunamadı.")
            return False
        download_url, is_zip, is_tar = selected

        os.makedirs(USER_BIN_DIR, exist_ok=True)
        target_path = str(Path(USER_BIN_DIR) / tool_name)

        # Tar dosyası ise uzantısını doğru al
        ext = ".tmp"
        if is_zip:
            ext = ".zip"
        elif is_tar:
            ext = ".tar.xz" if "tar.xz" in download_url else ".tar.gz"

        temp_path = target_path + ext

        if not _download_and_verify(download_url, temp_path, assets, tool_name):
            return False

        if is_zip:
            _install_zip_archive(temp_path, tool_name, target_path)
        elif is_tar:
            target_path = _install_tar_archive(temp_path, tool_name)
        else:
            if os.path.exists(target_path):
                if os.path.isdir(target_path):
                    shutil.rmtree(target_path)
                else:
                    os.remove(target_path)
            os.rename(temp_path, target_path)
            temp_path = None

        return _finalize_tool_install(tool_name, target_path, tag)

    except Exception as e:
        logger.error(f"Araç indirilirken hata oluştu ({tool_name}): {e}")
        print(f"[HATA] İndirme başarısız: {e}")
        return False
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError as e:
                logger.debug(f"Gecici dosya temizlenemedi ({temp_path}): {e}")

