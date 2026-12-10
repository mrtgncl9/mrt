"""Hep piyasada (bosta en fazla ~1 dk) trend botu: flat olunca hemen trend yonunde girer, trend donunce ters cevirir.
Cikis: ATR stop (+ istege bagli iz suren stop), en fazla maxb dakika (0 = sinirsiz)."""
import os, sys, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1search as M
from engine import run, stats
o, h, l, c, idx, A = M.o, M.h, M.l, M.c, M.idx, M.A
COSTS = [0.0001, 0.00013, 0.0002]
def m5ema(H): return np.where(H.c.values > M.ema(H.c.values, 50), 1, -1)
F = {'h1ema': np.where(M.TR['h1ema'] > 0, 1, -1), 'm15ema': np.where(M.TR['m15ema'] > 0, 1, -1),
     'm5ema': np.where(np.nan_to_num(M.htf('5min', m5ema)) > 0, 1, -1)}
rows = []
if __name__ == '__main__':
    Z = np.zeros(len(c), np.int64)
    for fn, sig in F.items():
        sig = sig.astype(np.int64); sig[:5000] = 0
        for ksl, trail, maxb in itertools.product([2.0, 4.0, 6.0], [0.0, 3.0, 6.0], [60, 240, 0]):
            for cost in COSTS:
                tr = run(o, h, l, c, sig, Z, ksl * A, trail, A, 0.0, maxb, cost, M.HOLD_BAR)
                r = dict(filt=fn, ksl=ksl, trail=trail, maxb=maxb, cost=cost, tpd=round(len(tr) / 1795))
                for nm, a, b in M.P:
                    s = stats(tr, idx, a, b); r[nm + '_pf'] = s['pf']; r[nm + '_totR'] = s['totR']
                rows.append(r)
    R = pd.DataFrame(rows); R.to_csv('hf2_results.csv', index=False)
    pd.set_option('display.width', 250)
    for cost in COSTS:
        X = R[R.cost == cost]
        print(f'\nmaliyet %{cost*100:.3f}: egitimde PF>1: {(X.TRAIN_pf > 1).sum()}/{len(X)}, uc donemde: {((X.TRAIN_pf > 1) & (X.VAL_pf > 1) & (X.TEST_pf > 1)).sum()}')
        print(X.sort_values('TRAIN_pf', ascending=False).head(8)[['filt', 'ksl', 'trail', 'maxb', 'tpd', 'TRAIN_pf', 'VAL_pf', 'TEST_pf']].to_string(index=False))
