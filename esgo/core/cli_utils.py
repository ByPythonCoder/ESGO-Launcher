# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Terminal ve Komut Satırı Kullanıcı Girişi Yardımcı Modülü.

Kullanıcıdan Enter tuşuna basılmasına gerek kalmadan tek karakter okuma (`get_single_char`)
veya 'q' ile anında iptal edilebilen sayısal giriş alma (`get_number_or_q`) işlevlerini sağlar.
"""

import sys
from typing import List

from esgo.core import logger


def get_single_char(prompt: str = "") -> str:
    """
    Kullanıcının terminalde tek bir tuşa basmasını bekler ve basılan tuş karakterini döndürür.

    Linux/Unix ortamında raw terminal modunu (`termios` / `tty`) kullanarak Enter beklemeden
    anında karakter okur. `Ctrl+C` basıldığında `KeyboardInterrupt` fırlatır.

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

        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x03":  # Ctrl+C
                raise KeyboardInterrupt
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except (ImportError, AttributeError, OSError) as e:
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

        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                ch = sys.stdin.read(1)
                if ch == "\x03":  # Ctrl+C
                    raise KeyboardInterrupt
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
    except Exception as e:
        logger.debug(f"Raw get_number_or_q fallback ({e})")
        return input().strip().lower()

    return "".join(chars)

