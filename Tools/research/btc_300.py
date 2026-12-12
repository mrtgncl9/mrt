"""Istek (12 Aralik 2026): "Gunluk kazanc en az BTC'de 300 dolar olmali".
Surum 9 (BTC Hedef Avcisi: gunde tek islem, stopta kasa gider, TP tam hedefte) hedef +300 $, kasa 200 $ ve 140 $.
BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil, spread %0.0136, stop %0.5 (surum 9 varsayilani), 3 saat bekle.
Teori (adil oyun): +300 sansi ~ (kasa - 3) / (kasa - 3 + 300)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import one

if __name__ == '__main__':
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    for E in (200.0, 140.0):
        for tg in (200.0, 300.0, 400.0):
            R = [(di, x) for di in range(len(A.days)) if (x := one(di, 0.005, 0.000136, tg, E=E)) is not None]
            g = np.array([x[0] for _, x in R]); di = np.array([d for d, _ in R]); dc = A.dec[di]
            print(f"kasa {E:3.0f} $ hedef +{tg:3.0f} | hedefe ulasan gun %{100 * (g[~dc] >= tg - 1).mean():4.1f} (teori %{100 * (E - 3) / (E - 3 + tg):4.1f}) | "
                  f"kasa giden gun %{100 * (g[~dc] <= -(E - 10)).mean():4.1f} | ortalama gun {g[~dc].mean():+6.1f} $ | "
                  f"1-10 Ara {g[dc].sum():+5.0f} $ ({int((g[dc] >= tg - 1).sum())}/{dc.sum()} gun hedef) | {len(g)} gun", flush=True)

# Plan: her sabah 200 $ (kayipta yeniden yatir, kazancta cek): yillik, en uzun kayip serisi, en buyuk nakit dususu
if __name__ == '__main__':
    for E, tg in ((200.0, 300.0), (200.0, 200.0)):
        R = [(di, x) for di in range(len(A.days)) if (x := one(di, 0.005, 0.000136, tg, E=E)) is not None]
        g = pd.Series([x[0] for _, x in R], index=[A.days[d] for d, _ in R])
        yr = ' '.join(f"{y}: {g[g.index.year == y].mean():+5.1f} $/gun %{100 * (g[g.index.year == y] >= tg - 1).mean():.0f}" for y in range(2022, 2027))
        cum = g.cumsum(); dd = (cum.cummax() - cum).max()
        lose = (g < 0).astype(int); streak = (lose.groupby((lose == 0).cumsum()).cumsum()).max()
        print(f"kasa {E:.0f} hedef +{tg:.0f}: {yr} | en uzun kayip serisi {streak} gun | en buyuk nakit dususu {dd:,.0f} $ | toplam {g.sum():+,.0f} $", flush=True)
