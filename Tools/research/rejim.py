"""Istek (12 Aralik 2026): "tahmin eden kesin kazanan, bol islemli bot; kazanana kadar test et".
tahmin.py (LightGBM M5 yon tahmini) 2024'te artida, 2025-2026 testinde basa bas cikti -> kullanilmadi.
Burada: en saglam bulunan kenar = H1 bant rejimi (Bollinger 50, 2.5 kirilimi -> orta banda donene kadar o yon).
Rejim icinde M1 girisleriyle COK islem: (a) M1 Donchian kirilimi, (b) M1 geri cekilme (RSI), (c) rejim yonunde
surekli kucuk islemler (TP/SL ATR katlari). Her aile sadece rejim yonunde islem acar, rejim bitince cikar.
SECIM sadece 2022-01..2024-12 yillarina gore (her yil artida + en cok islem), 2025 ve 2026 TEST.
Maliyet %0.0136 ve %0.03, swap gunluk %0.03. 0.01 lot $ (o gunun fiyatiyla)."""
import os, sys, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import run

PKL = os.environ.get('BTC1M', '/tmp/claude-0/s/906187380471/scratchpad/btc1m.pkl')
COST = 0.000136; HOLD_BAR = 0.0003 / 1440
df = pd.read_pickle(PKL); df.index = pd.DatetimeIndex(df.index).as_unit('ns')
o, h, l, c = (df[k].values for k in 'ohlc'); idx = df.index
YRS = [2022, 2023, 2024, 2025, 2026]
ND = {y: ((pd.Timestamp(f'{y+1}-01-01') if y < 2026 else pd.Timestamp('2026-12-01')) - pd.Timestamp(f'{y}-01-01')).days for y in YRS}

def sma(x, n): return pd.Series(x).rolling(n).mean().values
def std0(x, n): return pd.Series(x).rolling(n).std(ddof=0).values
def atr_sma(n):
    pc = np.roll(c, 1); pc[0] = c[0]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return np.nan_to_num(pd.Series(tr).rolling(n).mean().values)
def rsi(x, n):
    d = np.diff(x, prepend=x[0])
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    return 100 - 100 / (1 + up / np.maximum(dn, 1e-12))

def regime(H, n=50, k=2.5):
    cc = H.c.values; m = sma(cc, n); s = std0(cc, n); reg = np.zeros(len(cc)); r = 0
    for i in range(len(cc)):
        if np.isnan(m[i]): continue
        if r == 1 and cc[i] < m[i]: r = 0
        elif r == -1 and cc[i] > m[i]: r = 0
        if r == 0:
            if cc[i] > m[i] + k * s[i]: r = 1
            elif cc[i] < m[i] - k * s[i]: r = -1
        reg[i] = r
    return reg

def htf_reg(rule='1h', n=50, k=2.5):
    H = df.resample(rule).agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    val = pd.Series(regime(H, n, k), index=H.index + pd.Timedelta(rule))
    return np.nan_to_num(val.reindex(idx + pd.Timedelta('1min'), method='ffill').values)

A = atr_sma(14)

def yearly(tr, px_scale=True):
    t = idx[tr[:, 0].astype(int)]; ep = o[tr[:, 0].astype(int)]
    usd = tr[:, 4] * ep * 0.01
    out = {}
    for y in YRS:
        m = (t >= pd.Timestamp(f'{y}-01-01')) & (t < pd.Timestamp(f'{y+1}-01-01'))
        out[y] = (usd[m].sum(), m.sum() / ND[y], 100 * (tr[m, 4] > 0).mean() if m.any() else 0)
    return out

