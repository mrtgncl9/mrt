"""Istek: '200 dolar bakiye sabit' ile dene. Her sabah 05:00 UTC (TR 08:00) kasa 200 $: fazlasi cekilir, eksigi eklenir.
Surum 9 (tek atis, stop %0.5, 3 saat bekle), surum 8 (0.80 lot, +400'de dur), surum 7 (200 $'da risk bazli lot = 0.01).
Binance 1 dk / M15, 2022-2026, spread %0.0136, mum ici stop out dahil. Yil yil: cekilen, eklenen, NET."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import hedef_cesur2 as H2
    import gunluk500 as G
H = H2.H
E = np.array([H2.one(di, 0.005, 3, 200.0)[0] for di in range(len(H.d1) - 1)])
pl = E - 200.0; yrs = H2.yrs
def streak(mask):
    m = c = 0
    for x in mask: c = c + 1 if x else 0; m = max(m, c)
    return m
print('SURUM 9 (tek atis) - her gun 200 $')
print(f'{"yil":>5} | {"gun":>4} | {"+400 gun":>8} | {"kasa giden":>10} | {"cekilen":>8} | {"eklenen":>8} | {"NET":>8} | {"en kotu an":>10} | ust uste kayip')
for y in list(range(2022, 2027)) + ['HEPSI']:
    m = np.ones(len(pl), bool) if y == 'HEPSI' else (yrs == y)
    p = pl[m]; cum = np.cumsum(p)
    print(f'{str(y):>5} | {m.sum():4d} | {100*(p >= 399).mean():7.1f}% | {100*(E[m] <= 1).mean():9.1f}% | {p[p > 0].sum():7.0f}$ | {-p[p < 0].sum():7.0f}$ | {p.sum():+7.0f}$ | {cum.min():+9.0f}$ | {streak(E[m] <= 1)} gun')
mon = pd.Series(pl, index=pd.DatetimeIndex(H.days[:-1].astype('datetime64[ns]'))).resample('MS').sum()
print(f'  aylik NET: kar eden ay {int((mon > 0).sum())}/{len(mon)}, en iyi ay {mon.max():+.0f} $, en kotu ay {mon.min():+.0f} $, ortalama ay {mon.mean():+.0f} $')

for name, L, tgt in [('SURUM 8 (0.80 lot, +400 de dur)', 0.80, 400.0), ('SURUM 7 (200 $ da 0.01 lot)', 0.01, 0.0)]:
    print(f'\n{name} - her gun 200 $')
    print(f'{"yil":>5} | {"gun":>4} | {"+400 gun":>8} | {"kasa giden":>10} | {"cekilen":>8} | {"eklenen":>8} | {"NET":>8} | {"en kotu an":>10} | ust uste kayip')
    tot = dict(days=0, wd=0, dep=0, net=0, big=0, blown=0)
    for y in range(2022, 2027):
        st, en = (f'{y}-02-01' if y == 2022 else f'{y}-01-01'), (f'{y+1}-01-01' if y < 2026 else '2026-12-01')
        r = G.sim(L, st, en, tgt, 400.0)
        dep = r['dep'] - 200                                 # ilk 200 $ kasa, ek degil
        for k in tot: tot[k] += (dep if k == 'dep' else r[k])
        print(f'{y:>5} | {r["days"]:4d} | {100*r["big"]/r["days"]:7.1f}% | {100*r["blown"]/r["days"]:9.1f}% | {r["wd"]:7.0f}$ | {dep:7.0f}$ | {r["net"]:+7.0f}$ | {r["worst"]:+9.0f}$ | {r["streak"]} gun')
    print(f'HEPSI | {tot["days"]:4d} | {100*tot["big"]/tot["days"]:7.1f}% | {100*tot["blown"]/tot["days"]:9.1f}% | {tot["wd"]:7.0f}$ | {tot["dep"]:7.0f}$ | {tot["net"]:+7.0f}$ |')
