"""Istek (12 Aralik 2026): "BTC olan bot gunluk en az 1000 islem acmali".
Surum 17 (mum yonu tahmini, mum boyu tut) M1'de: her 1 dk mumun basinda tahmin edilen yone girer, mum bitince
kapatir -> gunde 1440 islem (BTC 7/24). Tahmin: H1 trend (EMA50), onceki mum, ters, EMA20 (M1), rastgele.
BTCUSDT 1 dk 2022-01 .. 2026-12-10, getiriler %; $ = 47 000 $ fiyat x lot. Spread %0.0136 (6.40 $ / BTC).
Gun 05:00 UTC baslar. Olcut: 0.01 lot, islem basi ve gunluk $; her sabah 200 $ ile gun icinde biten gun."""
import os
import numpy as np, pandas as pd
M = pd.read_pickle(os.environ['BTC1M'])
o, c = M.o.values, M.c.values
r = (c - o) / o
SP = 0.000136; PX = 47000.0
prev = np.r_[0, np.sign(c[:-1] - o[:-1])]
H = M.c.resample('1h').last().dropna(); ema = H.ewm(span=50, adjust=False).mean()
th = pd.Series(np.sign(H - ema).values, index=H.index + pd.Timedelta(hours=1)).reindex(M.index, method='ffill').fillna(0).values
e20 = M.c.ewm(span=20, adjust=False).mean().values
ema_side = np.r_[0, np.sign(c[:-1] - e20[:-1])]
rng = np.random.default_rng(1); rnd = rng.choice([-1, 1], len(r))
day = (M.index - pd.Timedelta(hours=5)).normalize()
yrs = day.year.values; dec = (day >= pd.Timestamp('2026-12-01'))
for name, pos in (('H1 trend', th), ('onceki mum', prev), ('ters', -prev), ('EMA20', ema_side), ('rastgele', rnd)):
    pos = np.where(pos == 0, 1, pos)
    pl = 0.01 * PX * (pos * r - SP)                                     # 0.01 lot, $
    d = pd.Series(pl).groupby(day).agg(['sum', 'count'])
    cum = pd.Series(pl).groupby(day).cumsum().values
    dmin = pd.Series(cum).groupby(day).min()
    hit = (pos * r > 0).mean()
    yr = ' '.join(f'{pd.Series(pl[yrs == y]).sum():+7.0f}' for y in range(2022, 2027))
    print(f"{name:10s} dogru yon %{100 * hit:.1f} | islem basi {pl.mean():+.3f} $ (0.01 lot) | gunde {d['count'].mean():.0f} islem | "
          f"ortalama gun {d['sum'].mean():+6.1f} $ | arti gun %{100 * (d['sum'] > 0).mean():.1f} | yillik {yr} | "
          f"200 $ gun icinde biter (0.01 / 0.05 lot) %{100 * (dmin <= -200).mean():.1f} / %{100 * (dmin * 5 <= -200).mean():.1f} | "
          f"1-10 Ara {pl[dec].sum():+.0f} $", flush=True)
