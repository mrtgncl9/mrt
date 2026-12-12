"""Istek (12 Aralik 2026): "Gunluk kazanc en az 200 dolar olmali".
Surum 18 kurallari (EA kopyasi v18_kopya.run_ea) + GUNLUK HEDEF: varlik gun basi + 200 $ olunca hepsi kapanir, ertesi
08:00 TR'ye kadar islem yok; her 08:00 TR'de acik pozisyonlar kapanir. Risk siniri kapali (yuksek lot).
1) Her sabah 200 $ (fazlasi cekilir, biterse 200 $ eklenir): +200 $ gun orani, biten gun, ortalama gun.
2) 200 $ GERCEK hesap (para eklenmez), 57 ay basi baslangic: kac tanesi sifirlandi, ne kadar surede, kac gun +200 $.
3) Ortalama gunde 200 $ icin gereken sermaye: 100 000 $ hesap, 1.0 lot, hedefsiz."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v18_kopya as V
S0, E0 = '2022-03-01', '2026-12-01'

if __name__ == '__main__':
    print('1) HER SABAH 200 $, hedef +200 $, 2022-03 .. 2026-11 (1736 gun)')
    for mo in [9, 2]:
        for L in [0.05, 0.10, 0.20, 0.30, 0.50]:
            x = V.run_ea(S0, E0, mo, 0.0, L, 200.0, reset=True, target=200.0, dayclose=True)
            d = x['days']
            print(f'  limit {mo} lot {L:.2f}: +200 $ gun %{100*(d>=199.99).mean():.1f} | karli gun %{100*(d>0).mean():.0f} | 200 $ biten gun %{100*(d<=-200).mean():.0f} | '
                  f'ort gun {d.mean():+.1f} $ | medyan gun {np.median(d):+.1f} $ | NET {x["net"]:+.0f} $ (eklenen {x["dep"]:.0f} $)', flush=True)
    months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
    print('\n2) 200 $ GERCEK HESAP, hedef +200 $/gun, 57 baslangic -> 2026-12-01')
    for mo in [9, 2]:
        for L in [0.05, 0.10, 0.20, 0.50]:
            R = [V.run_ea(m, E0, mo, 0.0, L, 200.0, target=200.0, dayclose=True) for m in months]
            dead = [(x['low_t'] - pd.Timestamp(m)).total_seconds() / 86400 for x, m in zip(R, months) if x['dead']]
            hits = [x['nhit'] for x in R]
            alive = [x['bal'] for x in R if not x['dead']]
            print(f'  limit {mo} lot {L:.2f}: SIFIRLANAN {len(dead)}/57' + (f' (medyan {np.median(dead):.1f} gun)' if dead else '') +
                  f' | sifirlanana kadar +200 $ gun medyan {np.median([x["nhit"] for x in R if x["dead"]]) if dead else 0:.0f}' +
                  (f' | batmayan {len(alive)}: son medyan {np.median(alive):.0f} $' if alive else ''), flush=True)
    print('\n3) 100 000 $ hesap, 1.0 lot, 9 kol, hedefsiz, 2022-03 .. 2026-11:')
    lg = []
    x = V.run_ea(S0, E0, 9, 0.0, 1.0, 100000.0, log=lg)
    s = pd.Series([v for _, v in lg], index=pd.DatetimeIndex([t for t, _ in lg]))
    d = s.resample('D').sum().reindex(pd.date_range(S0, '2026-11-30', freq='D'), fill_value=0.0)
    print(f'  son {x["bal"]:.0f} $ {"(SIFIRLANDI " + str(x["low_t"])[:10] + ")" if x["dead"] else ""} | en dusuk {x["low"]:.0f} $ | ort gun {d.mean():+.0f} $ | '
          f'+200 $ ustu gun %{100*(d>=200).mean():.0f} | eksi gun %{100*(d<0).mean():.0f} | en kotu gun {d.min():+.0f} $', flush=True)
