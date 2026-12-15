# SPDX-License-Identifier: MIT-only
# Copyright (c) 2026 ByPythonCoder / ESGO Launcher. All rights reserved.

"""
İstatistik Sunum Modülü.

Oyun oturum süreleri ve başlatma sayılarını renkli çubuk grafik ve tablo
biçiminde gösterir. Veriler `esgo.core.stats.StatsTracker` üzerinden okunur;
hesaplama ve kalıcılık core katmanındadır, bu modül yalnızca render ve
sıfırlama onay akışından sorumludur.
"""

from esgo.core.stats import StatsTracker
from esgo.core.i18n import _t
from esgo.core.cli_utils import get_single_char

# ANSI Renk Kodları (Terminal UI için)
C_RESET = "\033[0m"
C_TITLE = "\033[1;36m"   # Bold Cyan
C_RANK = "\033[1;33m"    # Bold Yellow
C_GAME = "\033[1;37m"    # Bold White
C_BAR = "\033[32m"       # Green
C_BAR_BG = "\033[90m"    # Dark Gray
C_INFO = "\033[36m"      # Cyan
C_WARN = "\033[1;31m"    # Red

def _format_time(seconds):
    if seconds < 60: return f"{seconds}{_t('time_seconds')}"
    mins = seconds // 60
    hours = mins // 60
    if hours > 0: return f"{hours}{_t('time_hours')} {mins%60}{_t('time_minutes')}"
    return f"{mins}{_t('time_minutes')}"

def draw_bar(current, maximum, length=40):
    if maximum <= 0:
        return f"{C_BAR_BG}{'━'*length}{C_RESET}"
    
    filled_len = int(round(length * current / float(maximum)))
    bar = f"{C_BAR}{'█'*filled_len}{C_BAR_BG}{'━'*(length - filled_len)}{C_RESET}"
    return bar

def menu_stats():
    tracker = StatsTracker()
    while True:
        stats = tracker.get_all()
        print(f"\n{C_TITLE}{_t('stats_title_full')}{C_RESET}")
        print("=" * 70)
        
        if not stats:
            print(f"{C_WARN}{_t('stats_empty')}{C_RESET}")
        else:
            # En çok oynanan oyunu bar (ilerleme çubuğu) çizimi için %100 referans kabul edelim
            max_seconds = max(s['total_seconds'] for s in stats)
            
            for idx, s in enumerate(stats, 1):
                name = s['name'][:40] + "..." if len(s['name']) > 43 else s['name']
                tot_str = _format_time(s['total_seconds'])
                cnt = s['launch_count']
                lp = s['last_played'][:16].replace('T', ' ') if s['last_played'] else _t('stats_unknown')
                
                bar_ui = draw_bar(s['total_seconds'], max_seconds, length=35)
                
                # Sıralama ikonları
                rank_icon = f"{idx}."
                
                print(f"{C_RANK}{rank_icon:<3}{C_GAME} {name}{C_RESET}")
                print(f"    [{bar_ui}] {C_INFO}{tot_str:<10} ({_t('stats_launch_count')}: {cnt}){C_RESET}")
                print(f"    {_t('stats_last_played')}: {lp}\n")
                
        print("-" * 70)
        print(f"1) {_t('stats_reset')}")
        print(f"q) {_t('menu_back')}")
        
        ans = get_single_char(f"\n{_t('choice')}: ").strip().lower()
        if ans == '1':
            confirm = get_single_char(f"{C_WARN}{_t('stats_confirm_reset')}: {C_RESET}").strip().lower()
            if confirm in ('e', 'y'):
                tracker.data = {"games": {}}
                tracker._save()
                print(_t('stats_reset_done'))
        elif ans == 'q':
            break
