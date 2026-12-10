"""Orta hiz Donchian ailesinin ince aramasi (secim SADECE egitim donemiyle) + dayaniklilik."""
import os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mtfsearch as S
from engine import run, stats
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
COST = 0.0003

def donch(B, tfm, N, tn, ksl, trail, cost=COST):
    df, o, h, l, c, A, T = B
    hh = np.roll(pd.Series(h).rolling(N).max().values, 1); ll = np.roll(pd.Series(l).rolling(N).min().values, 1)
    base = np.where(c > hh, 1, np.where(c < ll, -1, 0))
    sig = np.nan_to_num(S.filt(base, T[tn])).astype(np.int64)
    return run(o, h, l, c, sig, np.zeros(len(c), np.int64), np.nan_to_num(ksl * A), trail, A, 0.0, 0, cost,
               S.HOLD_DAY * tfm / 1440.0)

rows = []
for tf in ['15min', '30min']:
    B = S.build(tf)
    for N, tn, ksl, trail in itertools.product([20, 30, 40, 60, 80], ['h1ema', 'h1bb'], [2.0, 3.0, 4.0], [4.0, 5.0, 6.0, 8.0]):
        tr = donch(B, S.TFMIN[tf], N, tn, ksl, trail)
        r = dict(tf=tf, N=N, trend=tn, ksl=ksl, trail=trail)
        for nm, a, b in S.P:
            s = stats(tr, B[0].index, a, b); r[nm + '_n'] = s['n']; r[nm + '_pf'] = s['pf']; r[nm + '_totR'] = s['totR']; r[nm + '_ddR'] = s['ddR']
        r['tpd'] = round((r['TRAIN_n'] + r['VAL_n'] + r['TEST_n']) / 1795, 2)
        rows.append(r)
R = pd.DataFrame(rows); R.to_csv('mtf_fine.csv', index=False)
print('ince arama:', len(R), ' uc donemde karli:', int(((R.TRAIN_pf > 1) & (R.VAL_pf > 1) & (R.TEST_pf > 1)).sum()))
for (tf, tn), g in R.groupby(['tf', 'trend']):
    print(tf, tn, 'uc donemde karli %d/%d' % (((g.TRAIN_pf > 1) & (g.VAL_pf > 1) & (g.TEST_pf > 1)).sum(), len(g)),
          'gunde islem %.1f-%.1f' % (g.tpd.min(), g.tpd.max()))
sel = R[R.tpd >= 1.0].sort_values('TRAIN_pf', ascending=False)
print('\nEGITIME GORE EN IYI 15 (gunde >=1 islem):')
print(sel[['tf', 'N', 'trend', 'ksl', 'trail', 'tpd', 'TRAIN_pf', 'VAL_pf', 'TEST_pf', 'TRAIN_totR', 'VAL_totR', 'TEST_totR', 'TRAIN_ddR', 'VAL_ddR', 'TEST_ddR']].head(15).to_string(index=False))
