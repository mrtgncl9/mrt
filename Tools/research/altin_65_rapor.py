"""SURUM 65 "ALTIN KIRILIM 200" TESTI, SAATI DUZELTILMIS VERIYLE (16 Aralik 2026).
Istek: "gunluk en az 200 kazanacak, ona gore ayarla". Veri: altin_veri_utc.py ile duzeltilmis 1 dk altin (her gunun molasi NY 17:00).
Kural (altin_65_secim.py: rastgele yonu 2022-24, 2025 ve 2026'nin ucunde de gecen tek kenar): islem gunu acilisi (NY 17:00) +- 0.25 x
dunku aralik; ilk kirilan yonde, stop 0.5 x dunku aralik, NY 16:55'te ya da seans bitmeden kapanir. Lot = bakiye x risk % / stop;
0.01 riski bakiyenin %25'inden fazlaysa acilmaz. Gun hedefi +200 $ (gun ici kapanan kar). Spread zor (%0.01).
  BTC1M=<duzeltilmis pkl> python3 altin_65_rapor.py   -> altin_65_rapor.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_64_ea_tekrar as A

KW = dict(use=(2,), seans_kapat=True)
out = []
def yaz(s=''):
    print(s); out.append(s)

yaz(__doc__.split('\n')[0]); yaz('')
yaz('A) 0.01 sabit lot, yil (gun basina = islem gunu basina):')
for y in (2022, 2023, 2024, 2025, 2026):
    bal, mdd, T, dp = A.tekrar(f'{y}-01-01', f'{y+1}-01-01', risk=0.0, start=1e6, H=1e9, maxmin=1.0, **KW)
    nd = len(pd.unique(A.dn[(A.t >= f'{y}-01-01') & (A.t < f'{y+1}-01-01')]))
    pdy = T.kar.sum() / nd
    yaz(f'  {y}: {T.kar.sum():+7.0f} $  islem {len(T)}  kazanan %{(T.kar > 0).mean()*100:.0f}  gun basina {pdy:+.2f} $  '
        f'ortalama 200 $/gun icin gereken lot {2 / pdy if pdy > 0 else float("nan"):.2f}')
yaz('')
yaz('B) 200 $, 6 aylik pencereler (ay basi, Oca 2022 - Haz 2026), gun hedefi +200 $:')
starts = pd.date_range('2022-01-01', '2026-06-01', freq='MS')
for rk in (0.02, 0.05, 0.10, 0.20):
    res = []
    for s in starts:
        e = min(s + pd.DateOffset(months=6), pd.Timestamp('2026-12-11'))
        bal, mdd, T, dp = A.tekrar(str(s.date()), str(e.date()), risk=rk, maxmin=0.25, H=200.0, **KW)
        res.append((s, bal, int((dp >= 200).sum())))
    R = pd.DataFrame(res, columns=['s', 'bal', 'g200'])
    parts = []
    for nm, m in (('2022-01..2024-06', R.s < '2024-07-01'), ('2024-07..2026-06', R.s >= '2024-07-01')):
        x = R[m]
        parts.append(f'{nm}: ortanca {x.bal.median():5.0f} $, kazancli %{(x.bal > 200).mean()*100:3.0f}, 50 $ alti %{(x.bal < 50).mean()*100:3.0f}, '
                     f'+200 gun / 6 ay {x.g200.mean():.1f}')
    yaz(f'  risk %{rk*100:2.0f}: ' + ' | '.join(parts))
yaz('')
yaz('C) Varsayilan (risk %2, sinir %25, hedef +200 $):')
for st in (200.0, 500.0, 1000.0):
    for (pn, a, b) in (('2022-24', '2022-01-01', '2025-01-01'), ('2025 - 10 Ara 2026', '2025-01-01', '2026-12-11'),
                       ('1 Oca - 10 Ara 2026', '2026-01-01', '2026-12-11'), ('10 Kas - 10 Ara 2026', '2026-11-10', '2026-12-11')):
        bal, mdd, T, dp = A.tekrar(a, b, risk=0.02, maxmin=0.25, H=200.0, start=st, **KW)
        yaz(f'  {st:5.0f} $ {pn:21s}: -> {bal:6.0f} $  en buyuk dusus %{mdd*100:3.0f}  islem {len(T):4d}  gunde {(bal - st) / max(len(dp), 1):+6.2f} $  '
            f'+200 gun {int((dp >= 200).sum()):2d}  kazanan gun %{(dp > 0).mean()*100:4.1f}')
yaz('')
bal, mdd, T, dp = A.tekrar('2025-01-01', '2026-12-11', risk=0.0, start=1e6, H=1e9, maxmin=1.0, **KW)
g = pd.to_datetime(T.giris).dt.tz_localize('UTC').dt.tz_convert('America/New_York')
wait = ((g.dt.hour * 60 + g.dt.minute - 17 * 60) % 1440) / 60
yaz(f'D) Giris saati (2025-26, NY 17:00 gun basindan sonra saat): ortanca {wait.median():.1f}, %25 {wait.quantile(0.25):.1f}, %75 {wait.quantile(0.75):.1f}; '
    f'islem gunlerinin %{len(T) / len(pd.unique(A.dn[(A.t >= "2025-01-01") & (A.t < "2026-12-11")])) * 100:.0f}inda islem var.')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_65_rapor.txt'), 'w').write('\n'.join(out) + '\n')
