#!/usr/bin/env python3
# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

import sys
import os
import shutil
import time
import argparse
from pathlib import Path
from typing import Optional, List, Dict, TYPE_CHECKING

from esgo.core import logger
from esgo.core.config import EsgoConfig, load_config
from esgo.core.library import load_games

if TYPE_CHECKING:
    from esgo.core.download_manager import DownloadTask

def handle_platform_cli(platform_name: str, plat_instance: object, args: argparse.Namespace) -> None:
    """
    Belirtilen oyun platformu için (Epic, GOG vb.) CLI işlemlerini yönetir.

    Bu fonksiyon, gelen argümanlara göre giriş yapma (login), çıkış yapma (logout),
    oyunları listeleme veya kurulu oyunları içe aktarma işlemlerini ilgili platform
    sınıfına devreder.

    Args:
        platform_name (str): İşlem yapılan platformun okunaklı adı (örn: "Epic Games").
        plat_instance (object): İşlemleri yürütecek platform sınıfının bir örneği (instance).
        args (argparse.Namespace): Kullanıcının komut satırından girdiği argümanlar.

    Returns:
        None: Fonksiyon bir değer döndürmez, işlemleri gerçekleştirir ve ekrana çıktı verir.
    """
    if args.login:
        plat_instance.login()
    elif args.logout:
        plat_instance.logout()
    elif args.list:
        games = plat_instance.get_games()
        if not games:
            print("[BİLGİ] Kütüphane boş veya giriş yapılmamış.")
        else:
            print(f"\n--- {platform_name} Kütüphanesi ({len(games)} Oyun) ---")
            for i, g in enumerate(games):
                print(f"{i+1}) {g.get('title')} ({g.get('app_name')})")
    elif hasattr(args, 'import_games') and args.import_games:
        games = load_games()
        if platform_name == "Epic Games":
            from esgo.cli.installed_games import import_epic_games
            import_epic_games(games)
        elif platform_name == "GOG":
            from esgo.cli.installed_games import import_gog_games
            import_gog_games(games)
        elif platform_name == "Steam":
            from esgo.cli.installed_games import import_steam_games
            import_steam_games(games)
        else:
            print(f"[UYARI] {platform_name} için içe aktarma desteği henüz yok.")
    else:
        msg = "[UYARI] Lütfen bir işlem seçin: --login, --logout, --list"
        if hasattr(args, 'import_games'):
            msg += ", --import"
        print(msg)

def _match_kill_targets(active: List[Dict[str, object]], query: Optional[str]) -> List[Dict[str, object]]:
    """
    Aktif oyun kayıtları arasından kill hedeflerini seçer.

    Sorgu verilmezse veya "all" ise tüm kayıtlar döner; aksi halde oyun
    adı (kısmi, harf duyarsız) veya PID dosyası yoluyla eşleşenler seçilir.
    Eksik alanlı bozuk kayıtlar çökmeden atlanır.

    Args:
        active (List[Dict[str, object]]): Aktif oyun meta veri sözlükleri.
        query (Optional[str]): Kullanıcının hedef sorgusu (None olabilir).

    Returns:
        List[Dict[str, object]]: Eşleşen hedef kayıtlar.
    """
    if query in (None, "all"):
        return list(active)
    q = query.lower()
    targets: List[Dict[str, object]] = []
    for g in active:
        name = str(g.get("name") or "")
        pid_file = str(g.get("pid_file") or "")
        if q in name.lower() or (pid_file and q in pid_file.lower()):
            targets.append(g)
    return targets

def _wait_download_task(task: "DownloadTask") -> None:
    """
    Doğrulama görevini bitene kadar ön planda izler; Ctrl-C durdurur.

    Tek seferlik CLI çağrılarında süreç çıkarsa çocuk boru kapanmasından
    öldüğü için (SIGPIPE) bekleme zorunludur.

    Args:
        task (DownloadTask): İzlenecek indirme/doğrulama görevi.

    Returns:
        None
    """
    try:
        while task.status in ("Başlatılıyor", "İndiriliyor", "Duraklatıldı"):
            print(f"\r[{task.status}] {task.progress} | {task.speed} | {task.eta}      ", end="", flush=True)
            time.sleep(2.0)
    except KeyboardInterrupt:
        print()
        task.stop()
        print("[İPTAL] Doğrulama durduruldu.")
        return
    print()
    if task.status == "Tamamlandı":
        print("[BAŞARILI] Doğrulama tamamlandı.")
    else:
        print(f"[{task.status}] {task.progress} {task.eta}")

