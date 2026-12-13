"""Durum (13 Aralik 2026): Surum 32 tek islem acti, stop oldu, hesap bitti ("1 islem acti hesabi bitirildi").
Soru: Surum 32'de "Kasa riski %" (InpRiskFrac) 100 yerine daha dusuk olsa ne olur?
Surum 9/32 mantigi, BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil, spread %0.0136, stop %0.5, 3 saat bekle.
1) Tek gun: 200 $ hesap, risk payi %100/50/25/10, hedef +300/+100/+50: hedef gunu %, kayip gunu %, ortalama gun.
2) 30 gun bilesik (para cekmeden): her 30 gunde bir baslangic, 200 $ ile basla; 30. gun bakiyesi, hesabin bittigi baslangic sayisi.
   Hesap bitti = risk 0.01 lotun stop kaybindan (~2.4 $) kucuk."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import one

RES = 3.0
MINRISK = 2.4


def day(di, eq, frac, tg):
    r = (eq - RES) * frac
    if r < MINRISK: return None
    x = one(di, 0.005, 0.000136, tg, E=r + RES, reserve=RES)
    return None if x is None else x[0]


if __name__ == '__main__':
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    nd = len(A.days)
    print('--- 1) tek gun, 200 $ hesap ---', flush=True)
    for tg in (300.0, 100.0, 50.0):
        for frac in (1.0, 0.5, 0.25, 0.10):
            g = np.array([x for di in range(nd) if not A.dec[di] and (x := day(di, 200.0, frac, tg)) is not None])
            r = (200.0 - RES) * frac
            print(f"hedef +{tg:3.0f} risk %{100 * frac:3.0f} ({r:5.1f} $) | hedef gunu %{100 * (g >= tg - 1).mean():4.1f} | "
                  f"kayip gunu %{100 * (g <= -(r - 2)).mean():4.1f} | ortalama gun {g.mean():+6.2f} $ | {len(g)} gun", flush=True)
    print('--- 2) 30 gun bilesik, 200 $ ile basla, para cekme yok ---', flush=True)
    starts = [s for s in range(0, nd - 30, 30) if not A.dec[s:s + 30].any()]
    for tg in (300.0, 100.0, 50.0):
        for frac in (1.0, 0.5, 0.25, 0.10):
            ends = []
            for s in starts:
                eq = 200.0
                for di in range(s, s + 30):
                    x = day(di, eq, frac, tg)
                    if x is None:
                        if (eq - RES) * frac < MINRISK: break
                        continue
                    eq += x
                ends.append(eq)
            e = np.array(ends); dead = ((e - RES) * frac < MINRISK)
            print(f"hedef +{tg:3.0f} risk %{100 * frac:3.0f} | 30. gun bakiye medyan {np.median(e):8.0f} $ | ortalama {e.mean():9.0f} $ | "
                  f"200 $ ustu {int((e > 200).sum())}/{len(e)} | hesap bitti {int(dead.sum())}/{len(e)}", flush=True)
