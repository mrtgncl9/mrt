"""Istek: "Yuksek lotla gunde en az 400 $ kazandirsin, ne olursa olsun cok islem acsin, az karda olsa".
Kural: pozisyon yoksa HEMEN gir (cok islem). Yon: kapanmis H1 mumunun EMA50 tarafi (trend) ya da son 1 dakikanin
yonu (momentum). Cikis: fiyat +TP $ gidince kar al, -SL $ gidince zarar kes (SL yok = sadece kar al).
Her gun 05:00 UTC (08:00 TR) 200 $ ile baslar; varlik 600 $ olunca (+400) o gun durur, 0'a inince hesap biter.
Veri: Binance 1 saniyelik BTCUSDT (2026-11-10 .. 2026-12-10), her saniye kapanis fiyati ile yol bazli.
Maliyet: islem basina 6.40 $ / BTC (Exness demo spread). 1 lot = 1 BTC."""
import sys, glob, zipfile, io
import numpy as np, pandas as pd
from numba import njit

files = sorted(glob.glob(sys.argv[1])); parts = []
for f in files:
    with zipfile.ZipFile(f) as z: raw = z.read(z.namelist()[0])
    parts.append(pd.read_csv(io.BytesIO(raw), header=None, usecols=[0, 4]))
X = pd.concat(parts); t = X[0].values; t = pd.to_datetime(t, unit='us' if t.max() > 1e14 else 'ms')
s = pd.Series(X[4].values, index=t).sort_index(); s = s[~s.index.duplicated()].resample('1s').last().ffill()
p = s.values.astype(np.float64); ts = s.index
h1 = s.resample('1h').last(); ema = h1.ewm(span=50, adjust=False).mean()
side = np.sign(h1 - ema); side.index = side.index + pd.Timedelta('1h')
trend = side.reindex(ts, method='ffill').fillna(0).values.astype(np.int64)
mom = np.sign(p - np.roll(p, 60)).astype(np.int64); mom[:60] = 0
days = pd.date_range(ts[0].normalize() + pd.Timedelta('29h'), ts[-1].normalize() - pd.Timedelta('19h'), freq='D')
starts = np.searchsorted(ts, days); SPREAD = 6.40

@njit(cache=True)
def day(p, dirn, i0, i1, L, tp, sl, spread):
    """donus: (sonuc $, islem sayisi, durum 1=+400, -1=batti, 0=gun bitti)"""
    eq0 = 200.0; bal = eq0; pos = 0; ep = 0.0; n = 0
    for i in range(i0, i1):
        if pos == 0:
            d = dirn[i]
            if d == 0: continue
            pos = d; ep = p[i]; n += 1
        mv = pos * (p[i] - ep)
        if bal + L * (mv - spread) <= 0.0: return -eq0, n, -1
        if mv >= tp or (sl > 0 and mv <= -sl):
            bal += L * (mv - spread); pos = 0
            if bal >= eq0 + 400.0: return bal - eq0, n, 1
    if pos != 0: bal += L * (pos * (p[i1 - 1] - ep) - spread)
    return bal - eq0, n, 0

print(f'{len(days)} gun ({days[0].date()} .. {days[-1].date()}), her gun 08:00 TR 200 $ ile, hedef +400 $')
print(f'  {"yon":9s} {"lot":>4} {"TP $":>5} {"SL $":>5} | +400 gun | batan gun | islem/gun medyan | gun sonucu ortalama | toplam')
best = []
for dname, dirn in [('trend H1', trend), ('momentum', mom)]:
    for L in [0.2, 0.5, 1.0]:
        for tp in [20.0, 50.0, 100.0, 200.0]:
            for slm in [1.0, 2.0, 4.0, 0.0]:
                sl = tp * slm
                R = [day(p, dirn, starts[k], starts[k + 1] if k + 1 < len(starts) else len(p), L, tp, sl, SPREAD) for k in range(len(starts))]
                res = np.array([r[0] for r in R]); n = np.array([r[1] for r in R]); st = np.array([r[2] for r in R])
                best.append(((st == 1).mean(), dname, L, tp, sl))
                print(f'  {dname:9s} {L:4.1f} {tp:5.0f} {("yok" if sl == 0 else f"{sl:.0f}"):>5} | {100*(st == 1).mean():7.0f}% | {100*(st == -1).mean():8.0f}% | '
                      f'{np.median(n):15.0f} | {res.mean():+18.0f}$ | {res.sum():+.0f}$')
best.sort(reverse=True)
print('\nEn cok +400 gunu veren 5 ayar:', '; '.join(f'{d} lot {L} TP {tp:.0f} SL {sl:.0f}: %{100*b:.0f}' for b, d, L, tp, sl in best[:5]))
print('Karsilastirma: adil oyunda 200 $ -> 600 $ olasiligi en fazla %33 (200/600). Islem basina spread odendigi icin '
      'kucuk ve cok islem bu siniri daha da asagi ceker.')