def _cmd_help(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """
    `help` komutunu işler: alt komut yardımı veya konu rehberi gösterir, sonra çıkar.

    Args:
        args: Ayrıştırılmış argümanlar (`subcommand` alanı kullanılır).
        parser: Alt ayrıştırıcılara erişmek için ana ayrıştırıcı.
    """
    if args.subcommand:
        sub = parser._subparsers._group_actions[0].choices.get(args.subcommand)
        if sub:
            sub.print_help()
        else:
            from esgo.core.help_topics import get_topic, list_topics

            from esgo.core.i18n import get_language

            text = get_topic(args.subcommand, get_language())
            if text:
                print(text)
            else:
                print(f"[HATA] Bilinmeyen komut/konu: {args.subcommand}")
                print("Konular: " + ", ".join(list_topics()))
        sys.exit(0)
    parser.print_help()
    sys.exit(0)


def _cmd_run(args: argparse.Namespace, config: EsgoConfig) -> None:
    """
    `run` komutunu işler: sorguyu kütüphanede bulup oyunu başlatır.

    Args:
        args: Ayrıştırılmış argümanlar (`query`, `exe`, `log`, `prefixclear`, `dry_run`).
        config: Global ESGO yapılandırması (başlatıcıya devredilir).
    """
    games = load_games()
    target = None

    query_clean = args.query.strip()
    if not query_clean:
        print("[HATA] Boş sorgu girdiniz.")
        sys.exit(1)

    if query_clean.isdigit():
        idx = int(query_clean) - 1
        if 0 <= idx < len(games):
            target = games[idx]
    else:
        query = query_clean.lower()
        for game in games:
            if query in game.name.lower():
                target = game
                break

    if target:
        is_patch = False
        if args.exe:
            target.exe_path = args.exe
            is_patch = True
        from esgo.runners.executor import launch_game
        launch_game(target, config, use_logging=args.log, clear_prefix=args.prefixclear, dry_run=args.dry_run, is_patch=is_patch)
    else:
        print(f"[HATA] Oyun bulunamadı: {args.query}")
        sys.exit(1)


def _cmd_setting(args: argparse.Namespace) -> None:
    """
    `setting` komutunu işler: CLI alanları varsa uygular, yoksa düzenleme menüsü açar.

    Args:
        args: Ayrıştırılmış argümanlar (`index` ve isteğe bağlı güncelleme alanları).
    """
    games = load_games()
    idx = args.index - 1
    if 0 <= idx < len(games):
        game = games[idx]
        # CLI üzerinden gelen argümanlar var mı kontrol et (is not None ile boş stringleri de kabul ediyoruz)
        cli_params = [args.name, args.exe, args.proton, args.prefix, args.args, args.env, args.umu_id, args.steam_cloud, args.steam_proton]
        has_cli_update = any(p is not None for p in cli_params) or args.prefixclear or args.sandbox or args.no_sandbox or args.steam_accept_anti_cheat or args.no_steam_accept_anti_cheat

        if has_cli_update:
            if args.name is not None: game.name = args.name
            if args.exe is not None: game.exe_path = args.exe
            if args.proton is not None: game.custom_wine = args.proton
            if args.prefix is not None: game.custom_prefix = args.prefix
            if args.args is not None: game.arguments = args.args
            if args.env is not None: game.env_vars = args.env
            if args.umu_id is not None: game.umu_id = args.umu_id
            if args.steam_cloud is not None: game.steam_cloud_policy = "" if args.steam_cloud == "ask" else args.steam_cloud
            if args.steam_accept_anti_cheat: game.steam_accept_anti_cheat = True
            if args.no_steam_accept_anti_cheat: game.steam_accept_anti_cheat = False
            if args.steam_proton is not None: game.steam_proton = "" if args.steam_proton == "default" else args.steam_proton
            if args.prefixclear: game.custom_prefix = ""
            if args.sandbox: game.use_sandbox = True
            if args.no_sandbox: game.use_sandbox = False

            print(f"[BAŞARILI] '{game.name}' ayarları güncellendi.")
            from esgo.core.library import save_games
            save_games(games)
        else:
            # Argüman yoksa interaktif menüyü aç
            from esgo.cli.installed_games import edit_game_ui
            edit_game_ui(game)
            from esgo.core.library import save_games
            save_games(games)
    else:
        print(f"[HATA] Geçersiz oyun numarası: {args.index}")


def _cmd_uninstall(args: argparse.Namespace) -> None:
    """
    `uninstall` komutunu işler: oyunu kütüphaneden ve isteğe bağlı diskten kaldırır.

    Args:
        args: Ayrıştırılmış argümanlar (`index`, `force`, `delete_files`).
    """
    games = load_games()
    idx = args.index - 1
    if 0 <= idx < len(games):
        from esgo.cli.installed_games import uninstall_game
        uninstall_game(games, idx, force=args.force, delete_files=args.delete_files)
    else:
        print(f"[HATA] Geçersiz oyun numarası: {args.index}")


def _cmd_verify(args: argparse.Namespace) -> None:
    """
    `verify` komutunu işler: Epic oyununda bütünlük doğrulamasını ön planda izler.

    Args:
        args: Ayrıştırılmış argümanlar (`index`).
    """
    games = load_games()
    idx = args.index - 1
    if 0 <= idx < len(games):
        game = games[idx]
        if game.source == "epic" and game.platform_id:
            from esgo.platforms.epic import EpicPlatform
            task = EpicPlatform().verify_game(game.platform_id)
            if task is not None:
                _wait_download_task(task)
        else:
            print("[HATA] Şu anda sadece Epic Games (Legendary) oyunları doğrulanabilir.")
    else:
        print(f"[HATA] Geçersiz oyun numarası: {args.index}")


def _cmd_list() -> None:
    """
    `list` komutunu işler: kütüphanedeki tüm oyunları numaralarıyla basar.
    """
    games = load_games()
    print(f"\n--- ESGO Oyun Kütüphanesi ({len(games)} Oyun) ---")
    for i, game in enumerate(games):
        print(f"{i+1}) {game.name} [{game.source.upper()}]")


def _cmd_add() -> None:
    """
    `add` komutunu işler: yeni oyun ekleme sihirbazını açar.
    """
    from esgo.cli.installed_games import menu_add_game_manual
    games = load_games()
    menu_add_game_manual(games)


def _cmd_kill(args: argparse.Namespace) -> None:
    """
    `kill` komutunu işler: ESGO ile başlayan oyunları listeler veya sonlandırır.

    Args:
        args: Ayrıştırılmış argümanlar (`target`, `kill_list`, `force`).
    """
    from esgo.core.game_tracker import list_active_games, kill_game_by_pid_file
    active = list_active_games()

    if args.kill_list or (not args.target and not active):
        if not active:
            print("[BİLGİ] ESGO tarafından başlatılmış aktif oyun bulunamadı.")
        else:
            print(f"\n--- ESGO Aktif Oyunlar ({len(active)}) ---")
            for g in active:
                orphan_tag = "[YETİM] " if g.get("orphan") else ""
                alive_tag = "[ÇALIŞIYOR]" if g.get("alive") else "[KAPANDI]"
                print(f"  {orphan_tag}{g.get('name', '?')} {alive_tag}")
                print(f"       PID dosyası: {g.get('pid_file', '?')}")
        sys.exit(0)

    if not active:
        print("[BİLGİ] Sonlandırılacak aktif oyun bulunamadı.")
        sys.exit(0)

    targets = _match_kill_targets(active, args.target)

    if not targets:
        print(f"[HATA] '{args.target}' ile eşleşen oyun bulunamadı.")
        sys.exit(1)

    for g in targets:
        name = str(g.get("name") or "?")
        pid_file = str(g.get("pid_file") or "")
        if not pid_file:
            print(f"[UYARI] '{name}' için PID dosyası yok, atlandı.")
            continue
        if not args.force:
            ans = input(f"'{name}' sonlandırılsın mı? (e/H): ").strip().lower()
            if ans != 'e':
                print(f"[İPTAL] '{name}' atlandı.")
                continue
        killed = kill_game_by_pid_file(pid_file)
        print(f"[SONLANDIRILDI] '{name}' — {killed} süreç öldürüldü.")


def _cmd_menu(args: argparse.Namespace) -> None:
    """
    `menu` komutunu işler: bir oyunun aksiyon menüsünü doğrudan açar.

    Args:
        args: Ayrıştırılmış argümanlar (`index`).
    """
    games = load_games()
    games.sort(key=lambda x: x.name.lower())
    idx = args.index - 1
    if 0 <= idx < len(games):
        from esgo.cli.installed_games import _game_actions_menu
        _game_actions_menu(games, idx)
        from esgo.core.library import save_games
        save_games(games)
    else:
        print(f"[HATA] Geçersiz oyun numarası: {args.index}. Toplam {len(games)} oyun var.")
        sys.exit(1)


def _cmd_update_tools(args: argparse.Namespace) -> None:
    """
    `update-tools` komutunu işler: platform araçlarını indirir/günceller.

    Args:
        args: Ayrıştırılmış argümanlar (`name`; boşsa tümü güncellenir).
    """
    from esgo.core.tool_downloader import download_tool
    print("\n=== ESGO Araç Güncelleme Merkezi ===")
    if args.name:
        download_tool(args.name)
    else:
        tools = ["legendary", "nile", "butler", "gogdl", "soda", "proton", "vapor", "steamhost"]
        for t in tools:
            download_tool(t)
    print("\n[TAMAMLANDI] Araçlar kontrol edildi ve güncellendi.")


def _build_parser() -> argparse.ArgumentParser:
    """
    Tüm alt komutlarıyla birlikte CLI ayrıştırıcısını kurar.

    Returns:
        Yapılandırılmış `argparse.ArgumentParser` örneği.
    """
    parser = argparse.ArgumentParser(
        description="ESGO Launcher CLI - Oyunlarınızı terminalden yönetin.",
        epilog="Örnekler:\n  python esgo_cli.py run 1\n  python esgo_cli.py setting 1\n  python esgo_cli.py list\n  python esgo_cli.py doctor",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subparsers = parser.add_subparsers(dest="command", help="Kullanılabilir Komutlar")

    # Run komutu
    run_parser = subparsers.add_parser("run", help="Belirtilen oyunu başlatır (ID veya İsim)")
    run_parser.add_argument("query", help="Oyun numarası (list çıktısındaki) veya oyunun tam/kısmi ismi")
    run_parser.add_argument("--log", action="store_true", help="Oyunun çıktısını log dosyasına kaydeder")
    run_parser.add_argument("--prefixclear", action="store_true", help="Oyunun prefix dizinini temizler ve yeniden oluşturur")
    run_parser.add_argument("--exe", help="Oyunun kendi EXE'si yerine başka bir EXE çalıştırır (Yama vb. için)")
    run_parser.add_argument("--dry-run", action="store_true", help="Oyunu başlatmadan kullanılacak komut ve ortamı gösterir")

    # Settings komutu (oyun bazlı)
    set_parser = subparsers.add_parser("setting", help="Bir oyunun ayarlarını düzenler")
    set_parser.add_argument("index", type=int, help="Düzenlenecek oyunun numarası (list çıktısındaki)")
    set_parser.add_argument("--name", help="Oyunun adını değiştirir")
    set_parser.add_argument("--exe", help="Oyunun EXE dosya yolunu değiştirir")
    set_parser.add_argument("--proton", help="Özel Proton/Wine yolunu değiştirir")
    set_parser.add_argument("--prefix", help="Özel Prefix (Wine ortamı) yolunu değiştirir")
    set_parser.add_argument("--args", help="Başlatma parametrelerini değiştirir")
    set_parser.add_argument("--env", help="Çevre değişkenlerini değiştirir (Örn: 'DXVK_HUD=1')")
    set_parser.add_argument("--umu-id", help="ProtonFixes için UMU Veritabanı ID'sini değiştirir")
    set_parser.add_argument("--steam-cloud", choices=["keep-local", "keep-cloud", "no-cloud", "ask"], help="Steam Cloud çakışma politikası (ask=genel ayara bırakır)")
    set_parser.add_argument("--steam-accept-anti-cheat", action="store_true", help="Anti-cheat'li Steam oyununu headless host ile başlatmayı kabul eder")
    set_parser.add_argument("--no-steam-accept-anti-cheat", action="store_true", help="Anti-cheat kabulünü kaldırır")
    set_parser.add_argument("--steam-proton", help="Steam oyunu için Proton build adı (örn. Proton-GE; default=vapor varsayılanı)")
    set_parser.add_argument("--sandbox", action="store_true", help="Oyunu korumalı alanda (Firejail) başlatmayı aktif eder")
    set_parser.add_argument("--no-sandbox", action="store_true", help="Oyunun korumalı alan (Firejail) ayarını devre dışı bırakır")
    set_parser.add_argument("--prefixclear", action="store_true", help="Özel prefix yolunu temizler")
    
    # Settings komutu (genel ayarlar)
    subparsers.add_parser("settings", help="ESGO genel ayarlarını açar")

    # Uninstall komutu
    un_parser = subparsers.add_parser("uninstall", help="Bir oyunu kütüphaneden ve diskten kaldırır")
    un_parser.add_argument("index", type=int, help="Kaldırılacak oyunun numarası (list çıktısındaki)")
    un_parser.add_argument("--force", action="store_true", help="Kütüphane ve Prefix'i onay sormadan siler")
    un_parser.add_argument("--delete-files", action="store_true", help="Oyunun asıl dosyalarını (exe klasörü) diskten siler")

    # Verify komutu
    vf_parser = subparsers.add_parser("verify", help="Bir oyunun dosya bütünlüğünü doğrular (Şimdilik sadece Epic)")
    vf_parser.add_argument("index", type=int, help="Doğrulanacak oyunun numarası (list çıktısındaki)")

    # List komutu
    subparsers.add_parser("list", help="Kütüphanedeki tüm oyunları numaralarıyla listeler")

    # Add komutu
    subparsers.add_parser("add", help="Yeni bir oyunu manuel olarak eklemek için sihirbazı başlatır")

    # Doctor komutu
    subparsers.add_parser("doctor", help="Kurulum, araçlar ve yollar için sağlık kontrolü yapar")

    # Kill komutu
    kill_parser = subparsers.add_parser("kill", help="ESGO tarafından başlatılan oyunları listele/sonlandır")
    kill_parser.add_argument("target", nargs="?", help="Sonlandırılacak oyunun adı (kısmi), PID numarası veya 'all'")
    kill_parser.add_argument("--list", "-l", action="store_true", dest="kill_list", help="Aktif/yetim oyunları listele")
    kill_parser.add_argument("--force", "-f", action="store_true", help="Onay sormadan sonlandır")

    # Downloads komutu
    subparsers.add_parser("downloads", help="İndirme yöneticisi menüsünü açar")

    # Logs komutu
    subparsers.add_parser("logs", help="Log görüntüleme menüsünü açar")

    # Update Tools komutu
    up_parser = subparsers.add_parser("update-tools", aliases=["update-package"], help="Gerekli araçları (legendary, nile vb.) indirir ve günceller")
    up_parser.add_argument("name", nargs="?", help="Güncellenecek aracın adı (boş bırakılırsa hepsi güncellenir)")

    # Epic komutu
    epic_parser = subparsers.add_parser("epic", help="Epic Games (Legendary) işlemlerini yönetir")
    epic_parser.add_argument("--login", action="store_true", help="Epic Games hesabına giriş yapar")
    epic_parser.add_argument("--logout", action="store_true", help="Epic Games hesabından çıkış yapar")
    epic_parser.add_argument("--list", action="store_true", help="Kütüphanedeki tüm oyunları listeler")
    epic_parser.add_argument("--import", dest="import_games", action="store_true", help="Kurulu olan Epic oyunlarını ESGO'ya aktarır")

    # GOG komutu
    gog_parser = subparsers.add_parser("gog", help="GOG (gogdl) işlemlerini yönetir")
    gog_parser.add_argument("--login", action="store_true", help="GOG hesabına giriş yapar")
    gog_parser.add_argument("--logout", action="store_true", help="GOG hesabından çıkış yapar")
    gog_parser.add_argument("--list", action="store_true", help="Kütüphanedeki oyunları listeler")
    gog_parser.add_argument("--import", dest="import_games", action="store_true", help="Kurulu olan GOG oyunlarını ESGO'ya aktarır")

    # Amazon komutu
    amazon_parser = subparsers.add_parser("amazon", aliases=["nile"], help="Amazon Games (Nile) işlemlerini yönetir")
    amazon_parser.add_argument("--login", action="store_true", help="Amazon hesabına giriş yapar")
    amazon_parser.add_argument("--logout", action="store_true", help="Amazon hesabından çıkış yapar")
    amazon_parser.add_argument("--list", action="store_true", help="Kütüphanedeki oyunları listeler")

    # Itch komutu
    itch_parser = subparsers.add_parser("itch", help="Itch.io (Butler) işlemlerini yönetir")
    itch_parser.add_argument("--login", action="store_true", help="Itch.io hesabına giriş yapar")
    itch_parser.add_argument("--logout", action="store_true", help="Itch.io hesabından çıkış yapar")
    itch_parser.add_argument("--list", action="store_true", help="Kütüphanedeki oyunları listeler")

    # Steam komutu
    steam_parser = subparsers.add_parser("steam", help="Steam (Vapor) işlemlerini yönetir")
    steam_parser.add_argument("--login", action="store_true", help="Steam hesabına giriş yapar")
    steam_parser.add_argument("--logout", action="store_true", help="Steam hesabından çıkış yapar")
    steam_parser.add_argument("--list", action="store_true", help="Kütüphanedeki oyunları listeler")
    steam_parser.add_argument("--import", dest="import_games", action="store_true", help="Kurulu olan Steam oyunlarını ESGO'ya aktarır")

    # Menu komutu
    menu_parser = subparsers.add_parser("menu", help="Bir oyunun aksiyon menüsünü doğrudan açar")
    menu_parser.add_argument("index", type=int, help="Oyunun numarası (list çıktısındaki)")

    # Help komutu (manuel)
    help_parser = subparsers.add_parser("help", help="Bu yardım mesajını gösterir veya bir komut hakkında detaylı bilgi verir")
    help_parser.add_argument("subcommand", nargs="?", help="Yardım alınacak alt komut (örn: run, setting, uninstall)")

    # Dead komutu (temizlik)
    dead_parser = subparsers.add_parser("dead", help="ESGO'nun tüm verilerini (ayarlar, araçlar, kütüphane) siler")
    dead_parser.add_argument("--force", "-f", action="store_true", help="Onay sormadan temizle")
    dead_parser.add_argument("--include-games", action="store_true", help="Oyun indirme ve prefix klasörlerini de sil")

    return parser


def main() -> None:
    """
    ESGO Launcher komut satırı arayüzünün (CLI) ana giriş noktasıdır.

    Bu fonksiyon, argparse kullanarak terminal üzerinden girilen tüm komutları (run, setting, list, vb.)
    ayrıştırır ve ilgili modüllere yönlendirir. Hiçbir argüman verilmezse etkileşimli ana menüyü başlatır.

    Args:
        None

    Returns:
        None: Fonksiyon bir değer döndürmez, gerekirse doğrudan işletim sistemine çıkış yapar (sys.exit).
    """
    config = load_config() # i18n ve genel ayarları yükle
    parser = _build_parser()
    args = parser.parse_args()

    if args.command == "help":
        _cmd_help(args, parser)

    if args.command == "run":
        _cmd_run(args, config)

    elif args.command == "setting":
        _cmd_setting(args)

    elif args.command == "uninstall":
        _cmd_uninstall(args)

    elif args.command == "verify":
        _cmd_verify(args)

    elif args.command == "list":
        _cmd_list()

    elif args.command == "add":
        _cmd_add()

    elif args.command == "doctor":
        from esgo.cli.doctor import run_doctor
        run_doctor()

    elif args.command == "kill":
        _cmd_kill(args)

    elif args.command == "downloads":
        from esgo.cli.downloads import menu_downloads
        menu_downloads()

    elif args.command == "logs":
        from esgo.cli.logs_menu import menu_logs
        menu_logs()

    elif args.command == "epic":
        from esgo.platforms.epic import EpicPlatform
        handle_platform_cli("Epic Games", EpicPlatform(), args)

    elif args.command == "gog":
        from esgo.platforms.gog import GogPlatform
        handle_platform_cli("GOG", GogPlatform(), args)

    elif args.command in ["amazon", "nile"]:
        from esgo.platforms.nile import NilePlatform
        handle_platform_cli("Amazon Games", NilePlatform(), args)

    elif args.command == "itch":
        from esgo.platforms.itch import ItchPlatform
        handle_platform_cli("Itch.io", ItchPlatform(), args)

    elif args.command == "steam":
        from esgo.platforms.steam import SteamPlatform
        handle_platform_cli("Steam", SteamPlatform(), args)

    elif args.command == "settings":
        from esgo.cli.settings import menu_settings
        menu_settings()

    elif args.command == "dead":
        from esgo.cli.dead import run_dead
        run_dead(force=args.force, include_games=args.include_games)

    elif args.command == "menu":
        _cmd_menu(args)

    elif args.command in ["update-tools", "update-package", "setup-tools"]:
        _cmd_update_tools(args)

    else:
        # Argüman yoksa klasik menüyü başlat
        logger.info("ESGO Launcher menü modu başlatıldı.")
        try:
            from esgo.cli.main_menu import show_main_menu
            show_main_menu()
        except KeyboardInterrupt:
            print("\nÇıkış yapılıyor...")
            logger.info("Kullanici tarafindan (Ctrl+C) kapatildi.")
            sys.exit(0)
    
    logger.info("ESGO Launcher kapatildi.")

if __name__ == "__main__":
    main()
