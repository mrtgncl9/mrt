"""Orta hiz (M5/M15/M30) strateji aramasi - normal (yuksek) spread'e dayanikli bot icin.
Sinyal bar kapanisinda, giris sonraki bar acilisinda. Ust zaman dilimi sadece KAPANMIS mumlardan.
Kullanim: BTC1M=btc1m.pkl python3 mtfsearch.py"""
import os, sys, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, run, stats

COSTS = [0.0002, 0.0003, 0.0004]            # %0.02 / %0.03 / %0.04 (BTC 60k'da ~12 / 18 / 24 $)
HOLD_DAY = 0.0003
P = [('TRAIN', '2022-01-01', '2024-07-01'), ('VAL', '2024-07-01', '2025-09-01'), ('TEST', '2025-09-01', '2026-12-01')]
DAYS = {'TRAIN': 912, 'VAL': 427, 'TEST': 456}
TFMIN = {'5min': 5, '15min': 15, '30min': 30}

def sma(x, n): return pd.Series(x).rolling(n).mean().values
def std0(x, n): return pd.Series(x).rolling(n).std(ddof=0).values
def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().values
def atr_sma(h, l, c, n):
    pc = np.roll(c, 1); pc[0] = c[0]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return np.nan_to_num(pd.Series(tr).rolling(n).mean().values)
def rsi(x, n):
    d = np.diff(x, prepend=x[0])
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    return 100 - 100 / (1 + up / np.maximum(dn, 1e-12))

def bb_regime(cc, n=50, k=2.5):
    m = sma(cc, n); s = std0(cc, n); reg = np.zeros(len(cc)); r = 0
    for i in range(len(cc)):
        if np.isnan(m[i]): continue
        if r == 1 and cc[i] < m[i]: r = 0
        elif r == -1 and cc[i] > m[i]: r = 0
        if r == 0:
            if cc[i] > m[i] + k * s[i]: r = 1
            elif cc[i] < m[i] - k * s[i]: r = -1
        reg[i] = r
    return reg
def ema_side(cc, n=50): return np.where(cc > ema(cc, n), 1, -1)

M1 = load('1min')
def htf_on(df, tf, rule, fn):
    """Ust TF ozelligi -> alt TF barina; sadece alt TF bar KAPANISINDA kapanmis ust TF mumlari."""
    H = M1.resample(rule).agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    val = pd.Series(fn(H.c.values), index=H.index + pd.Timedelta(rule))
    return np.nan_to_num(val.reindex(df.index + pd.Timedelta(minutes=TFMIN[tf]), method='ffill').values)

def filt(sig, t):
    if t is None: return sig
    return np.where((sig == 1) & (t > 0), 1, np.where((sig == -1) & (t < 0), -1, 0))

results = []
def evaluate(fam, tf, params, df, sig, ex, stopd, A, tp_r=0.0, maxb=0, trail=0.0):
    o, h, l, c = (df[k].values for k in 'ohlc')
    sig = np.nan_to_num(sig).astype(np.int64); ex = np.nan_to_num(ex).astype(np.int64)
    for cost in COSTS:
        tr = run(o, h, l, c, sig, ex, np.nan_to_num(stopd), trail, A, tp_r, maxb, cost, HOLD_DAY * TFMIN[tf] / 1440.0)
        row = dict(fam=fam, tf=tf, cost=cost, **params)
        for nm, a, b in P:
            s = stats(tr, df.index, a, b)
            row[f'{nm}_n'] = s['n']; row[f'{nm}_tpd'] = round(s['n'] / DAYS[nm], 2)
            row[f'{nm}_pf'] = s['pf']; row[f'{nm}_totR'] = s['totR']; row[f'{nm}_ddR'] = s['ddR']; row[f'{nm}_win'] = s['win']
        results.append(row)

def build(tf):
    df = load(tf); o, h, l, c = (df[k].values for k in 'ohlc')
    A = atr_sma(h, l, c, 14)
    T = {'none': None, 'h1bb': htf_on(df, tf, '1h', bb_regime), 'h1ema': htf_on(df, tf, '1h', ema_side),
         'h4ema': htf_on(df, tf, '4h', ema_side)}
    return df, o, h, l, c, A, T

if __name__ == '__main__':
    t0 = time.time()
    for tf in ['5min', '15min', '30min']:
        df, o, h, l, c, A, T = build(tf)
        Z = np.zeros(len(c))
        # A: Donchian kirilimi + iz suren stop
        for N in [20, 40, 80]:
            hh = np.roll(pd.Series(h).rolling(N).max().values, 1); ll = np.roll(pd.Series(l).rolling(N).min().values, 1)
            base = np.where(c > hh, 1, np.where(c < ll, -1, 0))
            for tn, ksl, trail in itertools.product(T, [2.0, 3.0, 4.0], [3.0, 5.0]):
                evaluate('donchian', tf, dict(N=N, trend=tn, ksl=ksl, trail=trail), df, filt(base, T[tn]), Z, ksl * A, A, trail=trail)
        # B: Bollinger kirilimi, orta bantta cikis
        for n, k in itertools.product([20, 50], [2.0, 2.5, 3.0]):
            m = sma(c, n); s = std0(c, n)
            base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
            ex = np.where(c < m, 1, 0) + np.where(c > m, -1, 0)
            for tn, ksl in itertools.product(T, [1.5, 2.5]):
                evaluate('bb_break', tf, dict(n=n, k=k, trend=tn, ksl=ksl), df, filt(base, T[tn]), ex, ksl * A, A)
        # C: trend yonunde geri cekilme (RSI dusuk -> al), RSI toparlaninca cik
        for rn, lo in itertools.product([2, 5], [10, 20, 30]):
            r = rsi(c, rn)
            base = np.where(r < lo, 1, np.where(r > 100 - lo, -1, 0))
            ex = np.where(r > 60, 1, 0) + np.where(r < 40, -1, 0)
            for tn, ksl, maxb in itertools.product(['h1bb', 'h1ema', 'h4ema'], [2.0, 4.0], [12, 48]):
                evaluate('pullback', tf, dict(rn=rn, lo=lo, trend=tn, ksl=ksl, maxb=maxb), df, filt(base, T[tn]), ex, ksl * A, A, maxb=maxb)
        # D: EMA kesisimi
        for f_, s_ in [(10, 30), (20, 50), (20, 100)]:
            ef, es = ema(c, f_), ema(c, s_)
            up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1)); dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
            base = np.where(up, 1, np.where(dn, -1, 0)); ex = np.where(dn, 1, 0) + np.where(up, -1, 0)
            for tn, ksl, trail in itertools.product(T, [2.0, 3.0], [0.0, 4.0]):
                evaluate('ema_cross', tf, dict(fast=f_, slow=s_, trend=tn, ksl=ksl, trail=trail), df, filt(base, T[tn]), ex, ksl * A, A, trail=trail)
        print(tf, len(results), round(time.time() - t0), 'sn', flush=True)
    R = pd.DataFrame(results)
    R.to_csv('mtf_results.csv', index=False)
    print('toplam test:', len(R))
    for cost in COSTS:
        X = R[(R.cost == cost) & (R.TRAIN_n >= 100)]
        ok = X[(X.TRAIN_pf > 1) & (X.VAL_pf > 1) & (X.TEST_pf > 1)]
        print(f'\nmaliyet %{cost*100:.2f}: egitimde karli {int((X.TRAIN_pf > 1).sum())}/{len(X)}, uc donemde karli {len(ok)}')
