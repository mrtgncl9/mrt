"""Surum 11 kurallari son gunlerde ne zaman islem acardi? 1 sn Binance -> M15 (2026-11-10 .. 2026-12-10).
A: kapanmis H1 EMA50 yonu + M15 kapanisi onceki 40 mumun tepesi/dibi otesinde; stop 3xATR, iz 6xATR, ters sinyalde cik.
B: |M15 log getirisi| > 3 x sapma (eldeki en fazla 30 gun); stop 2xATR, 4 mum. ATR(14) basit ortalama (MT5 gibi).
Zamanlar SUNUCU saati (UTC); Turkiye = +3."""
import os, sys, glob, zipfile, io
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import run
files = sorted(glob.glob(sys.argv[1])); parts = []
for f in files:
    with zipfile.ZipFile(f) as z: raw = z.read(z.namelist()[0])
    parts.append(pd.read_csv(io.BytesIO(raw), header=None, usecols=[0, 1, 2, 3, 4]))
X = pd.concat(parts); t = X[0].values; t = pd.to_datetime(t, unit='us' if t.max() > 1e14 else 'ms')
df = pd.DataFrame({'o': X[1].values, 'h': X[2].values, 'l': X[3].values, 'c': X[4].values}, index=t)
m = df.resample('15min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
o, h, l, c = (m[k].values for k in 'ohlc')
pc = np.roll(c, 1); pc[0] = c[0]; tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
A = pd.Series(tr).rolling(14).mean().values
h1 = df.c.resample('1h').last().dropna(); ema = h1.ewm(span=50, adjust=False).mean()
side = np.sign(h1 - ema)                                      # H1 kapanisinda
side.index = side.index + pd.Timedelta('1h')                  # ancak mum kapaninca bilinir
side = side.reindex(m.index + pd.Timedelta('15min'), method='ffill').values   # M15 kapanis aninda bilinen
hi = pd.Series(h).rolling(40).max().shift(1).values; lo = pd.Series(l).rolling(40).min().shift(1).values
sA = np.where((c > hi) & (side > 0), 1, np.where((c < lo) & (side < 0), -1, 0)).astype(np.int64)
r = np.log(c / pc); sd = pd.Series(r).rolling(30 * 96, min_periods=20 * 96).std().values
sB = np.nan_to_num(np.where(r > 3 * sd, 1, np.where(r < -3 * sd, -1, 0))).astype(np.int64)
Z = np.zeros(len(c), np.int64); start = np.searchsorted(m.index, pd.Timestamp('2026-12-01'))
sA[:start] = 0; sB[:start] = 0
ta = run(o, h, l, c, sA, Z, np.nan_to_num(3 * A), 6.0, np.nan_to_num(A), 0.0, 0, 0.000136, 0.0)
tb = run(o, h, l, c, sB, Z, np.nan_to_num(2 * A), 0.0, np.nan_to_num(A), 0.0, 4, 0.000136, 0.0)
rows = []
for leg, T in [('A trend', ta), ('B hizli', tb)]:
    for ei, xi, p, R, ret in T:
        ei, xi = int(ei), int(xi)
        rows.append(dict(giris=m.index[ei], cikis=m.index[min(xi, len(m) - 1)], bacak=leg, yon='ALIS' if p > 0 else 'SATIS',
                         fiyat=o[ei], usd_001=ret * o[ei] * 0.01))
D = pd.DataFrame(rows).sort_values('giris')
pd.set_option('display.width', 160)
print(D.assign(giris=D.giris.dt.strftime('%m-%d %H:%M'), cikis=D.cikis.dt.strftime('%m-%d %H:%M')).round(2).to_string(index=False))
g = D.giris.sort_values().diff().dt.total_seconds() / 3600
print(f'\n1-10 Aralik: {len(D)} islem (A {int((D.bacak == "A trend").sum())}, B {int((D.bacak == "B hizli").sum())}), gunde {len(D)/10:.1f}; '
      f'iki islem arasi bekleme medyan {g.median():.1f} saat, en uzun {g.max():.1f} saat; 0.01 lotta toplam {D.usd_001.sum():+.2f} $')

# C: M15 Bollinger(50, 3) kirilimi, H1 EMA50 yonunde, stop 1.5 x ATR, orta banda donunce cik (surum 13 adayi)
mid = pd.Series(c).rolling(50).mean().values; sdv = pd.Series(c).rolling(50).std(ddof=0).values
sC = np.where((c > mid + 3 * sdv) & (side > 0), 1, np.where((c < mid - 3 * sdv) & (side < 0), -1, 0)).astype(np.int64); sC[:start] = 0
exC = (np.where(c < mid, 1, 0) + np.where(c > mid, -1, 0)).astype(np.int64)
tc = run(o, h, l, c, sC, exC, np.nan_to_num(1.5 * A), 0.0, np.nan_to_num(A), 0.0, 0, 0.000136, 0.0)
rc = [dict(giris=m.index[int(e)], yon='ALIS' if p > 0 else 'SATIS', fiyat=o[int(e)], usd_001=ret * o[int(e)] * 0.01) for e, x, p, R, ret in tc]
Dc = pd.DataFrame(rc)
print(f'\nC (bant kirilimi) 1-10 Aralik: {len(Dc)} islem, 0.01 lotta {Dc.usd_001.sum():+.2f} $; gunlere gore: ' +
      ', '.join(f'{k.strftime("%m-%d")}:{v}' for k, v in Dc.groupby(Dc.giris.dt.normalize()).size().items()))
allt = pd.concat([D.giris, Dc.giris]).sort_values(); g2 = allt.diff().dt.total_seconds() / 3600
print(f'A+B+C: {len(allt)} islem, bekleme medyan {g2.median():.1f} saat, en uzun {g2.max():.1f} saat; 6-10 Aralik gunde {((allt >= "2026-12-06")).sum() / 5:.1f}')
