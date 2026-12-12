"""Istek (12 Aralik 2026): "Bu surumu (18) lotu yuksek sekilde gunluk kazanc ne?"
EA'nin satir satir kopyasi (v18_kopya.run_ea) ile, %5 risk siniri KAPALI (yuksek lot icin InpMaxRiskPct = 0):
A) Yeterli sermayeyle gunluk sonuc (0.01 lot, lotla dogrusal buyur): ortalama, medyan gun, kotu gun, dusus.
B) 200 $ GERCEK hesap, 57 ay basi baslangic: lot 0.02 .. 0.50, limit 2 ve 9.
C) Her sabah 200 $ (08:00 TR; fazlasi cekilir, biterse 200 $ eklenir)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v18_kopya as V

S0, E0 = '2022-03-01', '2026-12-01'
ND = (pd.Timestamp(E0) - pd.Timestamp(S0)).days

if __name__ == '__main__':
    print('A) YETERLI SERMAYE, 0.01 lot (BTC 47 000 $ olcekli), 2022-03 .. 2026-11, her gun (islemsiz gunler 0):')
    for mo in [2, 9]:
        lg = []
        V.run_ea(S0, E0, mo, 0.0, 0.01, 1e9, log=lg)
        s = pd.Series([v for _, v in lg], index=pd.DatetimeIndex([t for t, _ in lg]))
        d = s.resample('D').sum().reindex(pd.date_range(S0, '2026-11-30', freq='D'), fill_value=0.0)
        eq = d.cumsum(); dd = (eq.cummax() - eq).max(); w30 = d.rolling(30).sum().min()
        print(f'  limit {mo}: ort {d.mean():+.2f} $/gun, medyan gun {d.median():+.2f} $, arti gun %{100*(d>0).mean():.0f}, '
              f'en kotu gun {d.min():+.0f} $, en iyi gun {d.max():+.0f} $, en kotu 30 gun {w30:+.0f} $, zirveden dusus {dd:.0f} $, '
              f'gunde {len(lg)/ND:.1f} islem', flush=True)
        for L in [0.05, 0.10, 0.20, 0.50, 1.00]:
            k = L / 0.01
            print(f'     lot {L:.2f}: ort {d.mean()*k:+7.0f} $/gun | en kotu gun {d.min()*k:+7.0f} $ | en kotu 30 gun {w30*k:+8.0f} $ | '
                  f'dusus {dd*k:7.0f} $ | +400 $ ustu gun %{100*(d*k>=400).mean():.1f}', flush=True)

    months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
    print('\nB) 200 $ GERCEK HESAP (para eklenmez), risk siniri KAPALI, 57 ay basi baslangic -> 2026-12-01:')
    for mo in [2, 9]:
        for L in [0.02, 0.05, 0.10, 0.20, 0.50]:
            R = [V.run_ea(m, E0, mo, 0.0, L, 200.0) for m in months]
            dead = [(x['low_t'] - pd.Timestamp(m)).total_seconds() / 86400 for x, m in zip(R, months) if x['dead']]
            alive = [x['bal'] for x in R if not x['dead']]
            R7 = [V.run_ea(m, str((pd.Timestamp(m) + pd.Timedelta(days=7)).date()), mo, 0.0, L, 200.0) for m in months]
            b7 = np.array([x['bal'] for x in R7])
            print(f'  limit {mo} lot {L:.2f}: SIFIRLANAN {len(dead)}/57' + (f' (medyan {np.median(dead):.1f} gunde)' if dead else '') +
                  (f' | batmayan {len(alive)}: son medyan {np.median(alive):.0f} $' if alive else '') +
                  f' | 1 hafta sonra: medyan {np.median(b7):.0f} $, 600 $ ustu {(b7>=600).sum()}/57, sifir {(b7<=0).sum()}/57', flush=True)

    print('\nC) HER SABAH 200 $ (08:00 TR), risk siniri KAPALI, 2022-03 .. 2026-11:')
    for mo in [2, 9]:
        for L in [0.05, 0.10, 0.20, 0.50]:
            x = V.run_ea(S0, E0, mo, 0.0, L, 200.0, reset=True)
            dy = x['days']
            print(f'  limit {mo} lot {L:.2f}: gun {len(dy)} | 200 $ biten gun %{100*(dy<=-200).mean():.0f} | karli gun %{100*(dy>0).mean():.0f} | '
                  f'+400 $ ustu gun %{100*(dy>=400).mean():.1f} | ort gun {dy.mean():+.1f} $ | eklenen {x["dep"]:.0f} $, cekilen {x["wd"]:.0f} $, '
                  f'NET {x["net"]:+.0f} $', flush=True)
