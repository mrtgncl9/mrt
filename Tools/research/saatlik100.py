"""Istek: "saatlik en az 100 islem acmali" (36 sn'de bir islem).
Kural: pozisyon yoksa HEMEN gir (tek pozisyon). Yon: kapanmis H1 mumunun EMA50 tarafi (trend) ya da son 10 sn'nin yonu
(momentum). Cikis: fiyat +TP $ gidince kar al, -SL $ gidince zarar kes (SL 0 = yok), en gec HOLD saniye sonra kapat.
Her gun 05:00 UTC (08:00 TR) 200 $; varlik +400 $ olunca o gun durur, 0'a inince hesap biter.
Veri: Binance 1 sn BTCUSDT (2026-11-10 .. 2026-12-10), saniye kapanisi ile yol bazli. Spread 6.40 $ / BTC, 1 lot = 1 BTC."""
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
mom = np.sign(p - np.roll(p, 10)).astype(np.int64); mom[:10] = 0
days = pd.date_range(ts[0].normalize() + pd.Timedelta('29h'), ts[-1].normalize() - pd.Timedelta('19h'), freq='D')
starts = np.searchsorted(ts, days); SPREAD = 6.40

@njit(cache=True)
def trades_all(p, dirn, tp, sl, hold, spread):
    """Hesapsiz: tum islemlerin 1 lot $ sonucu ve suresi (sn)."""
    n = len(p); out = np.zeros(n); dur = np.zeros(n); k = 0; pos = 0; ep = 0.0; e0 = 0
    for i in range(n):
        if pos == 0:
            if dirn[i] == 0: continue
            pos = dirn[i]; ep = p[i]; e0 = i; continue
        mv = pos * (p[i] - ep)
        if mv >= tp or (sl > 0 and mv <= -sl) or i - e0 >= hold:
            out[k] = mv - spread; dur[k] = i - e0; k += 1; pos = 0
    return out[:k], dur[:k]

@njit(cache=True)
def day(p, dirn, i0, i1, L, tp, sl, hold, spread):
    eq0 = 200.0; bal = eq0; pos = 0; ep = 0.0; e0 = 0; n = 0
    for i in range(i0, i1):
        if pos == 0:
            if dirn[i] == 0: continue
            pos = dirn[i]; ep = p[i]; e0 = i; n += 1; continue
        mv = pos * (p[i] - ep)
        if bal + L * (mv - spread) <= 0.0: return -eq0, n, -1, i - i0
        if mv >= tp or (sl > 0 and mv <= -sl) or i - e0 >= hold:
            bal += L * (mv - spread); pos = 0
            if bal >= eq0 + 400.0: return bal - eq0, n, 1, i - i0
    return bal - eq0, n, 0, i1 - i0

print(f'1 sn veri, {len(days)} gun ({days[0].date()} .. {days[-1].date()}); spread 6.40 $ / BTC')
print(f'  {"yon":9s} {"TP":>3} {"SL":>3} {"sure":>4} | saatte islem | kazanan % | islem basi 1 lot $ | '
      f'0.01 lot saatte $ | 0.50 lot: +400 gun / biten gun / batis medyan saat | 0.01 lot: biten gun, gun ort.')
for dname, dirn in [('trend H1', trend), ('momentum', mom)]:
    for tp in [5.0, 10.0, 20.0]:
        for slm in [1.0, 2.0, 0.0]:
            sl = tp * slm
            for hold in [30, 60]:
                r, du = trades_all(p, dirn, tp, sl, hold, SPREAD)
                hours = len(p) / 3600.0
                res = []
                for L in [0.5, 0.01]:
                    R = np.array([day(p, dirn, starts[k], starts[k + 1] if k + 1 < len(starts) else len(p), L, tp, sl, hold, SPREAD)
                                  for k in range(len(starts))])
                    res.append(R)
                a, b = res
                dead = a[a[:, 2] == -1, 3] / 3600.0
                print(f'  {dname:9s} {tp:3.0f} {("yok" if sl == 0 else f"{sl:.0f}"):>3} {hold:3d}s | {len(r)/hours:12.0f} | {100*(r > 0).mean():8.0f}% | '
                      f'{r.mean():+17.2f}$ | {0.01*r.sum()/hours:+16.2f}$ | {100*(a[:, 2] == 1).mean():6.0f}% / {100*(a[:, 2] == -1).mean():5.0f}% / '
                      f'{(np.median(dead) if len(dead) else float("nan")):5.1f} | {100*(b[:, 2] == -1).mean():5.0f}%, {b[:, 0].mean():+7.1f}$')
