"""Secilen orta hiz botu (M15 Donchian(40), H1 EMA50 yonunde, stop 3xATR, iz 6xATR) icin tam test bataryasi."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mtfsearch as S
from engine import run, stats
TF, N, KSL, TRAIL = '15min', 40, 3.0, 6.0
df, o, h, l, c, A, T = S.build(TF); idx = df.index
HB = S.HOLD_DAY * S.TFMIN[TF] / 1440.0
hh = np.roll(pd.Series(h).rolling(N).max().values, 1); ll = np.roll(pd.Series(l).rolling(N).min().values, 1)
SIG = np.nan_to_num(S.filt(np.where(c > hh, 1, np.where(c < ll, -1, 0)), T['h1ema'])).astype(np.int64)
Z = np.zeros(len(c), np.int64)
def bt(cost, sig=SIG): return run(o, h, l, c, sig, Z, np.nan_to_num(KSL * A), TRAIL, A, 0.0, 0, cost, HB)

print('1) DONEMLER (maliyet %0.03)')
tr = bt(0.0003)
for nm, a, b in S.P:
    s = stats(tr, idx, a, b); print(f"   {nm:5s} islem {s['n']:4d} kazanma %{s['win']:.0f} PF {s['pf']:.2f} toplam {s['totR']:+.0f}R maxDD {s['ddR']:.0f}R")
print('2) YILLAR (maliyet %0.03)')
for y in range(2022, 2027):
    s = stats(tr, idx, f'{y}-01-01', f'{y+1}-01-01'); print(f"   {y}: islem {s['n']:4d} PF {s['pf']:.2f} toplam {s['totR']:+.0f}R")
print('3) MALIYET STRESI (tum donem)')
for cost in [0.0001, 0.0002, 0.0003, 0.0004, 0.0005, 0.0006, 0.0008]:
    s = stats(bt(cost), idx, '2022-01-01', '2027-01-01'); print(f"   %{cost*100:.2f} (~{cost*60000:.0f}$): PF {s['pf']:.2f} toplam {s['totR']:+.0f}R")
print('4) RASTGELE GIRIS KONTROLU (ayni sayida, ayni stop/iz; 20 deneme, maliyet %0.03)')
rng = np.random.default_rng(1); pfs = []
p = (SIG != 0).mean()
for _ in range(20):
    rs = np.where(rng.random(len(c)) < p, rng.choice([-1, 1], len(c)), 0).astype(np.int64)
    pfs.append(stats(bt(0.0003, rs), idx, '2022-01-01', '2027-01-01')['pf'])
print(f'   rastgele PF ortalama {np.mean(pfs):.2f} (en iyi {np.max(pfs):.2f})  <-> strateji {stats(tr, idx, "2022-01-01", "2027-01-01")["pf"]:.2f}')
print('5) STOP BUYUKLUGU (2026, 3xATR M15, $)')
a26 = (KSL * A)[(idx >= '2026-01-01')]
print(f'   medyan {np.median(a26):.0f}$  %10 {np.percentile(a26, 10):.0f}$  %90 {np.percentile(a26, 90):.0f}$  -> 0.01 lotta zarar medyan {np.median(a26)*0.01:.2f}$')

def sim(tr, start, end, bal0, risk, maxrisk=0.05):
    ent = tr[:, 0].astype(int); t = idx[ent]; m = (t >= pd.Timestamp(start)) & (t < pd.Timestamp(end))
    bal = bal0; peak = bal0; mdd = 0; n = 0
    for k in np.where(m)[0]:
        sd = KSL * A[ent[k] - 1]; lot = np.floor(bal * risk / sd / 0.01) * 0.01
        if lot < 0.01:
            if 0.01 * sd / bal > maxrisk: continue
            lot = 0.01
        bal += tr[k, 3] * sd * lot; n += 1; peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak)
        if bal <= 0: break
    return bal, mdd, n
print('6) DOLAR SIMULASYONU (min lot 0.01, maks min-lot riski %5)')
for cost in [0.0002, 0.0003]:
    trc = bt(cost)
    for bal0, risk in [(156.0, 0.01), (156.0, 0.02), (1000.0, 0.01)]:
        out = []
        for st, en in [('2022-01-01', '2027-01-01'), ('2025-01-01', '2026-01-01'), ('2025-09-01', '2026-12-01'), ('2026-01-01', '2026-12-01')]:
            b, mdd, n = sim(trc, st, en, bal0, risk); out.append(f'{st[:7]}: {b:7.0f}$ DD%{mdd*100:.0f}')
        print(f'   maliyet %{cost*100:.2f} {bal0:.0f}$ risk %{risk*100:.0f} | ' + ' | '.join(out))