rows = []
def ev(fam, params, sig, ex, stopk, tp_r=0.0, maxb=0, trail=0.0):
    sig = np.nan_to_num(sig).astype(np.int64); ex = np.nan_to_num(ex).astype(np.int64)
    for cost in [COST, 0.0003]:
        tr = run(o, h, l, c, sig, ex, np.nan_to_num(stopk * A), trail, A, tp_r, maxb, cost, HOLD_BAR)
        y = yearly(tr)
        row = dict(fam=fam, cost=cost, **params)
        for yy in YRS:
            row[f'u{yy}'] = round(y[yy][0]); row[f't{yy}'] = round(y[yy][1], 1)
        row['win'] = round(100 * (tr[:, 4] > 0).mean(), 1)
        rows.append(row)

if __name__ == '__main__':
    t0 = time.time()
    REG = {}
    for (n, k) in [(50, 2.5), (50, 2.0), (30, 2.0)]:
        REG[(n, k)] = htf_reg('1h', n, k)
        on = REG[(n, k)] != 0
        print(f'H1 rejim ({n},{k}) aktif zaman %{100*on.mean():.0f}', flush=True)
    for (rn, rk), reg in REG.items():
        rx = np.where(reg == 0, 2, np.where(reg > 0, -1, 1))                # rejim bitince/ters donunce cik
        P0 = dict(rn=rn, rk=rk)
        # (0) rejim boyunca tut
        base = np.where((reg != 0) & (np.roll(reg, 1) != reg), reg, 0)
        ev('rejim_tut', dict(**P0), base, rx, 6.0)
        # (a) M1 Donchian kirilimi rejim yonunde
        for N in [10, 20, 30, 60]:
            hh = np.roll(pd.Series(h).rolling(N).max().values, 1); ll = np.roll(pd.Series(l).rolling(N).min().values, 1)
            b = np.where((c > hh) & (reg > 0), 1, np.where((c < ll) & (reg < 0), -1, 0))
            for ksl, trail in itertools.product([1.5, 3.0], [0.0, 1.5, 3.0]):
                ev('m1_donchian', dict(**P0, N=N, ksl=ksl, trail=trail), b, rx, ksl, 0.0, 0, trail)
        # (b) M1 geri cekilme: rejim yukari iken RSI dusuk -> AL (ve tersi), RSI 50'yi gecince ya da max bar sonra cik
        for rr, lo in itertools.product([3, 7, 14], [10, 20, 30]):
            r = rsi(c, rr)
            b = np.where((r < lo) & (reg > 0), 1, np.where((r > 100 - lo) & (reg < 0), -1, 0))
            ex = np.where(reg == 0, 2, np.where(reg > 0, np.where(r > 60, 2, -1), np.where(r < 40, 2, 1)))
            for ksl, maxb in itertools.product([2.0, 4.0], [15, 60]):
                ev('m1_geri', dict(**P0, rr=rr, lo=lo, ksl=ksl, maxb=maxb), b, ex, ksl, 0.0, maxb)
        # (c) rejim yonunde surekli: her M1 kapanista (pozisyon yoksa) gir, TP/SL ATR katlari
        b = np.where(reg > 0, 1, np.where(reg < 0, -1, 0))
        for ksl, tpr in itertools.product([1.0, 2.0, 4.0], [0.5, 1.0, 2.0]):
            ev('m1_surekli', dict(**P0, ksl=ksl, tpr=tpr), b, rx, ksl, tpr, 0)
        print(rn, rk, len(rows), round(time.time() - t0), flush=True)
    R = pd.DataFrame(rows)
    R.to_csv('/tmp/claude-0/s/906187380471/scratchpad/rejim.csv', index=False)
    tr_cols = [f'u{y}' for y in [2022, 2023, 2024]]
    R['min_tr'] = R[tr_cols].min(1); R['tpd_tr'] = R[[f't{y}' for y in [2022, 2023, 2024]]].mean(1)
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
    g = R[(R.cost == COST)]
    print('\nSECIM (2022-2024 her yil artida), islem/gun sirali; 2025, 2026 TEST:')
    s = g[g.min_tr > 0].sort_values('tpd_tr', ascending=False)
    print(s.head(60).to_string())
    print('\nrejim_tut:'); print(g[g.fam == 'rejim_tut'].to_string())
