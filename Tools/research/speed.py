"""Risk yuzdesi buyudukce: 14 kata ulasma sansi / hesabi batirma sansi (gercek islem sirasi + bootstrap)."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, run
df = load('1h'); o, h, l, c = (df[k].values for k in 'ohlc'); idx = df.index
pc = np.roll(c, 1); pc[0] = c[0]; trr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
A = np.nan_to_num(pd.Series(trr).rolling(14).mean().values)
m = pd.Series(c).rolling(50).mean().values; sd = pd.Series(c).rolling(50).std(ddof=0).values
sig = np.where(c > m + 2.5 * sd, 1, np.where(c < m - 2.5 * sd, -1, 0)); ex = np.where(c < m, 1, 0) + np.where(c > m, -1, 0)
tr = run(o, h, l, c, sig.astype(np.int64), ex.astype(np.int64), 1.5 * A, 0.0, A, 0.0, 0, 0.0002, 0.0003 / 24)
ent = tr[:, 0].astype(int); R = tr[:, 3]; stop = 1.5 * A[ent - 1]; t_in = idx[ent]

def path(Rs, stops, bal0, risk):
    bal = bal0; hit = None; ruin = False
    for k in range(len(Rs)):
        lot = max(0.01, np.floor(bal * risk / stops[k] / 0.01) * 0.01)
        bal += Rs[k] * stops[k] * lot
        if bal <= bal0 * 0.1: ruin = True; bal = max(bal, 0); break
        if hit is None and bal >= bal0 * 14: hit = k + 1
    return bal, hit, ruin

BAL0 = 156.0
print('Baslangic %.0f $, BTC min lot 0.01. 12 aylik pencereler (2022-01 .. 2025-11 arasi her ay baslangic)' % BAL0)
print('risk%  | medyan 12 ay sonu | 14x olan | -%90 (batan) | en kotu')
starts = pd.date_range('2022-01-01', '2025-11-01', freq='MS')
for risk in [0.01, 0.02, 0.05, 0.10, 0.20, 0.30]:
    ends = []; hits = 0; ruins = 0
    for s in starts:
        mk = (t_in >= s) & (t_in < s + pd.DateOffset(months=12))
        b, hit, ruin = path(R[mk], stop[mk], BAL0, risk)
        ends.append(b); hits += hit is not None; ruins += ruin
    print('%5.0f  | %10.0f $       | %3d/%d    | %3d/%d       | %.0f $' % (risk * 100, np.median(ends), hits, len(starts), ruins, len(starts), min(ends)))

print('\nBootstrap (islem sirasi karistirilarak 5000 yol, 1 yil ~ 142 islem):')
rng = np.random.default_rng(7); N = 142
for risk in [0.01, 0.02, 0.05, 0.10, 0.20, 0.30]:
    hits = ruins = 0; ends = []
    for _ in range(5000):
        ix = rng.integers(0, len(R), N)
        b, hit, ruin = path(R[ix], stop[ix] * 0 + np.median(stop[t_in >= '2025-12-01']), BAL0, risk)
        hits += hit is not None; ruins += ruin; ends.append(b)
    print('risk %%%2.0f: 1 yilda 14x sansi %%%.1f | hesabi batirma (-%%90) sansi %%%.1f | medyan sonuc %.0f $' % (risk * 100, 100 * hits / 5000, 100 * ruins / 5000, np.median(ends)))

print('\n%1 riskle 14x icin gecen sure (2022-01 baslangic):')
b, hit, ruin = path(R, stop, BAL0, 0.01)
print('  14x islem no:', hit, '->', (t_in[hit - 1].date() if hit else 'ulasmadi'), ' son bakiye %.0f' % b)
