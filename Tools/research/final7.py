"""Surum 7 son kontrol: EA ile ayni tasarim. A) surum 4 (piramitsiz)  B) M15 hizli hareket (k=3, 4 mum, stop 2xATR).
0.01 lot birimlerle $, yillar, maliyet stresi ve 124.82 $ hesap simulasyonu (%1 risk, min lot riski en fazla %8)."""
import os, sys, io, contextlib
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo2 as K
C = K.C
for cost in [0.000136, 0.0003, 0.0005]:
    a, b = K.legA(cost, False, 0), K.legB(cost); ab = pd.concat([a, b])
    print(f'\nmaliyet %{cost*100:.4f} (0.01 lot birimleri)')
    for name, d in [('A trend (surum 4)', a), ('B hizli hareket', b), ('SURUM 7 = A+B', ab)]:
        yrs = ' '.join(f'{d[(d.t >= f"{y}-01-01") & (d.t < f"{y+1}-01-01")].usd.sum():+5.0f}' for y in range(2022, 2027))
        print(f'  {name:18s} | ' + ' | '.join(C.line(d, s, e) for _, s, e in C.P) + f' | yillar {yrs}')
a, b = K.legA(0.000136, False, 0), K.legB(0.000136)
print(f'\ngunde islem: A {len(a) / 1795:.2f}  B {len(b) / 1795:.2f}  toplam {(len(a) + len(b)) / 1795:.2f}')
print('\nHESAP SIMULASYONU (124.82 $, %1 risk, cap %8, maliyet %0.0136)')
for name, d in [('surum 4', a), ('surum 7', pd.concat([a, b]))]:
    out = []
    for st in ['2022-01-01', '2025-09-01', '2026-01-01', '2026-06-01']:
        bal, mdd, low, n, sk = K.account(d, 124.82, st, 0.01, 0.08)
        out.append(f'{st[:7]}: {bal:6.0f}$ DD%{mdd*100:.0f} dip {low:4.0f}$')
    print(f'  {name:8s} | ' + ' | '.join(out))
