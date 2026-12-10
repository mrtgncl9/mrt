import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1search as M
from engine import run, stats
o, h, l, c, idx, A = M.o, M.h, M.l, M.c, M.idx, M.A
def donch(N, ksl, trail, sp):
    hh = np.roll(M.roll_max(h, N), 1); ll = np.roll(M.roll_min(l, N), 1)
    sig = np.nan_to_num(M.filt(np.where(c > hh, 1, np.where(c < ll, -1, 0)), 'h1bb')).astype(np.int64)
    return run(o, h, l, c, sig, np.zeros(len(c), np.int64), ksl * A, trail, A, 0.0, 0, sp, M.HOLD_BAR)
def sim(tr, ksl, start, end, bal0, risk=0.01, maxrisk=0.05):
    ent = tr[:, 0].astype(int); t = idx[ent]; m = (t >= pd.Timestamp(start)) & (t < pd.Timestamp(end))
    bal = bal0; peak = bal0; mdd = 0; n = 0; months = {}
    for k in np.where(m)[0]:
        sd = ksl * A[ent[k] - 1]; lot = np.floor(bal * risk / sd / 0.01) * 0.01
        if lot < 0.01:
            if 0.01 * sd / bal > maxrisk: continue
            lot = 0.01
        bal += tr[k, 3] * sd * lot; n += 1; peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak)
        months[t[k].strftime('%Y-%m')] = bal
        if bal <= 0: break
    return bal, mdd, n, months
for N, ksl, tr_ in [(20, 3, 3), (30, 4, 4)]:
    for sp in [0.0001, 0.00013, 0.0002]:
        tr = donch(N, ksl, tr_, sp)
        print(f'\nN={N} stop/trail={ksl}xATR  spread %{sp*100:.3f}  gunluk islem ~{len(tr)/1795:.1f}')
        for st, en in [('2022-01-01', '2027-01-01'), ('2025-01-01', '2026-01-01'), ('2025-09-01', '2026-12-01'), ('2026-01-01', '2026-12-01')]:
            b, mdd, n, mo = sim(tr, ksl, st, en, 156.0)
            vals = np.array(list(mo.values())); pos_m = np.mean(np.diff(np.concatenate([[156.0], vals])) > 0) * 100
            print(f'   {st}..{en}: 156$ -> {b:8.0f}$  maxDD %{mdd*100:4.1f}  islem {n}  karli ay %{pos_m:.0f}')
