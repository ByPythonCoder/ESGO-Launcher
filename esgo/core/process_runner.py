# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Merkezî Harici Süreç Çalıştırma Modülü.

Tüm kısa ömürlü harici süreçler (platform araç sorgularından login akışlarına)
bu modül üzerinden çalıştırılır; böylece süreç başlatma tek, test edilebilir
ve denetlenebilir bir noktada toplanır (AI_GUIDELINES Rule 19 & 24).

Sorumluluk: Komutu argüman listesi olarak çalıştırmak ve sonucu/tutamacı
tipli olarak döndürmek. Kısa ömürlü süreçler `run_capture`/`run_inherit` ile
tamamlanır; uzun ömürlü süreçler `spawn_bytes`/`spawn_text_stream` ile
başlatılır ancak yaşam döngüsü (bekleme, izleme, sonlandırma) çağıran
modüllerde kalır.

Güvenlik sınırı: Komut yalnızca `Sequence[str]` olarak kabul edilir; string
komut `TypeError` ile reddedilir. `shell=True` hiçbir yolda kullanılmaz.
"""

import subprocess
from typing import IO, List, Mapping, Optional, Sequence, Union


def _validate_command(cmd: Sequence[str]) -> List[str]:
    """
    Komut argümanını `subprocess` çağrılarına uygun listeye çevirir.

    Args:
        cmd: Argüman listesi (veya tuple). String verilmesi kabuk üzerinden
            çalıştırma isteği anlamına geldiğinden reddedilir.

    Returns:
        Kopyalanmış argüman listesi.

    Raises:
        TypeError: `cmd` bir string ise.
    """
    if isinstance(cmd, str):
        raise TypeError(
            "Komut string olarak verilemez; argüman listesi kullanin "
            "(shell üzerinden çalıştırma desteklenmez)."
        )
    return list(cmd)


def run_capture(
    cmd: Sequence[str],
    *,
    timeout: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
    input_text: Optional[str] = None,
) -> subprocess.CompletedProcess[str]:
    """
    Komutu çıktıyı yakalayarak çalıştırır ve metin sonucunu döndürür.

    Yalnızca açıkça verilen seçenekler alt sürece aktarılır; verilmeyenler
    `subprocess.run` varsayılanlarında kalır.

    Args:
        cmd: Çalıştırılacak argüman listesi (ilk öğe çalıştırılabilir yol).
        timeout: Saniye cinsinden zaman aşımı; `None` ise sınır yoktur.
        env: Alt sürece aktarılacak ortam değişkenleri; `None` ise mevcut
            ortam miras alınır. Verilirse kopyalanarak geçirilir.
        input_text: Alt sürecin stdin'ine yazılacak metin.

    Returns:
        Standart çıktı ve hata metinleri yakalanmış tamamlanmış süreç.

    Raises:
        TypeError: `cmd` string ise.
        FileNotFoundError: Çalıştırılabilir bulunamazsa (olduğu gibi yayılır).
        subprocess.TimeoutExpired: Zaman aşımı dolarsa (olduğu gibi yayılır).
    """
    args = _validate_command(cmd)
    kwargs: dict[str, object] = {}
    if timeout is not None:
        kwargs["timeout"] = timeout
    if env is not None:
        kwargs["env"] = dict(env)
    if input_text is not None:
        kwargs["input"] = input_text
    # kwargs yalnızca yukarıda denetlenen anahtarları içerdiği için güvenlidir.
    return subprocess.run(args, capture_output=True, text=True, **kwargs)  # type: ignore[call-overload]


def run_inherit(
    cmd: Sequence[str],
    *,
    timeout: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """
    Komutu standart girdi/çıktıyı miras alarak çalıştırır.

    Etkileşimli akışlar (login) ve çıktısı gerekmeyen tek seferlik vuruşlar
    için kullanılır; alt süreç kullanıcının terminaline doğrudan bağlanır.

    Args:
        cmd: Çalıştırılacak argüman listesi (ilk öğe çalıştırılabilir yol).
        timeout: Saniye cinsinden zaman aşımı; `None` ise sınır yoktur.
        env: Alt sürece aktarılacak ortam değişkenleri; `None` ise mevcut
            ortam miras alınır. Verilirse kopyalanarak geçirilir.

    Returns:
        Alt sürecin çıkış kodu.

    Raises:
        TypeError: `cmd` string ise.
        FileNotFoundError: Çalıştırılabilir bulunamazsa (olduğu gibi yayılır).
        subprocess.TimeoutExpired: Zaman aşımı dolarsa (olduğu gibi yayılır).
    """
    args = _validate_command(cmd)
    kwargs: dict[str, object] = {}
    if timeout is not None:
        kwargs["timeout"] = timeout
    if env is not None:
        kwargs["env"] = dict(env)
    completed = subprocess.run(args, **kwargs)  # type: ignore[call-overload]
    return completed.returncode


def spawn_bytes(
    cmd: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    cwd: Optional[str] = None,
    stdout: Union[int, IO[bytes], IO[str]] = subprocess.PIPE,
    start_new_session: bool = True,
) -> subprocess.Popen[bytes]:
    """
    Uzun ömürlü alt süreci bayt modunda başlatır ve tutamacını döndürür.

    Yaşam döngüsü (bekleme, izleme, sonlandırma) çağıran modüldedir; bu işlev
    yalnızca başlatma biçimini sabitler: stderr stdout'a birleştirilir ve
    süreç yeni oturum altında başlatılır (grup hâlinde sonlandırılabilmesi için).

    Args:
        cmd: Çalıştırılacak argüman listesi (ilk öğe çalıştırılabilir yol).
        env: Alt sürece aktarılacak ortam değişkenleri; `None` ise mevcut
            ortam miras alınır. Verilirse kopyalanarak geçirilir.
        cwd: Alt sürecin çalışma dizini; `None` ise mevcut dizinde kalınır.
        stdout: Standart çıktı hedefi (boru veya açık dosya tutamacı).
        start_new_session: Sürecin yeni oturum altında başlatılıp başlatılmayacağı.

    Returns:
        Çalışan alt sürecin bayt modundaki tutamacı.

    Raises:
        TypeError: `cmd` string ise.
        FileNotFoundError: Çalıştırılabilir bulunamazsa (olduğu gibi yayılır).
    """
    args = _validate_command(cmd)
    kwargs: dict[str, object] = {
        "stderr": subprocess.STDOUT,
        "start_new_session": start_new_session,
    }
    if env is not None:
        kwargs["env"] = dict(env)
    if cwd is not None:
        kwargs["cwd"] = cwd
    # kwargs yalnızca yukarıda denetlenen anahtarları içerdiği için güvenlidir.
    return subprocess.Popen(args, stdout=stdout, **kwargs)  # type: ignore[call-overload]


def spawn_text_stream(
    cmd: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    cwd: Optional[str] = None,
    start_new_session: bool = True,
) -> subprocess.Popen[str]:
    """
    Uzun ömürlü alt süreci satır satır metin akışıyla başlatır.

    İndirme ilerlemesi gibi canlı çıktı okunan süreçler içindir: stdout boru
    olarak açılır, stderr stdout'a birleştirilir, satır tamponlaması ve
    evrensel yeni satır çevirisi etkindir. Yaşam döngüsü çağıran modüldedir.

    Args:
        cmd: Çalıştırılacak argüman listesi (ilk öğe çalıştırılabilir yol).
        env: Alt sürece aktarılacak ortam değişkenleri; `None` ise mevcut
            ortam miras alınır. Verilirse kopyalanarak geçirilir.
        cwd: Alt sürecin çalışma dizini; `None` ise mevcut dizinde kalınır.
        start_new_session: Sürecin yeni oturum altında başlatılıp başlatılmayacağı.

    Returns:
        Çalışan alt sürecin metin modundaki tutamacı.

    Raises:
        TypeError: `cmd` string ise.
        FileNotFoundError: Çalıştırılabilir bulunamazsa (olduğu gibi yayılır).
    """
    args = _validate_command(cmd)
    kwargs: dict[str, object] = {"start_new_session": start_new_session}
    if env is not None:
        kwargs["env"] = dict(env)
    if cwd is not None:
        kwargs["cwd"] = cwd
    # kwargs yalnızca yukarıda denetlenen anahtarları içerdiği için güvenlidir.
    return subprocess.Popen(  # type: ignore[call-overload]
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        universal_newlines=True,
        **kwargs,
    )
