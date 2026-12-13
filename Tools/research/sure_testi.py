"""Soru (13 Aralik 2026): "Yuksek lot girip neden aksama kadar bekliyoruz?"
Surum 33 tek atisi (ayni yon ve giris saati), 200 $ hesap, hedef +300, spread %0.0136, hafta sonu dahil.
1) Simdiki ayar (stop %0.5, en gec 20:45 sunucu): TP / stop / saat sonu ile kapanan gun %, sure medyani.
2) Stop daralirsa (lot buyur, TP yakinlasir, islem kisalir) ve en fazla tutma suresi kisalirsa ne olur.
SECIM yok: hepsi ayni gunlerde, 2022-24 ve 2025-26 ayri."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
import yon_testi as Y
from altin_kisa import walk2

SP = 0.000136; TG = 300.0; E = 200.0; RES = 3.0


def run(p, hold_min):
    out = []
    for di in range(len(A.days)):
        if A.dec[di] or A.D1[di] - A.D0[di] < 60: continue
        j, pos = Y.s32_entry(di)
        if j is None: continue
        jend = A.D1[di] if hold_min is None else min(A.D1[di], j + hold_min)
        ep = A.o1[j]; d = p * ep; oz = (E - RES) / (d + ep * SP); tpd = (TG + oz * ep * SP) / oz
        xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
        out.append((max(-E, oz * pos * (xp - ep) - oz * ep * SP), res, kx - j + 1, A.yrs[di], oz, tpd / ep))
    return np.array(out)


if __name__ == '__main__':
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    print(f'{"stop%":>5} {"TP%":>5} {"lot":>5} {"en fazla":>8} | TP gun / stop gun / sure sonu | sure medyan | 2022-24 ort | 2025-26 ort | tum ort')
    for p in (0.001, 0.002, 0.003, 0.005, 0.0075, 0.01):
        for hold in (30, 60, 120, 240, None):
            R = run(p, hold); g = R[:, 0]; res = R[:, 1]; a = R[:, 3] <= 2024; b = ~a
            print(f'{p * 100:5.2f} {100 * np.median(R[:, 5]):5.2f} {np.median(R[:, 4]):5.2f} {("aksam" if hold is None else str(hold) + " dk"):>8} | '
                  f'%{100 * (res == 1).mean():4.1f} / %{100 * (res == -1).mean():4.1f} / %{100 * (res == 0).mean():4.1f} | '
                  f'{np.median(R[:, 2]):5.0f} dk | {g[a].mean():+6.1f} $ | {g[b].mean():+6.1f} $ | {g.mean():+6.1f} $', flush=True)
