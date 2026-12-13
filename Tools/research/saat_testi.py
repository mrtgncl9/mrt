"""Durum (13 Aralik 2026): Surum 32 kullanici tarafindan 12 Aralik 22:15 sunucu (TR 01:15) civari eklendi, 3 saatlik giris
penceresi (05:00-08:00 sunucu) coktan gectigi icin HEMEN H1 trend yonunde (alis) girdi, stop oldu ("Yanlis sinyal buluyor").
Testlerde giris hep 05:00-08:00 sunucu araliginda. Soru: H1 trend yonunde giris saati sonucu degistiriyor mu?
200 $, hedef +300, stop %0.5, spread %0.0136, hafta sonu dahil; giris saat h (UTC = Exness sunucu), islem en fazla 15 saat 45 dk."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import walk2

SP = 0.000136; P = 0.005; TG = 300.0; E = 200.0; RES = 3.0

if __name__ == '__main__':
    btc_10.set_days(True)
    print(f'{"saat UTC":>8} {"TR":>5} | 2022-24 hedef% / ort gun | 2025-26 hedef% / ort gun | tum ort gun')
    for h in range(24):
        g = []; yy = []
        for di, d in enumerate(A.days):
            if A.dec[di]: continue
            T = d + pd.Timedelta(hours=h); j = np.searchsorted(A.t1, T.value)
            jend = np.searchsorted(A.t1, (T + pd.Timedelta(hours=15, minutes=45)).value)
            if jend - j < 60 or jend >= len(A.t1): continue
            kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = A.tr15[kk] or 1
            ep = A.o1[j]; d_ = P * ep; oz = (E - RES) / (d_ + ep * SP); tpd = (TG + oz * ep * SP) / oz
            xp, res, _ = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d_, ep + pos * tpd)
            g.append(max(-E, oz * pos * (xp - ep) - oz * ep * SP)); yy.append(d.year)
        g = np.array(g); yy = np.array(yy); a = yy <= 2024; b = yy >= 2025
        print(f'{h:8d} {(h + 3) % 24:5d} | %{100 * (g[a] >= TG - 1).mean():4.1f} / {g[a].mean():+6.1f} $ | %{100 * (g[b] >= TG - 1).mean():4.1f} / {g[b].mean():+6.1f} $ | {g.mean():+6.1f} $', flush=True)
