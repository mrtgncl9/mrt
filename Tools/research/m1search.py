"""M1 hizli strateji aramasi. Sinyal M1 kapanisinda, giris sonraki M1 acilisinda.
Ust zaman dilimi (H1/M15) bilgisi sadece KAPANMIS mumlardan alinir (gelecege bakma yok).
Kullanim: BTC1M=btc1m.pkl python3 m1search.py [spread_orani]"""
import os, sys, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, run, stats

SPREADS = [0.0001, 0.0002, 0.0003]          # %0.01 / %0.02 / %0.03 (BTC 60k'da ~6 / 12 / 18 $)
HOLD_BAR = 0.0003 / 1440                     # gunluk %0.03 swap, M1 basina
P = [('TRAIN', '2022-01-01', '2024-07-01'), ('VAL', '2024-07-01', '2025-09-01'), ('TEST', '2025-09-01', '2026-12-01')]
DAYS = {'TRAIN': 912, 'VAL': 427, 'TEST': 456}

df = load('1min')
o, h, l, c = (df[k].values for k in 'ohlc'); idx = df.index

def roll_max(x, n): return pd.Series(x).rolling(n).max().values
def roll_min(x, n): return pd.Series(x).rolling(n).min().values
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

def htf(rule, fn):
    """Ust zaman dilimi ozelligi -> M1'e, sadece kapanmis mumlardan."""
    H = df.resample(rule).agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    val = pd.Series(fn(H), index=H.index + pd.Timedelta(rule))      # mum KAPANIS zamani
    return val.reindex(idx + pd.Timedelta('1min'), method='ffill').values  # M1 kapanisinda bilinen

A = atr_sma(h, l, c, 14)
# --- ust zaman dilimi trend rejimleri
def h1_ema_trend(H):
    e = ema(H.c.values, 50); return np.where(H.c.values > e, 1, -1)
def h1_bb_regime(H):
    """H1 trend botunun rejimi: ust bant kirilimi -> +1, orta banda donene kadar; alt bant -> -1"""
    cc = H.c.values; m = sma(cc, 50); s = std0(cc, 50); reg = np.zeros(len(cc)); r = 0
    for i in range(len(cc)):
        if np.isnan(m[i]): continue
        if r == 1 and cc[i] < m[i]: r = 0
        elif r == -1 and cc[i] > m[i]: r = 0
        if r == 0:
            if cc[i] > m[i] + 2.5 * s[i]: r = 1
            elif cc[i] < m[i] - 2.5 * s[i]: r = -1
        reg[i] = r
    return reg
TR = {'none': np.zeros(len(c)), 'h1ema': htf('1h', h1_ema_trend), 'h1bb': htf('1h', h1_bb_regime),
      'm15ema': htf('15min', h1_ema_trend)}
TR = {k: np.nan_to_num(v) for k, v in TR.items()}

results = []
def evaluate(fam, params, sig, ex, stopd, tp_r, maxb, trail=0.0):
    sig = np.nan_to_num(sig).astype(np.int64); ex = np.nan_to_num(ex).astype(np.int64)
    for sp in SPREADS:
        tr = run(o, h, l, c, sig, ex, stopd, trail, A, tp_r, maxb, sp, HOLD_BAR)
        row = dict(fam=fam, spread=sp, **params)
        for nm, a, b in P:
            s = stats(tr, idx, a, b)
            row[f'{nm}_n'] = s['n']; row[f'{nm}_tpd'] = round(s['n'] / DAYS[nm], 1)
            row[f'{nm}_pf'] = s['pf']; row[f'{nm}_expR'] = s['expR']; row[f'{nm}_totR'] = s['totR']
            row[f'{nm}_ddR'] = s['ddR']; row[f'{nm}_win'] = s['win']
        results.append(row)

def filt(sig, trend):
    if trend == 'none': return sig
    t = TR[trend]
    return np.where((sig == 1) & (t > 0), 1, np.where((sig == -1) & (t < 0), -1, 0))

