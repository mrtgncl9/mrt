"""Mod A (tek alis + tek satis, stop yok, TP ile kapat) - 2022-2026 her ay basindan baslat, 30 ve 90 gun sonra VARLIK."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load
from tponly import sim
df = load('1min'); COST = 0.00013; B0 = 124.82
starts = pd.date_range('2022-01-01', '2026-08-01', freq='MS')
for step, maxpos, name in [(0.0, 1, 'A tek alis + tek satis'), (1000.0, 50, 'B grid adim 1000$')]:
    for tp in [300.0, 1000.0, 3000.0]:
        r30, r90, dead, closed, balg = [], [], 0, [], []
        for st in starts:
            d = df[(df.index >= st) & (df.index < st + pd.Timedelta(days=90))]
            bal, eq, minEq, cl, dd, mo, eqs = sim(d.h.values, d.l.values, d.c.values, tp, step, maxpos, COST, B0, 0.01)
            i30 = min(len(eqs) - 1, 30 * 1440)
            if dd >= 0:
                dead += 1; r90.append(0.0); r30.append(0.0 if dd <= i30 else eqs[i30])
            else:
                r90.append(eq); r30.append(eqs[i30])
            closed.append(cl); balg.append(bal - B0)
        r30, r90 = np.array(r30), np.array(r90)
        print(f'{name:24s} TP {tp:5.0f}$ ({tp*0.01:4.1f}$/islem) | {len(starts)} baslangic | 90 gunde kapanan islem ort {np.mean(closed):4.0f} (hepsi karli), '
              f'bakiye artisi ort {np.mean(balg):+5.0f}$ | VARLIK 30.gun medyan {np.median(r30):4.0f}$, 90.gun medyan {np.median(r90):4.0f}$, '
              f'90 gunde baslangictan yukarida %{np.mean(r90 > B0)*100:.0f}, %50+ kayip %{np.mean(r90 < B0/2)*100:.0f}, BATTI %{dead/len(starts)*100:.0f}')
