from esgo.core.translations import TRANSLATIONS

_current_lang = "tr"
_lang_dict = TRANSLATIONS.get(_current_lang)

def set_language(lang_code: str):
    global _current_lang, _lang_dict
    if lang_code in TRANSLATIONS:
        _current_lang = lang_code
        _lang_dict = TRANSLATIONS[_current_lang]

def get_language():
    return _current_lang

def _t(key: str, default: str = None) -> str:
    """Translate a key to the current language."""
    val = _lang_dict.get(key)
    if val:
        return val
    return default if default is not None else key
