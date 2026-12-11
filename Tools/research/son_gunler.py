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

# D (surum 14 "ultra"): ayni kural, Bollinger(20, 2.0)
mid2 = pd.Series(c).rolling(20).mean().values; sd2 = pd.Series(c).rolling(20).std(ddof=0).values
sD = np.where((c > mid2 + 2 * sd2) & (side > 0), 1, np.where((c < mid2 - 2 * sd2) & (side < 0), -1, 0)).astype(np.int64); sD[:start] = 0
exD = (np.where(c < mid2, 1, 0) + np.where(c > mid2, -1, 0)).astype(np.int64)
td = run(o, h, l, c, sD, exD, np.nan_to_num(1.5 * A), 0.0, np.nan_to_num(A), 0.0, 0, 0.000136, 0.0)
Dd = pd.DataFrame([dict(giris=m.index[int(e)], usd_001=ret * o[int(e)] * 0.01) for e, x, p, R, ret in td])
print(f'\nD (ultra bant) 1-10 Aralik: {len(Dd)} islem, 0.01 lotta {Dd.usd_001.sum():+.2f} $ (0.20 lotta {20 * Dd.usd_001.sum():+.2f} $)')
allu = pd.concat([D.giris, Dc.giris, Dd.giris]).sort_values(); g3 = allu.diff().dt.total_seconds() / 3600
tot = D.usd_001.sum() + Dc.usd_001.sum() + Dd.usd_001.sum()
print(f'A+B+C+D: {len(allu)} islem, bekleme medyan {g3.median():.1f} saat, en uzun {g3.max():.1f} saat; '
      f'6-10 Aralik gunde {((allu >= "2026-12-06")).sum() / 5:.1f}; 0.01 lotta {tot:+.2f} $, 0.20 lotta {20 * tot:+.2f} $')

# 200 $ hesap, 0.20 lot, YOL BAZLI (her M15 mumunda acik pozisyonlarin en kotu fiyati); her gun 05:00 UTC (08:00 TR) baslangic
def acct(sets, t0, L=0.20, bal=200.0):
    T = sorted((int(e), int(x), int(p), o[int(e)], o[int(e)] * (1 + p * (ret + 0.000136))) for S_ in sets for e, x, p, R, ret in S_)
    i0 = np.searchsorted(m.index, pd.Timestamp(t0)); T = [t for t in T if t[0] >= i0]; op = []; k = 0
    pl = lambda t, px: L * (t[2] * (px - t[3]) - 0.000136 * t[3])
    for i in range(i0, len(m)):
        while k < len(T) and T[k][0] == i: op.append(T[k]); k += 1
        if not op: continue
        if min(bal + sum(pl(t, t[4] if i == t[1] else px) for t in op) for px in (l[i], h[i])) <= 0:
            return 0.0, m.index[i]
        for t in [t for t in op if t[1] == i]: bal += pl(t, t[4])
        op = [t for t in op if t[1] != i]
    return bal + sum(pl(t, c[-1]) for t in op), None
print('\n200 $, 0.20 lot, baslangic 08:00 TR -> 10 Aralik sonu (yol bazli, mum ici en kotu fiyat):')
for name, sets in [('surum 13 (A+B+C)', [ta, tb, tc]), ('surum 14 (A+B+C+D)', [ta, tb, tc, td])]:
    out = []
    for d in pd.date_range('2026-12-01 05:00', '2026-12-10 05:00', freq='D'):
        b, dead = acct(sets, d)
        out.append(f'{d.strftime("%d")}: ' + (f'BATTI {dead.strftime("%d %H:%M")}' if dead is not None else f'{b:.0f} $'))
    print(f'  {name:20s} ' + ' | '.join(out))
