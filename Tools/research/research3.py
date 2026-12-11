"""1) H1 / M15 'buyuk hareketi takip et' (burst momentum) dayaniklilik izgarasi.
2) Bot 4'e piramit: trend lehine gidince ayni yonde ek 0.01 lot (stop ortak)."""
import os, sys, itertools
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, run, stats
import mtfsearch as S
COST = 0.000136; HOLD = 0.0003
P = [('2022-24', '2022-01-01', '2024-07-01'), ('2024-25', '2024-07-01', '2025-09-01'), ('2025-26', '2025-09-01', '2026-12-01')]
pd.set_option('display.width', 220); pd.set_option('display.max_rows', 200)

def atr(h, l, c, n=14):
    pc = np.roll(c, 1); pc[0] = c[0]
    return pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).rolling(n).mean().values

def burst(tf, mins, ks, holds, stops, cost=COST):
    D = load(tf); o, h, l, c = (D[k].values for k in 'ohlc'); A = atr(h, l, c)
    pc = np.roll(c, 1); pc[0] = c[0]; r = np.log(c / pc); sd = pd.Series(r).rolling(int(30 * 1440 / mins)).std().values
    rows = []
    for k, hold, st in itertools.product(ks, holds, stops):
        sig = np.nan_to_num(np.where(r > k * sd, 1, np.where(r < -k * sd, -1, 0))).astype(np.int64); sig[:int(31 * 1440 / mins)] = 0
        t = run(o, h, l, c, sig, np.zeros(len(c), np.int64), np.nan_to_num(st * A), 0.0, np.nan_to_num(A), 0.0, hold, cost, HOLD * mins / 1440)
        row = dict(tf=tf, k=k, tut_bar=hold, stop=st, gunde=round(len(t) / 1795, 2))
        for p, s, e in P: row[p] = stats(t, D.index, s, e)['pf']
        rows.append(row)
    return pd.DataFrame(rows), D, (o, h, l, c, A, r, sd)

R1, H, _ = burst('1h', 60, [2.0, 2.5, 3.0, 3.5], [2, 3, 4, 6], [2.0, 3.0, 4.0])
ok = (R1['2022-24'] > 1) & (R1['2024-25'] > 1) & (R1['2025-26'] > 1)
print(f'H1 BURST: {len(R1)} ayar, uc donemde karli {ok.sum()}')
print(R1.pivot_table(index=['k'], columns=['tut_bar'], values='2022-24', aggfunc='median').round(2).to_string())
print(R1[ok].sort_values('2022-24', ascending=False).head(12).to_string(index=False))
R2, M15, _ = burst('15min', 15, [2.5, 3.0, 3.5, 4.0], [4, 8, 16], [2.0, 3.0, 4.0])
ok2 = (R2['2022-24'] > 1) & (R2['2024-25'] > 1) & (R2['2025-26'] > 1)
print(f'\nM15 BURST: {len(R2)} ayar, uc donemde karli {ok2.sum()}')
print(R2.sort_values('2022-24', ascending=False).head(10).to_string(index=False))

# ---------- 2) piramit (bot 4)
@njit(cache=True)
def pyr(o, h, l, c, sig, stopd, trail_k, atrv, cost, hold_bar, maxadd, addk, be=False):
    n = len(c); out = np.zeros((n, 3)); k = 0
    pos = 0; sl = 0.0; R = 0.0; ext = 0.0; ep0 = 0.0; ei = 0
    eps = np.zeros(10); nu = 0; pend = False
    i = 0
    while i < n - 1:
        if pos == 0:
            if sig[i] != 0 and stopd[i] > 0:
                pos = sig[i]; ei = i + 1; ep0 = o[i + 1]; R = stopd[i]; sl = ep0 - pos * R; ext = ep0
                eps[0] = ep0; nu = 1; pend = False
            i += 1; continue
        if pend:                               # onceki kapanista ek sinyal -> bu acilista ekle
            eps[nu] = o[i]; nu += 1; pend = False
            if be:                             # ekleyince stop ilk girise (basa bas)
                if pos == 1 and sl < ep0: sl = ep0
                if pos == -1 and sl > ep0: sl = ep0
        xp = 0.0; done = False
        if pos == 1:
            if o[i] <= sl: xp = o[i]; done = True
            elif l[i] <= sl: xp = sl; done = True
        else:
            if o[i] >= sl: xp = o[i]; done = True
            elif h[i] >= sl: xp = sl; done = True
        if not done:
            if pos == 1:
                ext = max(ext, c[i]); ns = ext - trail_k * atrv[i]
                if ns > sl: sl = ns
            else:
                ext = min(ext, c[i]); ns = ext + trail_k * atrv[i]
                if ns < sl: sl = ns
            if nu - 1 < maxadd and pos * (c[i] - ep0) >= addk * R * nu:
                pend = True
            if sig[i] == -pos:
                xp = o[i + 1]; done = True; i += 1
        if done:
            bars = i - ei + 1; usd = 0.0
            for u in range(nu):
                usd += (pos * (xp - eps[u]) - cost * eps[u] - hold_bar * eps[u] * bars) * 0.01
            out[k, 0] = ei; out[k, 1] = usd; out[k, 2] = nu; k += 1
            pos = 0; pend = False
            continue
        i += 1
    return out[:k]

B = S.build('15min'); df, o, h, l, c, A, T = B
hh = np.roll(pd.Series(h).rolling(40).max().values, 1); ll = np.roll(pd.Series(l).rolling(40).min().values, 1)
sig = np.nan_to_num(S.filt(np.where(c > hh, 1, np.where(c < ll, -1, 0)), T['h1ema'])).astype(np.int64)
print('\nBOT 4 + PIRAMIT (0.01 lot birimler, $; maks ek / ek araligi R cinsinden)')
for maxadd, addk in [(0, 1.0), (1, 1.0), (2, 1.0), (1, 2.0), (2, 2.0), (3, 1.5)]:
    t = pyr(o, h, l, c, sig, np.nan_to_num(3 * A), 6.0, A, COST, HOLD * 15 / 1440, maxadd, addk)
    tt = df.index[t[:, 0].astype(int)]; out = []
    for p, s, e in P:
        u = t[(tt >= s) & (tt < e), 1]; eq = np.cumsum(u); dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq)
        out.append(f'{u.sum():+6.0f}$ PF{u[u>0].sum()/-u[u<0].sum():5.2f} dd{dd:4.0f}$')
    yrs = '  '.join(f'{t[(tt >= f"{y}-01-01") & (tt < f"{y+1}-01-01"), 1].sum():+5.0f}' for y in range(2022, 2027))
    print(f'  ek {maxadd} @ {addk:.1f}R | ' + ' | '.join(out) + f' | yillar {yrs}')
