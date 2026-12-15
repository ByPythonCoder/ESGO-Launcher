# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
Uluslararasılaştırma ve Dil Çeviri Modülü (i18n).

ESGO Launcher arayüzündeki metinlerin seçilen dile (Türkçe/İngilizce) göre
çevrilmesini ve aktif dil durumunun yönetilmesini sağlar.
"""

from typing import Optional
from esgo.core.translations import TRANSLATIONS

_current_lang: str = "tr"
_lang_dict: dict[str, str] = TRANSLATIONS.get(_current_lang, {})


def set_language(lang_code: str) -> bool:
    """
    Aktif arayüz dilini ayarlar.

    Args:
        lang_code (str): Dil kodu (örn: 'tr', 'en').

    Returns:
        bool: Dil kodu geçerliyse ve değiştirildiyse True, desteklenmiyorsa False.
    """
    global _current_lang, _lang_dict
    if lang_code in TRANSLATIONS:
        _current_lang = lang_code
        _lang_dict = TRANSLATIONS[_current_lang]
        return True
    return False


def get_language() -> str:
    """
    Aktif arayüz dil kodunu döndürür.

    Returns:
        str: Mevcut dil kodu ('tr' veya 'en').
    """
    return _current_lang


def _t(key: str, default: Optional[str] = None) -> str:
    """
    Belirtilen çeviri anahtarının aktif dildeki karşılığını döndürür.

    Anahtar mevcut dilde bulunamazsa, sağlanan varsayılan değeri veya anahtarın kendisini döndürür.

    Args:
        key (str): Çeviri sözlüğündeki anahtar adı.
        default (Optional[str], optional): Anahtar bulunamadığında dönecek alternatif metin.

    Returns:
        str: Çevrilmiş metin veya varsayılan değer.
    """
    val = _lang_dict.get(key)
    if val:
        return val
    return default if default is not None else key

