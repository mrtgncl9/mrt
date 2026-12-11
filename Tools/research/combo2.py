"""Surum 7: A) bot 4 + 1 piramit (+1R'de ek, stop basa basa)  B) M15 hizli hareket takibi. Hesap simulasyonu (risk bazli lot)."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo as C
R3 = C.R3; o, h, l, c, A, idx = C.o, C.h, C.l, C.c, C.A, C.idx; P = C.P
def legA(cost, be, maxadd=1):
    t = R3.pyr(o, h, l, c, C.SIG_A, np.nan_to_num(3 * A), 6.0, A, cost, C.HOLD * 15 / 1440, maxadd, 1.0, be)
    e = t[:, 0].astype(int)
    return pd.DataFrame({'t': idx[e], 'usd': t[:, 1], 'risk': 3 * A[e - 1] * 0.01, 'leg': 'A'})
def legB(cost):
    d = C.legB(cost); e = np.searchsorted(idx, d.t.values)
    d['risk'] = 2 * A[e - 1] * 0.01; return d
for cost in [0.000136, 0.0003]:
    print(f'\nmaliyet %{cost*100:.4f} (0.01 lot birimleri)')
    for name, d in [('A piramit (stop uzakta)', legA(cost, False)), ('A piramit (stop basa bas)', legA(cost, True)),
                    ('A piramitsiz (surum 4)', legA(cost, False, 0)), ('B hizli hareket', legB(cost)),
                    ('A(basa bas)+B', pd.concat([legA(cost, True), legB(cost)]))]:
        yrs = ' '.join(f'{d[(d.t >= f"{y}-01-01") & (d.t < f"{y+1}-01-01")].usd.sum():+5.0f}' for y in range(2022, 2027))
        print(f'  {name:26s} | ' + ' | '.join(C.line(d, s, e) for _, s, e in P) + f' | yillar {yrs}')

def account(d, bal0, start, risk, cap):
    d = d[d.t >= start].sort_values('t'); bal = bal0; peak = bal0; mdd = 0; low = bal0; n = sk = 0
    for u, rk in zip(d.usd.values, d.risk.values):         # rk: 0.01 lotta stop riski ($)
        lot_units = np.floor(bal * risk / rk) if rk > 0 else 0   # 0.01'lik birim sayisi
        if lot_units < 1:
            if rk / bal > cap: sk += 1; continue
            lot_units = 1
        bal += u * lot_units; n += 1; peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak); low = min(low, bal)
        if bal <= 0: break
    return bal, mdd, low, n, sk
print('\nHESAP SIMULASYONU (124.82 $, %1 risk, min lot riski en fazla cap; maliyet %0.0136)')
for name, d in [('surum 4 (A piramitsiz)', legA(0.000136, False, 0)), ('surum 7 (A basa bas + B)', pd.concat([legA(0.000136, True), legB(0.000136)]))]:
    for cap in [0.05, 0.08]:
        out = []
        for st in ['2022-01-01', '2025-09-01', '2026-01-01', '2026-06-01']:
            b, mdd, low, n, sk = account(d, 124.82, st, 0.01, cap)
            out.append(f'{st[:7]}: {b:7.0f}$ DD%{mdd*100:.0f} dip {low:4.0f}$ atla {sk}')
        print(f'  {name:26s} cap%{cap*100:.0f} | ' + ' | '.join(out))