if __name__ == '__main__':
    t0 = time.time()
    # F1: M1 Bollinger kirilimi (trend)
    for n, k in itertools.product([20, 50, 100], [2.0, 2.5, 3.0]):
        m = sma(c, n); s = std0(c, n)
        base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
        exm = np.where(c < m, 1, 0) + np.where(c > m, -1, 0)
        for trend, ksl, tpr in itertools.product(['none', 'h1ema', 'h1bb'], [1.5, 3.0], [0.0, 1.0, 2.0]):
            evaluate('m1_bb_break', dict(n=n, k=k, trend=trend, ksl=ksl, tpr=tpr), filt(base, trend), exm, ksl * A, tpr, 0)
    print('F1', len(results), round(time.time() - t0), flush=True)
    # F2: M1 Donchian kirilimi + trailing
    for N in [30, 60, 120, 240]:
        hh = np.roll(roll_max(h, N), 1); ll = np.roll(roll_min(l, N), 1)
        base = np.where(c > hh, 1, np.where(c < ll, -1, 0))
        for trend, ksl, trail in itertools.product(['none', 'h1ema', 'h1bb'], [2.0, 4.0], [2.0, 4.0]):
            evaluate('m1_donchian', dict(N=N, trend=trend, ksl=ksl, trail=trail), filt(base, trend), np.zeros(len(c)), ksl * A, 0.0, 0, trail)
    print('F2', len(results), round(time.time() - t0), flush=True)
    # F3: M1 ortalamaya donus (RSI), ust TF trend yonunde geri cekilme alimi
    for rn, lo in itertools.product([2, 3, 7], [5, 15, 25]):
        r = rsi(c, rn)
        base = np.where(r < lo, 1, np.where(r > 100 - lo, -1, 0))
        exm = np.where(r > 55, 1, 0) + np.where(r < 45, -1, 0)
        for trend, ksl, maxb, tpr in itertools.product(['h1ema', 'h1bb', 'm15ema'], [2.0, 4.0], [15, 60], [0.0, 1.0]):
            evaluate('m1_rsi_pullback', dict(rn=rn, lo=lo, trend=trend, ksl=ksl, maxb=maxb, tpr=tpr), filt(base, trend), exm, ksl * A, tpr, maxb)
    print('F3', len(results), round(time.time() - t0), flush=True)
    # F4: M1 bant geri donusu (fade): bant disinda kapanis -> ters yon, hedef orta bant
    for n, k in itertools.product([20, 50], [2.5, 3.0, 3.5]):
        m = sma(c, n); s = std0(c, n)
        base = np.where(c < m - k * s, 1, np.where(c > m + k * s, -1, 0))
        exm = np.where(c > m, 1, 0) + np.where(c < m, -1, 0)
        for trend, ksl, maxb in itertools.product(['none', 'h1ema', 'h1bb'], [2.0, 4.0], [30, 120]):
            evaluate('m1_bb_fade', dict(n=n, k=k, trend=trend, ksl=ksl, maxb=maxb), filt(base, trend), exm, ksl * A, 0.0, maxb)
    print('F4', len(results), round(time.time() - t0), flush=True)
    # F5: M1 EMA kesisimi, ust TF trend yonunde
    for f_, s_ in [(9, 21), (20, 50), (50, 200)]:
        ef, es = ema(c, f_), ema(c, s_)
        up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1)); dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
        base = np.where(up, 1, np.where(dn, -1, 0)); exm = np.where(dn, 1, 0) + np.where(up, -1, 0)
        for trend, ksl, tpr in itertools.product(['none', 'h1ema', 'h1bb', 'm15ema'], [2.0, 4.0], [0.0, 2.0]):
            evaluate('m1_ema_cross', dict(fast=f_, slow=s_, trend=trend, ksl=ksl, tpr=tpr), filt(base, trend), exm, ksl * A, tpr, 0)
    print('F5', len(results), round(time.time() - t0), flush=True)

    R = pd.DataFrame(results)
    R.to_csv('m1_results.csv', index=False)
    print('toplam test:', len(R), 'sure', round(time.time() - t0), 'sn')
