# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Terminal ve Komut Satırı Kullanıcı Girişi Yardımcı Modülü.

Kullanıcıdan Enter tuşuna basılmasına gerek kalmadan tek karakter okuma (`get_single_char`)
veya 'q' ile anında iptal edilebilen sayısal giriş alma (`get_number_or_q`) işlevlerini sağlar.
"""

import select
import sys
from typing import List

from esgo.core import logger


def _drain_available_bytes(max_chars: int = 32) -> None:
    """
    stdin üzerinde bekleyen artçı baytları (yapıştırma/tekerlek dizisi) yutar.

    Bloklamaz; veri yoksa hemen döner. Tek tuş menülerde artçı baytlar
    sahte seçim döngüsüne yol açtığı için çağrılır.

    Args:
        max_chars (int, optional): Tek seferde yutulacak üst sınır. Varsayılan: 32.

    Returns:
        None
    """
    for _ in range(max_chars):
        try:
            ready, _, _ = select.select([sys.stdin], [], [], 0.02)
        except (OSError, ValueError):
            return
        if not ready:
            return
        try:
            if sys.stdin.read(1) == "":
                return
        except (OSError, KeyboardInterrupt):
            return


def get_single_char(prompt: str = "") -> str:
    """
    Kullanıcının terminalde tek bir tuşa basmasını bekler ve basılan tuş karakterini döndürür.

    Linux/Unix ortamında raw terminal modunu (`termios` / `tty`) kullanarak Enter beklemeden
    anında karakter okur. `Ctrl+C` basıldığında `KeyboardInterrupt` fırlatır.
    ESC ile başlayan kontrol dizileri (ok tuşu, fare/tekerlek raporu) yutulup
    seçim sayılmaz; yapıştırma patlamalarında ilk karakter korunur, artçılar atılır.

    Args:
        prompt (str, optional): Ekrana yazdırılacak yönlendirme metni.

    Returns:
        str: Basılan tek karakter.
    """
    if prompt:
        print(prompt, end="", flush=True)

    ch: str = ""
    try:
        import termios
        import tty
    except ImportError:
        ch = sys.stdin.read(1)
        print(ch)
        return ch
    try:
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch == "\x03":  # Ctrl+C
                    raise KeyboardInterrupt
                if ch == "\x1b":  # ESC dizisi: yut, gerçek tuşu bekle
                    _drain_available_bytes()
                    continue
                _drain_available_bytes()
                break
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except (AttributeError, OSError, ValueError, termios.error) as e:
        logger.debug(f"Raw terminal modu kullanilamadi ({e}), fallback deneniyor.")
        try:
            import msvcrt  # type: ignore[import-not-found]

            ch = msvcrt.getch().decode("utf-8", "ignore")
            if ch == "\x03":
                raise KeyboardInterrupt
        except ImportError:
            ch = sys.stdin.read(1)

    if ch in ("\r", "\n"):
        print()
    else:
        print(ch)

    return ch


def get_number_or_q(prompt: str = "") -> str:
    """
    Kullanıcıdan sayı girişi toplar (Enter ile onaylanır), ancak ilk karakter 'q' ise anında döner.

    ESC ile başlayan kontrol dizileri (ok tuşu, fare/tekerlek raporu) tampona
    işlenmeden yutulur.

    Args:
        prompt (str, optional): Ekrana yazdırılacak soru veya yönlendirme metni.

    Returns:
        str: Kullanıcının girdiği metin veya 'q'.
    """
    if prompt:
        print(prompt, end="", flush=True)

    chars: List[str] = []
    try:
        import termios
        import tty
    except ImportError:
        return input().strip().lower()
    try:
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch == "\x03":  # Ctrl+C
                    raise KeyboardInterrupt
                if ch == "\x1b":  # ESC dizisi: yut, sayıya katma
                    _drain_available_bytes()
                    continue
                if not chars and ch.lower() == "q":
                    print(ch)
                    return ch.lower()
                if ch in ("\r", "\n"):
                    print()
                    break
                if ch in ("\x08", "\x7f"):  # Backspace
                    if chars:
                        chars.pop()
                        sys.stdout.write("\b \b")
                        sys.stdout.flush()
                    continue
                if ch.isprintable():
                    chars.append(ch)
                    sys.stdout.write(ch)
                    sys.stdout.flush()
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except (AttributeError, OSError, ValueError, termios.error) as e:
        logger.debug(f"Raw get_number_or_q fallback ({e})")
        return input().strip().lower()

    return "".join(chars)

