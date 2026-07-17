import os
import shutil
import glob

from esgo.core import logger
from esgo.core.config import CONFIG_DIR, load_config, save_config
from esgo.core.library import GAMES_FILE
from esgo.core.tool_manager import USER_BIN_DIR as TOOLS_DIR
from esgo.core.stats import get_stats_file
from esgo.core.presets_manager import get_presets_file


def _size_label(path: str) -> str:
    try:
        total = 0
        if os.path.isfile(path):
            total = os.path.getsize(path)
        elif os.path.isdir(path):
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    try:
                        total += os.path.getsize(fp)
                    except OSError:
                        pass
        if total < 1024:
            return f"{total} B"
        elif total < 1024**2:
            return f"{total/1024:.1f} KB"
        else:
            return f"{total/1024**2:.1f} MB"
    except OSError:
        return "?"


def _collect_targets(include_games: bool = False) -> dict:
    targets = {}

    config = load_config()

    esgo_config_dir = CONFIG_DIR
    if os.path.isdir(esgo_config_dir):
        targets["ESGO ayar/yapilandirma dizini"] = esgo_config_dir

    tools = TOOLS_DIR
    if os.path.isdir(tools):
        targets["Indirilen araclar (legendary, nile vb.)"] = tools

    log_dirs = set()
    if config.download_path:
        lp = os.path.join(config.download_path, ".logs")
        if os.path.isdir(lp):
            log_dirs.add(lp)
    base_log = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".logs")
    if os.path.isdir(base_log):
        log_dirs.add(os.path.abspath(base_log))
    fallback_log = os.path.join(os.path.expanduser("~/.config/esgo"), "logs")
    if os.path.isdir(fallback_log):
        log_dirs.add(os.path.abspath(fallback_log))
    for ld in sorted(log_dirs):
        targets[f"Log klasoru ({os.path.basename(ld)})"] = ld

    shortcuts = glob.glob(os.path.expanduser("~/.local/share/applications/esgo_*.desktop"))
    if shortcuts:
        targets["Masaustu kisayollari"] = os.path.commonpath(shortcuts) if len(shortcuts) > 1 else shortcuts[0]
        targets["_shortcuts_list"] = shortcuts

    if include_games:
        if config.download_path and os.path.isdir(config.download_path):
            targets["Oyun indirme klasoru"] = config.download_path
        if config.prefix_path and os.path.isdir(config.prefix_path):
            targets["Oyun prefix klasoru"] = config.prefix_path

    return targets


def _delete_item(label: str, path: str, dry_run: bool = False) -> bool:
    if not os.path.exists(path):
        return False
    if dry_run:
        return True
    try:
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path)
        elif os.path.isdir(path):
            shutil.rmtree(path)
        logger.info(f"Silindi: {label} ({path})")
        return True
    except OSError as e:
        logger.error(f"Silinemedi: {label} ({path}): {e}")
        print(f"[HATA] Silinemedi: {label}\n  {e}")
        return False


def run_dead(force: bool = False, include_games: bool = False):
    logger.warning("ESGO temizlik (dead) baslatildi.")

    print("\n" + "="*60)
    print("  !!  ESGO TAMAMEN TEMIZLENECEK  !!")
    print("="*60)
    print()
    print("Asagidakiler silinecek:")

    targets = _collect_targets(include_games=include_games)
    items = [(k, v) for k, v in targets.items() if not k.startswith("_")]
    for label, path in items:
        print(f"  {_size_label(path):>8}  {label}")
        print(f"              {path}")

    extra = targets.get("_shortcuts_list", [])
    if extra:
        print(f"              ({len(extra)} dosya)")

    if not items:
        print("  (Temizlenecek bir sey bulunamadi.)")
        print()
        return

    print()
    if not force:
        ans = input("Tum ESGO verileri silinsin mi? (e/H): ").strip().lower()
        if ans != "e":
            print("[IPTAL] Temizlik iptal edildi.")
            return

    print("\nTemizleniyor...")
    for label, path in items:
        if isinstance(path, str):
            _delete_item(label, path)
    for sp in extra:
        try:
            os.remove(sp)
        except OSError:
            pass

    print("\n[BAŞARILI] ESGO verileri temizlendi.")
    print("  Yeniden baslamak icin: python3 esgo_cli.py")
    logger.info("ESGO temizlik tamamlandi.")
