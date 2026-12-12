"""Istek (12 Aralik 2026): "Kar hedefi cok uzun tutma". Surum 22 (altin, gunde tek atis, risk 200 $) ile
kar hedefi (TP $) ve stop mesafesi kisaltilirsa: kazanc gunu, ortalama gun, islem suresi.
Plan: her sabah 200 $, kazancta kar cekilir, kayipta 200 $ yeniden yatirilir. Spread %0.01 (ayrica %0.02).
SECIM (onceden): her hedef icin stop, 2022-2024 ortalama gunune gore; 2025-2026 ve 1-10 Aralik test."""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A

@njit(cache=True)
def walk2(o, h, l, j, jend, pos, sl, tp):
    for k in range(j, jend):
        if pos == 1:
            if o[k] <= sl: return o[k], -1, k
            if l[k] <= sl: return sl, -1, k
            if o[k] >= tp: return o[k], 1, k
            if h[k] >= tp: return tp, 1, k
        else:
            if o[k] >= sl: return o[k], -1, k
            if h[k] >= sl: return sl, -1, k
            if o[k] <= tp: return o[k], 1, k
            if l[k] <= tp: return tp, 1, k
    return o[jend - 1], 0, jend - 1

def one(di, p, sp, target, E=200.0, reserve=3.0, wait_h=3):
    j, jend = A.D0[di], A.D1[di]
    if jend - j < 60: return None
    k = A.K0[di]; pos = 0; tlim = A.t1[j] + int(wait_h * 3600e9)
    while k < len(A.i15) - 1 and A.i15[k] + 15 * 60e9 <= tlim:
        if A.sigA[k] != 0 or A.sigB[k] != 0:
            pos = A.sigA[k] if A.sigA[k] != 0 else A.sigB[k]; j = np.searchsorted(A.t1, A.i15[k] + int(15 * 60e9)); break
        k += 1
    if pos == 0:
        j = np.searchsorted(A.t1, tlim); kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = A.tr15[kk] or 1
    if j >= jend: return None
    ep = A.o1[j]; risk = E - reserve; d = p * ep
    oz = risk / (d + ep * sp); tpd = (target + oz * ep * sp) / oz
    xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
    return max(-E, oz * pos * (xp - ep) - oz * ep * sp), (A.t1[kx] - A.t1[j]) / 60e9, tpd

if __name__ == '__main__':
    sel = (A.yrs <= 2024); tst = (A.yrs >= 2025) & ~A.dec
    for sp in (0.0001, 0.0002):
        print(f'\n=== spread %{sp * 100:.2f}, risk 200 $, her sabah 200 $ ===')
        print(f'{"hedef":>6} {"stop%":>5} | {"TP mesafe":>9} | 2022-24: kazanc / ort gun | 2025-26: kazanc / ort gun | 1-10 Ara | sure medyan | 1247 gun net')
        for T in (50, 100, 150, 200, 300, 400):
            best = None
            for p in (0.001, 0.0015, 0.002, 0.003):
                R = [(di, *x) for di in range(len(A.days)) if (x := one(di, p, sp, T)) is not None]
                di = np.array([r[0] for r in R]); pnl = np.array([r[1] for r in R]); dur = np.array([r[2] for r in R]); tpd = np.array([r[3] for r in R])
                a = sel[di]; b = tst[di]; c = A.dec[di]
                row = (pnl[a].mean(), T, p, (pnl[a] >= T - 1).mean(), (pnl[b] >= T - 1).mean(), pnl[b].mean(), pnl[c].sum(), int((pnl[c] > 0).sum()), int(c.sum()),
                       np.median(dur[~c]), pnl[~c].sum(), np.median(tpd))
                if best is None or row[0] > best[0]: best = row
            m, T_, p, wa, wb, mb, dsum, dw, dn, md, net, td = best
            print(f'{T_:6.0f} {p * 100:5.2f} | {td:7.2f} $ | %{100 * wa:4.1f} / {m:+6.1f} $ | %{100 * wb:4.1f} / {mb:+6.1f} $ | {dsum:+5.0f} $ ({dw}/{dn}) | {md:5.0f} dk | {net:+8,.0f} $', flush=True)
