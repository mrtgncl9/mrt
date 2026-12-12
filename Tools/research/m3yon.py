"""Istek: "3 dk mumda ne yon olacak, al cik yapacak, o kadar bekleyecek".
Her M3 mumunun ACILISINDA tahmin edilen yone gir, mum KAPANISINDA cik (3 dk). Tahmin kurallari (hepsi mum acilisinda bilinir):
  onceki   : bir onceki M3 mumunun rengi (yesil -> al)            ters    : bir onceki mumun tersi
  3mum     : son 3 M3 mumunun toplam yonu                          h1trend : kapanmis H1 mumu EMA50 ustu/alti
  ema20    : son M3 kapanisi EMA20(M3) ustu/alti                    onceki+h1: onceki mum H1 trendle ayniysa (degilse islem yok)
Veri: Binance 1 dk BTCUSDT 2022-2026 -> M3. Fiyat 47 000 $'a olceklenir, spread 6.40 $ / BTC.
Hesap: her sabah 05:00 UTC 200 $, +400 $'da gun durur; mum icinde en kotu uc (M3 dibi/tepesi) ile batis kontrolu."""
import os
import numpy as np, pandas as pd
from numba import njit

d = pd.read_pickle(os.environ.get('BTC1M', 'btc1m.pkl')); d.index = d.index.astype('datetime64[ns]')
m = d.resample('3min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
m = m[(m.index >= '2022-01-01') & (m.index < '2026-12-01')]
o, h, l, c = (m[k].values for k in 'ohlc'); ts = m.index
col = np.sign(c - o)
prev = np.roll(col, 1); prev[0] = 0
s3 = np.sign(np.roll(c, 1) - np.roll(o, 3)); s3[:3] = 0
h1 = d.c.resample('1h').last(); ema = h1.ewm(span=50, adjust=False).mean()
side = np.sign(h1 - ema); side.index = side.index + pd.Timedelta('1h')
h1t = side.reindex(ts, method='ffill').fillna(0).values
e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
em = np.sign(np.roll(c, 1) - np.roll(e20, 1)); em[0] = 0
rules = {'onceki': prev, 'ters': -prev, '3mum': s3, 'h1trend': h1t, 'ema20': em,
         'onceki+h1': np.where(prev == h1t, prev, 0)}
PX = 47000.0; SPREAD = 6.40
mv = (c / o - 1) * PX                     # mumun $ hareketi (47 000 $ olcekli)
days = pd.date_range('2022-02-01 05:00', '2026-11-29 05:00', freq='D'); starts = np.searchsorted(ts, days)

@njit(cache=True)
def day(o, h, l, c, sig, i0, i1, L, spread, px):
    bal = 200.0; n = 0
    for i in range(i0, i1):
        s = sig[i]
        if s == 0: continue
        n += 1
        worst = (l[i] / o[i] - 1) if s > 0 else (1 - h[i] / o[i])
        if bal + L * (worst * px - spread) <= 0.0: return -200.0, n, -1
        bal += L * (s * (c[i] / o[i] - 1) * px - spread)
        if bal >= 600.0: return bal - 200.0, n, 1
    return bal - 200.0, n, 0

hrs = (ts[-1] - ts[0]).total_seconds() / 3600
print(f'M3 mumlari {ts[0].date()} .. {ts[-1].date()}, mum basi ortalama |hareket| {np.abs(mv).mean():.1f} $ (47 000 $ olcekli), spread {SPREAD} $')
print(f'  {"kural":10s} | saatte islem | dogru yon % | islem basi $/lot (spreadsiz / spreadli) | yillar 0.01 lot $ (spreadli)        | '
      f'0.50 lot her sabah 200 $: +400 gun / biten gun / gun ort.')
for name, sig in rules.items():
    sig = sig.astype(np.int64); k = sig != 0
    g = sig[k] * mv[k]; net = g - SPREAD; acc = (g > 0).mean()
    yrs = ' '.join(f'{0.01 * net[(ts[k].year == y)].sum():+7.0f}' for y in range(2022, 2027))
    R = np.array([day(o, h, l, c, sig, starts[j], starts[j + 1] if j + 1 < len(starts) else len(c), 0.5, SPREAD, PX) for j in range(len(starts))])
    print(f'  {name:10s} | {k.sum()/hrs:12.1f} | {100*acc:10.1f}% | {g.mean():+8.2f} / {net.mean():+7.2f} $          | {yrs} | '
          f'{100*(R[:, 2] == 1).mean():5.1f}% / {100*(R[:, 2] == -1).mean():4.0f}% / {R[:, 0].mean():+6.1f} $')
need = 50 + 100 * SPREAD / (2 * np.abs(mv).mean())
print(f'\nBasa bas icin gereken dogru yon orani yaklasik %{need:.0f} (kazanan ve kaybeden mumlar ortalama {np.abs(mv).mean():.0f} $ ise).')
