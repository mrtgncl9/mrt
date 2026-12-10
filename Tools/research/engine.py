"""Bar tabanli backtest motoru (numba). Sinyal bar kapanisinda, giris sonraki bar acilisinda.
PnL R cinsinden (R = girisle stop arasindaki fiyat riski). Maliyet: spread (fiyatin orani) + gunluk tutma maliyeti."""
import os
import numpy as np, pandas as pd
from numba import njit

def load(tf):
    df = pd.read_pickle(os.environ.get('BTC1M', 'btc1m.pkl'))
    if tf != '1min':
        df = df.resample(tf).agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    return df

def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values

def atr(h, l, c, n):
    pc = np.roll(c, 1); pc[0] = c[0]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr).ewm(alpha=1.0 / n, adjust=False).mean().values

def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1.0 / n, adjust=False).mean().values
    return 100 - 100 / (1 + up / np.maximum(dn, 1e-12))

@njit(cache=True)
def run(o, h, l, c, sig, exitsig, stopd, trail_k, atrv, tp_r, max_bars, spread, hold_cost_bar):
    """sig: +1/-1 giris sinyali (i kapanisinda), exitsig: +1 = long kapat, -1 = short kapat, 2 = ikisi.
    stopd: giristeki stop mesafesi (fiyat). trail_k>0: ATR*k chandelier trailing.
    Donus: her islem icin (giris_idx, cikis_idx, yon, R, fiyat_getiri)"""
    n = len(c)
    out = np.zeros((n, 5))
    k = 0
    pos = 0; ep = 0.0; sl = 0.0; tp = 0.0; risk = 0.0; ei = 0; ext = 0.0
    i = 0
    while i < n - 1:
        if pos == 0:
            if sig[i] != 0 and stopd[i] > 0:
                pos = sig[i]; ei = i + 1; ep = o[i + 1]; risk = stopd[i]
                sl = ep - pos * risk
                tp = ep + pos * risk * tp_r if tp_r > 0 else 0.0
                ext = ep
                i += 1
                continue
            i += 1
            continue
        # pozisyon acik, bar i icinde cikis kontrolu
        xp = 0.0; done = False
        if pos == 1:
            if o[i] <= sl: xp = o[i]; done = True
            elif l[i] <= sl: xp = sl; done = True
            elif tp > 0 and h[i] >= tp: xp = tp if o[i] < tp else o[i]; done = True
        else:
            if o[i] >= sl: xp = o[i]; done = True
            elif h[i] >= sl: xp = sl; done = True
            elif tp > 0 and l[i] <= tp: xp = tp if o[i] > tp else o[i]; done = True
        if not done:
            # kapanista: trailing guncelle, cikis sinyali / max bar -> sonraki acilista cik
            if trail_k > 0:
                if pos == 1:
                    ext = max(ext, c[i]); ns = ext - trail_k * atrv[i]
                    if ns > sl: sl = ns
                else:
                    ext = min(ext, c[i]); ns = ext + trail_k * atrv[i]
                    if ns < sl: sl = ns
            xs = exitsig[i]
            if (xs == 2 or (xs == 1 and pos == 1) or (xs == -1 and pos == -1) or
                    (max_bars > 0 and i - ei + 1 >= max_bars) or sig[i] == -pos):
                xp = o[i + 1]; done = True; i += 1
        if done:
            bars = i - ei + 1
            pnl = pos * (xp - ep) - spread * ep - hold_cost_bar * ep * bars
            out[k, 0] = ei; out[k, 1] = i; out[k, 2] = pos
            out[k, 3] = pnl / risk; out[k, 4] = pnl / ep
            k += 1
            pos = 0
            continue
        i += 1
    return out[:k]

def stats(tr, idx, start, end):
    """tr: run ciktisi, idx: bar zamanlari. [start,end) donemindeki girisler."""
    t = idx[tr[:, 0].astype(int)]
    m = (t >= pd.Timestamp(start)) & (t < pd.Timestamp(end))
    r = tr[m, 3]
    if len(r) == 0:
        return dict(n=0, expR=0.0, pf=0.0, totR=0.0, ddR=0.0, win=0.0)
    eq = np.cumsum(r); dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq)
    gw = r[r > 0].sum(); gl = -r[r < 0].sum()
    return dict(n=int(len(r)), expR=round(float(r.mean()), 3), pf=round(float(gw / gl) if gl > 0 else 99.0, 2),
                totR=round(float(r.sum()), 1), ddR=round(float(dd), 1), win=round(100 * float((r > 0).mean()), 1))
