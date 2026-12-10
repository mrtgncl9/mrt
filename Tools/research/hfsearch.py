"""'En fazla 5 dk islemsiz' (surekli islem) bot aramasi, M1. Flat olunca hemen (sonraki M1 acilisinda) filtre yonunde girer.
Cikis: ATR stop, R cinsinden TP, en fazla maxb dakika. Kullanim: BTC1M=btc1m.pkl python3 hfsearch.py"""
import os, sys, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1search as M
from engine import run, stats
o, h, l, c, idx, A = M.o, M.h, M.l, M.c, M.idx, M.A
COSTS = [0.0001, 0.00013, 0.0002]

def sgn(x): return np.where(x > 0, 1, -1)
c5 = np.roll(c, 5); c5[:5] = c[:5]
F = {
    'h1ema': np.where(M.TR['h1ema'] > 0, 1, -1),          # H1 trend yonu
    'm15ema': np.where(M.TR['m15ema'] > 0, 1, -1),        # M15 trend yonu
    'ema20': sgn(c - M.ema(c, 20)),                        # M1 kisa trend
    'mom5': sgn(c - c5),                                   # son 5 dk momentum
    'rev5': -sgn(c - c5),                                  # son 5 dk tersine (geri donus)
    'h1ema+mom5': np.where((M.TR['h1ema'] > 0) & (c > c5), 1, np.where((M.TR['h1ema'] < 0) & (c < c5), -1,
                           np.where(M.TR['h1ema'] > 0, 1, -1))),
}
rows = []
if __name__ == '__main__':
    t0 = time.time()
    Z = np.zeros(len(c), np.int64)
    for fn, sig in F.items():
        sig = sig.astype(np.int64); sig[:2000] = 0
        for ksl, tpr, maxb in itertools.product([1.0, 2.0, 4.0], [0.0, 0.5, 1.0, 2.0], [5, 15, 60]):
            for cost in COSTS:
                tr = run(o, h, l, c, sig, Z, ksl * A, 0.0, A, tpr, maxb, cost, M.HOLD_BAR)
                r = dict(filt=fn, ksl=ksl, tpr=tpr, maxb=maxb, cost=cost)
                for nm, a, b in M.P:
                    s = stats(tr, idx, a, b); r[nm + '_n'] = s['n']; r[nm + '_pf'] = s['pf']; r[nm + '_expR'] = s['expR']
                ei = tr[:, 0].astype(int); xi = tr[:, 1].astype(int)
                r['tpd'] = round(len(tr) / 1795, 0)
                r['idle_p99'] = float(np.percentile(ei[1:] - xi[:-1], 99)) if len(tr) > 2 else 0
                rows.append(r)
        print(fn, len(rows), round(time.time() - t0), 'sn', flush=True)
    R = pd.DataFrame(rows); R.to_csv('hf_results.csv', index=False)
    pd.set_option('display.width', 250)
    for cost in COSTS:
        X = R[R.cost == cost]
        print(f'\nmaliyet %{cost*100:.3f}: {len(X)} ayar, egitimde PF>1: {(X.TRAIN_pf > 1).sum()}, uc donemde PF>1: {((X.TRAIN_pf > 1) & (X.VAL_pf > 1) & (X.TEST_pf > 1)).sum()}')
        print(X.sort_values('TRAIN_pf', ascending=False).head(6)[['filt', 'ksl', 'tpr', 'maxb', 'tpd', 'idle_p99', 'TRAIN_pf', 'VAL_pf', 'TEST_pf']].to_string(index=False))
