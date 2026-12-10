"""'Hizli hareket gelince o yone gir, kar al cik' testi.
1) 1 saniyelik veri (30 gun): son L saniyede fiyat D $ hareket ettiyse o yone gir; TP T $, SL S $, en fazla H sn.
2) 1 dakikalik veri (2022-2026): son k mumda hareket >= m x ATR ise o yone gir; TP/SL ATR cinsinden, en fazla maxb dk.
Maliyet: spread %0.0136 (47 000 $'da 6.4 $), her islemde bir kez."""
import os, sys, glob, itertools, zipfile, io
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SPR = 0.000136

@njit(cache=True)
def sim1s(h, l, c, L, D, T, S, H, spr):
    n = len(c); out = np.zeros((n // 2 + 1, 2)); k = 0; i = L
    while i < n - 1:
        mv = c[i] - c[i - L]
        d = 1 if mv >= D else (-1 if mv <= -D else 0)
        if d == 0:
            i += 1; continue
        ep = c[i]; cost = spr * ep; j = i + 1; pnl = 0.0
        while True:
            if d == 1:
                if l[j] <= ep - S: pnl = -S; break
                if h[j] >= ep + T: pnl = T; break
            else:
                if h[j] >= ep + S: pnl = -S; break
                if l[j] <= ep - T: pnl = T; break
            if j - i >= H or j == n - 1: pnl = d * (c[j] - ep); break
            j += 1
        out[k, 0] = i; out[k, 1] = pnl - cost; k += 1
        i = j + 1
    return out[:k]

def pf(x):
    g = x[x > 0].sum(); b = -x[x < 0].sum()
    return g / b if b > 0 else 99.0

if __name__ == '__main__':
    files = sorted(glob.glob(sys.argv[1]))
    parts = []
    for f in files:
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0])
        d = pd.read_csv(io.BytesIO(raw), header=None, usecols=[2, 3, 4])
        parts.append(d.values)
    X = np.vstack(parts).astype(np.float64); h, l, c = X[:, 0], X[:, 1], X[:, 2]
    half = len(c) // 2
    print(f'1 SANIYE VERISI: {len(files)} gun, {len(c)} sn. Ilk 15 gun = egitim, son 15 gun = sinav. 0.01 lot ($ = fiyat farki x 0.01)')
    rows = []
    for L, D, T, Sm, H in itertools.product([5, 10, 30, 60], [20, 40, 80, 150], [10, 20, 50, 100], [1, 2], [60, 300]):
        S = T * Sm
        a = sim1s(h[:half], l[:half], c[:half], L, D, float(T), float(S), H, SPR)
        b = sim1s(h[half:], l[half:], c[half:], L, D, float(T), float(S), H, SPR)
        if len(a) < 30: continue
        rows.append(dict(L=L, D=D, T=T, S=S, H=H, n_tr=len(a), win_tr=(a[:, 1] > 0).mean() * 100, pf_tr=pf(a[:, 1]), usd_tr=a[:, 1].sum() * 0.01,
                         n_te=len(b), win_te=(b[:, 1] > 0).mean() * 100 if len(b) else 0, pf_te=pf(b[:, 1]) if len(b) else 0, usd_te=b[:, 1].sum() * 0.01))
    R = pd.DataFrame(rows)
    print(f'  {len(R)} ayar. Egitimde PF>1: {(R.pf_tr > 1).sum()}, iki yarida da PF>1: {((R.pf_tr > 1) & (R.pf_te > 1)).sum()}')
    pd.set_option('display.width', 200)
    print(R.sort_values('pf_tr', ascending=False).head(8).round(2).to_string(index=False))

    import m1search as M
    from engine import run, stats
    o, h, l, c, idx, A = M.o, M.h, M.l, M.c, M.idx, M.A
    Z = np.zeros(len(c), np.int64); rows = []
    for k_, m_ in itertools.product([1, 3, 5], [1.5, 2.5, 4.0]):
        ck = np.roll(c, k_); ck[:k_] = c[:k_]; mv = c - ck
        base = np.where(mv >= m_ * A, 1, np.where(mv <= -m_ * A, -1, 0))
        for tf, s_, tpr, maxb in itertools.product(['none', 'h1ema'], [1.0, 2.0], [0.5, 1.0, 2.0], [10, 30]):
            sig = np.nan_to_num(M.filt(base, tf)).astype(np.int64); sig[:2000] = 0
            tr = run(o, h, l, c, sig, Z, s_ * A, 0.0, A, tpr, maxb, 0.00013, M.HOLD_BAR)
            r = dict(k=k_, m=m_, trend=tf, sl=s_, tpr=tpr, maxb=maxb, tpd=round(len(tr) / 1795, 1))
            for nm, a_, b_ in M.P:
                s = stats(tr, idx, a_, b_); r[nm + '_pf'] = s['pf']; r[nm + '_win'] = s['win']
            rows.append(r)
    R = pd.DataFrame(rows)
    print(f'\n1 DAKIKA VERISI 2022-2026: {len(R)} ayar. Egitimde PF>1: {(R.TRAIN_pf > 1).sum()}, uc donemde PF>1: {((R.TRAIN_pf > 1) & (R.VAL_pf > 1) & (R.TEST_pf > 1)).sum()}')
    print(R.sort_values('TRAIN_pf', ascending=False).head(8).to_string(index=False))
