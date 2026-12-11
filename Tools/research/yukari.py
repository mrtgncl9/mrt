"""Istek: "Piyasa yukari gidiyor bot bekliyor" (11 Aralik 2026, H1 trend ASAGI iken +800 $ yukselis).
Botlar H1 trend ASAGI iken sadece SATIS acar. Trend filtresi kaldirilirsa (her iki yon) ya da daha hizli
bir trend (H4 EMA yerine) kullanilirsa ne olur? Surum 13 ve surum 14 kurallari, 0.01 lot $ ve
0.20 lot / her sabah 200 $ hesap (ultra.sim). Spread %0.0136 ve %0.03."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ultra as U
C, S = U.C, U.S; c, h, l = U.c, U.h, U.l; Z = U.Z

def bandf(n, k, tf):
    m = pd.Series(c).rolling(n).mean().values; s = pd.Series(c).rolling(n).std(ddof=0).values
    base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
    sig = np.nan_to_num(S.filt(base, C.T[tf])).astype(np.int64)
    ex = (np.where(c < m, 1, 0) + np.where(c > m, -1, 0)).astype(np.int64)
    return sig, ex
hh = np.roll(pd.Series(h).rolling(40).max().values, 1); ll = np.roll(pd.Series(l).rolling(40).min().values, 1)
def sigA(tf): return np.nan_to_num(S.filt(np.where(c > hh, 1, np.where(c < ll, -1, 0)), C.T[tf])).astype(np.int64)

def rules(tf, ultra, cost):
    d = [U.trades(sigA(tf), Z, 3.0, 6.0, 0, 'A', cost), U.trades(U.sigB(3.0), Z, 2.0, 0.0, 4, 'B', cost)]
    s, e = bandf(50, 3.0, tf); d.append(U.trades(s, e, 1.5, 0.0, 0, 'C', cost))
    if ultra: s, e = bandf(20, 2.0, tf); d.append(U.trades(s, e, 1.5, 0.0, 0, 'D', cost))
    return pd.concat(d).sort_values('ei').reset_index(drop=True)

if __name__ == '__main__':
    nd = (U.idx[-1] - U.idx[0]).days
    names = {'h1ema': 'H1 EMA50 (simdiki)', 'none': 'FILTRE YOK (iki yon)', 'h4ema': 'H4 EMA50', 'h1bb': 'H1 bant rejimi'}
    print('0.01 lot $, donemler 2022-24 / 2024-25 / 2025-26 | yillar 2022..2026 | 0.20 lot her sabah 200 $: biten gun, NET')
    for ultra in [False, True]:
        print('\nSURUM 14 (A+B+C+D)' if ultra else '\nSURUM 13 (A+B+C)')
        for tf in ['h1ema', 'none', 'h4ema', 'h1bb']:
            for cost in [U.COST, 0.0003]:
                d = rules(tf, ultra, cost); p, y = U.per001(d)
                extra = ''
                if cost == U.COST:
                    x = U.sim(d, '2022-02-01', '2026-12-01', 0.20, reset=True)
                    extra = f' | 0.20 lot: biten gun %{100*x["blown"]/x["days"]:.0f}, NET {x["net"]:+.0f}$'
                print(f'  {names[tf]:22s} sp%{cost*100:.4f} gunde {len(d)/nd:4.1f} | ' + ' / '.join(f'{v:+5.0f}' for v in p) +
                      ' | ' + ' '.join(f'{v:+5.0f}' for v in y) + extra)

    print('\nH1 bant rejimi komsulari (surum 14 kurallari, 0.01 lot $): Bollinger(n, k) H1')
    import functools
    for n in [30, 50, 80]:
        for k in [2.0, 2.5, 3.0]:
            C.T['h1bbx'] = S.htf_on(C.df, '15min', '1h', functools.partial(S.bb_regime, n=n, k=k))
            for cost in [U.COST, 0.0003]:
                d = rules('h1bbx', True, cost); p, y = U.per001(d)
                print(f'  n={n} k={k} sp%{cost*100:.4f} gunde {len(d)/nd:4.1f} | ' + ' / '.join(f'{v:+5.0f}' for v in p) +
                      ' | ' + ' '.join(f'{v:+5.0f}' for v in y))
