"""cok_islem.py devami: TEMEL (surum 14 + H1 bant rejimi) + SECILEN 5 kol = surum 18 adayi.
1) 0.01 lot: aylik, en kotu gun, zirveden dusus.
2) 200 $ GERCEK hesap (para eklenmez), her ay basi baslangic, lot = max(L, %1 risk lotu), YOL BAZLI (ultra.sim).
3) Her sabah 200 $ (fazlasi cekilir / eksigi eklenir) ile ayni lotlar."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cok_islem as K
U, Y = K.U, K.Y

SECILEN = ['M15 bant(50,2.5)', 'M15 bant(30,2.0)', 'M15 bant(100,2.0)', 'M15 donchian(20) stop3.0 iz6.0', 'M15 EMA 9/21 kesisim']

def build(cost):
    d = [Y.rules('h1bb', True, cost)]
    for name, x in K.cand_m15(cost):
        if name in SECILEN: d.append(x.assign(leg=name))
    return pd.concat(d).sort_values('ei').reset_index(drop=True)

if __name__ == '__main__':
    D = build(U.COST)
    t = U.idx[D.ei.values]; usd = pd.Series(D.ret.values * D.ep.values * 0.01, index=t)
    mo = usd.resample('MS').sum(); dy = usd.resample('D').sum()
    eq = usd.sort_index().cumsum(); dd = (eq.cummax() - eq).max()
    print(f'0.01 lot: gunde {len(D)/K.ND:.1f} islem, kazanan islem %{100*(D.ret>0).mean():.0f}, arti ay {(mo>0).sum()}/{len(mo)}, '
          f'arti gun %{100*(dy>0).mean():.0f}, en kotu gun {dy.min():+.0f}$, en iyi gun {dy.max():+.0f}$, zirveden en buyuk dusus {dd:.0f}$')
    print('  aylik:', ' '.join(f'{d:%y%m}:{v:+.0f}' for d, v in mo.items()))
    months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
    print(f'\n200 $ GERCEK HESAP, {len(months)} ay basi baslangic -> 2026-12-01 (lot = max(L, %1 risk lotu))')
    for L in [0.01, 0.02, 0.03, 0.05, 0.10, 0.20]:
        R = [U.sim(D, m, '2026-12-01', L) for m in months]
        dead = [(x['dead_at'] - pd.Timestamp(m)).days for x, m in zip(R, months) if x['dead_at'] is not None]
        alive = [x['bal'] for x in R if x['dead_at'] is None]
        R1 = [U.sim(D, m, str((pd.Timestamp(m) + pd.offsets.MonthBegin(1)).date()), L) for m in months]
        m1 = [x['bal'] for x in R1]
        print(f'  L={L:.2f}: batan {len(dead)}/{len(R)}' + (f' (medyan {np.median(dead):.0f} gun)' if dead else '') +
              (f' | batmayan son bakiye medyan {np.median(alive):.0f}$ (min {min(alive):.0f})' if alive else '') +
              f' | 1 AY sonra bakiye medyan {np.median(m1):.0f}$, 200$ alti {sum(v < 200 for v in m1)}/{len(m1)}, sifir {sum(v <= 0 for v in m1)}')
    print('\nHER SABAH 200 $ (08:00 TR), 2022-02 .. 2026-11')
    for L in [0.02, 0.05, 0.10, 0.20]:
        x = U.sim(D, '2022-02-01', '2026-12-01', L, reset=True)
        print(f'  L={L:.2f}: biten gun %{100*x["blown"]/x["days"]:.0f}, karli gun %{100*x["win"]/x["days"]:.0f}, +400$ gun %{100*x["big"]/x["days"]:.1f}, '
              f'NET {x["net"]:+.0f}$ (eklenen {x["dep"]:.0f}$) | yillar ' + ' '.join(f'{v:+.0f}' for v in x['yrs']))
