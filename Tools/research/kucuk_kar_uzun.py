"""kucuk_kar.py'nin 2022-2026 surumu (1 dakikalik veri, 1765 gun): ayni kural ve ayarlar.
Mum icinde once ters uc (zarar kes / batis), sonra kar al kontrol edilir (kotumser). Fiyat hareketleri 47 000 $ BTC'ye
olceklenir (TP/SL $ degerleri 47 000 $'daki karsiligi), spread 6.40 $ / BTC. Her gun 05:00 UTC 200 $, hedef +400 $."""
import os
import numpy as np, pandas as pd
from numba import njit

d = pd.read_pickle(os.environ.get('BTC1M', 'btc1m.pkl')); d.index = d.index.astype('datetime64[ns]')
d = d[(d.index >= '2022-01-01') & (d.index < '2026-12-01')]
o, h, l, c = (d[k].values.astype(np.float64) for k in 'ohlc'); ts = d.index
h1 = d.c.resample('1h').last(); ema = h1.ewm(span=50, adjust=False).mean()
side = np.sign(h1 - ema); side.index = side.index + pd.Timedelta('1h')
trend = side.reindex(ts, method='ffill').fillna(0).values.astype(np.int64)
mom = np.sign(c - np.roll(c, 1)); mom = np.roll(mom, 1).astype(np.int64); mom[:2] = 0   # bir onceki dakikanin yonu, mum acilisinda bilinir
days = pd.date_range('2022-02-01 05:00', '2026-11-29 05:00', freq='D'); starts = np.searchsorted(ts, days)
PX = 47000.0; SPREAD = 6.40

@njit(cache=True)
def day(o, h, l, c, dirn, i0, i1, L, tp, sl):
    eq0 = 200.0; bal = eq0; pos = 0; ep = 0.0; n = 0; tpr = tp / PX; slr = sl / PX; cost = SPREAD / PX
    for i in range(i0, i1):
        if pos == 0:
            if dirn[i] == 0: continue
            pos = dirn[i]; ep = o[i]; n += 1
        adv = (l[i] / ep - 1) if pos == 1 else (1 - h[i] / ep)          # en kotu an
        fav = (h[i] / ep - 1) if pos == 1 else (1 - l[i] / ep)          # en iyi an
        if sl > 0 and adv <= -slr:
            bal += L * PX * (-slr - cost); pos = 0
            if bal <= 0: return -eq0, n, -1
            continue
        if bal + L * PX * (adv - cost) <= 0.0: return -eq0, n, -1
        if fav >= tpr:
            bal += L * PX * (tpr - cost); pos = 0
            if bal >= eq0 + 400.0: return bal - eq0, n, 1
    if pos != 0: bal += L * PX * (pos * (c[i1 - 1] / ep - 1) - cost)
    return bal - eq0, n, 0

print(f'{len(days)} gun ({days[0].date()} .. {days[-1].date()}), her gun 08:00 TR 200 $, hedef +400 $ (1 dk veri, kotumser)')
print(f'  {"yon":9s} {"lot":>4} {"TP $":>5} {"SL $":>5} | +400 gun | batan gun | islem/gun medyan | gun ortalama | toplam    | yillara gore +400 gun %')
rows = []
for dname, dirn in [('trend H1', trend), ('momentum', mom)]:
    for L in [0.2, 0.5, 1.0]:
        for tp in [20.0, 50.0, 100.0, 200.0]:
            for slm in [1.0, 2.0, 4.0, 0.0]:
                sl = tp * slm
                R = np.array([day(o, h, l, c, dirn, starts[k], starts[k + 1] if k + 1 < len(starts) else len(c), L, tp, sl) for k in range(len(starts))])
                res, n, st = R[:, 0], R[:, 1], R[:, 2]
                yrs = ' '.join(f'{100*(st[days.year == y] == 1).mean():3.0f}' for y in range(2022, 2027))
                rows.append(((st == 1).mean(), dname, L, tp, sl))
                print(f'  {dname:9s} {L:4.1f} {tp:5.0f} {("yok" if sl == 0 else f"{sl:.0f}"):>5} | {100*(st == 1).mean():7.1f}% | {100*(st == -1).mean():8.0f}% | '
                      f'{np.median(n):15.0f} | {res.mean():+11.1f}$ | {res.sum():+8.0f}$ | {yrs}')
rows.sort(reverse=True)
print('\nEn cok +400 gunu veren 5 ayar:', '; '.join(f'{dn} lot {L} TP {tp:.0f} SL {sl:.0f}: %{100*b:.1f}' for b, dn, L, tp, sl in rows[:5]))
