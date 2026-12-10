import os, sys, itertools, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, ema, atr, rsi, run, stats

SPREAD = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0002   # %0.02 alis-satis farki
HOLD_DAY = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0003  # gunluk tutma maliyeti (swap)
P = [('TRAIN', '2022-01-01', '2024-07-01'), ('VAL', '2024-07-01', '2025-09-01'), ('TEST', '2025-09-01', '2026-12-01')]
TFMIN = {'15min': 15, '1h': 60, '4h': 240}
results = []

def evaluate(name, params, tf, df, sig, ex, stopd, trail, atrv, tp_r, maxb):
    o, h, l, c = (df[k].values for k in 'ohlc')
    tr = run(o, h, l, c, sig.astype(np.int64), ex.astype(np.int64), stopd, trail, atrv, tp_r, maxb,
             SPREAD, HOLD_DAY * TFMIN[tf] / 1440.0)
    row = dict(strat=name, tf=tf, **params)
    for nm, a, b in P:
        s = stats(tr, df.index, a, b)
        for k, v in s.items(): row[f'{nm}_{k}'] = v
    results.append(row)

for tf in ['15min', '1h', '4h']:
    df = load(tf)
    o, h, l, c = (df[k].values for k in 'ohlc')
    A = atr(h, l, c, 14)
    # --- A) Donchian kirilim (trend takibi)
    for N, M, ksl, trail, side in itertools.product([20, 55, 100], [10, 20], [2.0, 3.0], [0.0, 3.0], ['both', 'long']):
        hh = pd.Series(h).rolling(N).max().shift(1).values
        ll = pd.Series(l).rolling(N).min().shift(1).values
        xl = pd.Series(l).rolling(M).min().shift(1).values
        xh = pd.Series(h).rolling(M).max().shift(1).values
        sig = np.where(c > hh, 1, np.where((c < ll) & (side == 'both'), -1, 0))
        ex = np.where(c < xl, 1, 0) + np.where(c > xh, -1, 0)
        ex = np.where((c < xl) & (c > xh), 2, ex)
        evaluate('donchian', dict(N=N, M=M, ksl=ksl, trail=trail, side=side), tf, df, sig, ex, ksl * A, trail, A, 0.0, 0)
    # --- B) EMA kesisimi
    for f, s_, ksl, trail, side in itertools.product([10, 20], [50, 100, 200], [2.0, 3.0], [0.0, 3.0], ['both', 'long']):
        ef, es = ema(c, f), ema(c, s_)
        up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1))
        dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
        sig = np.where(up, 1, np.where(dn & (side == 'both'), -1, 0))
        ex = np.where(dn, 1, 0) + np.where(up, -1, 0)
        evaluate('ema_cross', dict(fast=f, slow=s_, ksl=ksl, trail=trail, side=side), tf, df, sig, ex, ksl * A, trail, A, 0.0, 0)
    # --- C) Ortalamaya donus (RSI2, trend yonunde)
    r2 = rsi(c, 2); e200 = ema(c, 200)
    for lo, ksl, maxb, side in itertools.product([5, 10, 20], [1.5, 2.5, 4.0], [10, 30], ['both', 'long']):
        sig = np.where((r2 < lo) & (c > e200), 1, np.where((r2 > 100 - lo) & (c < e200) & (side == 'both'), -1, 0))
        ex = np.where(r2 > 60, 1, 0) + np.where(r2 < 40, -1, 0)
        ex = np.where((r2 > 60) & (r2 < 40), 2, ex)
        evaluate('rsi2_mr', dict(lo=lo, ksl=ksl, maxb=maxb, side=side), tf, df, sig, ex, ksl * A, 0.0, A, 0.0, maxb)
    # --- D) Bollinger sikisma kirilimi
    for n, kb, ksl, tpr, side in itertools.product([20, 50], [2.0, 2.5], [1.5, 2.5], [0.0, 2.0, 3.0], ['both', 'long']):
        m = pd.Series(c).rolling(n).mean().values; sd = pd.Series(c).rolling(n).std().values
        sig = np.where(c > m + kb * sd, 1, np.where((c < m - kb * sd) & (side == 'both'), -1, 0))
        ex = np.where(c < m, 1, 0) + np.where(c > m, -1, 0)
        evaluate('bb_break', dict(n=n, kb=kb, ksl=ksl, tpr=tpr, side=side), tf, df, sig, ex, ksl * A, 0.0, A, tpr, 0)
    print('bitti', tf, len(results), flush=True)

R = pd.DataFrame(results)
R.to_csv(f'results_{SPREAD}_{HOLD_DAY}.csv', index=False)
print('toplam konfig:', len(R))
ok = R[(R.TRAIN_n >= 30)]
print('egitimde PF>1 olan:', int((ok.TRAIN_pf > 1).sum()), '/', len(ok))
both = ok[(ok.TRAIN_pf > 1) & (ok.VAL_pf > 1)]
print('egitim + dogrulama PF>1:', len(both))
allp = both[both.TEST_pf > 1]
print('uc donemde de PF>1:', len(allp))
cols = ['strat', 'tf'] + [c for c in R.columns if c.endswith(('_n', '_pf', '_totR', '_ddR'))]
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
print(R.loc[:, R.columns[:8]].head(0))
for st in R.strat.unique():
    sub = ok[ok.strat == st].sort_values('TRAIN_totR', ascending=False).head(5)
    print('\n==', st, '(egitime gore en iyi 5)')
    print(sub.drop(columns=[c for c in sub.columns if c.endswith(('_win', '_expR'))]).to_string(index=False))
