"""Surum 7 adayi: A) bot 4 + 1 piramit (+1R'de ek 0.01)  B) M15 hizli hareket takibi (k=3, 1 saat, stop 2xATR). Ayri pozisyonlar.
0.01 lot birimlerle $; maliyet stresi; rastgele giris kontrolu; 124.82 $ ile hesap simulasyonu (birim 0.01 lot, sabit)."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import research3 as R3
from engine import run
import mtfsearch as S
P = R3.P; HOLD = 0.0003
df, o, h, l, c, A, T = S.build('15min'); idx = df.index
hh = np.roll(pd.Series(h).rolling(40).max().values, 1); ll = np.roll(pd.Series(l).rolling(40).min().values, 1)
SIG_A = np.nan_to_num(S.filt(np.where(c > hh, 1, np.where(c < ll, -1, 0)), T['h1ema'])).astype(np.int64)
pc = np.roll(c, 1); pc[0] = c[0]; r = np.log(c / pc); sd = pd.Series(r).rolling(30 * 96).std().values
SIG_B = np.nan_to_num(np.where(r > 3.0 * sd, 1, np.where(r < -3.0 * sd, -1, 0))).astype(np.int64); SIG_B[:31 * 96] = 0
Z = np.zeros(len(c), np.int64)

def legA(cost, sig=SIG_A):
    t = R3.pyr(o, h, l, c, sig, np.nan_to_num(3 * A), 6.0, A, cost, HOLD * 15 / 1440, 1, 1.0)
    return pd.DataFrame({'t': idx[t[:, 0].astype(int)], 'usd': t[:, 1], 'leg': 'A'})
def legB(cost, sig=SIG_B):
    t = run(o, h, l, c, sig, Z, np.nan_to_num(2 * A), 0.0, A, 0.0, 4, cost, HOLD * 15 / 1440)
    e = t[:, 0].astype(int)
    return pd.DataFrame({'t': idx[e], 'usd': t[:, 3] * 2 * A[e - 1] * 0.01, 'leg': 'B'})
def line(d, a, b):
    d = d[(d.t >= a) & (d.t < b)].sort_values('t'); u = d.usd.values; eq = np.cumsum(u)
    dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq) if len(u) else 0
    return f'{u.sum():+6.0f}$ PF{u[u > 0].sum() / max(1e-9, -u[u < 0].sum()):5.2f} dd{dd:4.0f}$ n{len(u)}'

for cost in [0.000136, 0.0003, 0.0005]:
    a, b = legA(cost), legB(cost); ab = pd.concat([a, b])
    print(f'\nmaliyet %{cost*100:.4f}')
    for name, d in [('A bot4+piramit', a), ('B hizli hareket', b), ('A+B BIRLIKTE', ab)]:
        yrs = ' '.join(f'{d[(d.t >= f"{y}-01-01") & (d.t < f"{y+1}-01-01")].usd.sum():+5.0f}' for y in range(2022, 2027))
        print(f'  {name:16s} | ' + ' | '.join(line(d, s, e) for _, s, e in P) + f' | yillar {yrs}')
print(f'\ngunde islem: A {len(legA(0.000136)) / 1795:.2f}, B {len(legB(0.000136)) / 1795:.2f}')
# rastgele giris kontrolu (B ayagi): ayni sikilikta rastgele yon/zaman
rng = np.random.default_rng(7); p = (SIG_B != 0).mean(); pfs = []
for _ in range(20):
    rs = np.where(rng.random(len(c)) < p, rng.choice([-1, 1], len(c)), 0).astype(np.int64)
    u = legB(0.000136, rs).usd.values; pfs.append(u[u > 0].sum() / -u[u < 0].sum())
ub = legB(0.000136).usd.values
print(f'rastgele giris (B ayagi, 20 deneme): PF ort {np.mean(pfs):.2f}, en iyi {np.max(pfs):.2f}  <-> strateji {ub[ub > 0].sum() / -ub[ub < 0].sum():.2f}')
# hesap simulasyonu: 124.82 $, her birim 0.01 lot
ab = pd.concat([legA(0.000136), legB(0.000136)]).sort_values('t')
for st in ['2025-09-01', '2026-01-01', '2026-06-01']:
    d = ab[ab.t >= st]; eq = 124.82 + d.usd.cumsum().values
    peak = np.maximum.accumulate(np.concatenate([[124.82], eq]))[1:]; mdd = np.max(1 - eq / peak)
    print(f'124.82 $ ile {st[:7]} baslangic -> {eq[-1]:.0f} $  max dusus %{mdd*100:.0f}  en dusuk {eq.min():.0f} $  islem {len(d)}')
