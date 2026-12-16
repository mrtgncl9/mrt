"""SURUM 68: "HEDEFE ULASINCA SIFIRLAMA TUSU" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Surum 67 gunluk akisi (her gun TR 10:00'da 200 $ ile takil; surum 66 yonu: kirilim olduysa hemen, olmadiysa kirilimda; 1 lot, hedef net +200 $,
stop net -180 $, NY 16:55 / seans sonu). Ilk islem +200 $ ile kapanirsa kullanici SIFIRLA'ya basar: bot ayni yonde (ilk kirilim yonu)
yeniden girer. Basma gecikmesi: hedef mumundan sonraki mumun acilisi (en az ~1 dk). 2. islem de +200 ise 3. islem (en fazla 5).
Rastgele kiyas: ayni giriste iki yonun ortalamasi. Spread: panel (fiyat x 0.0054%) ve zor (%0.01).
  BTC1M=<duzeltilmis pkl> python3 -I altin_68_sifirla.py   -> altin_68_sifirla.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = (nym - 1020) % 1440
tmin = t.values.astype('datetime64[m]').astype(np.int64)
K = 0.25; EXIT_S = (1015 - 1020) % 1440; LAST_S = (990 - 1020) % 1440
TP_USD, SL_USD, L = 200.0, 180.0, 1.0
T_ATT = (2 * 60 - 1020) % 1440


def path(j):
    return (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])


def race(j0, q0, d, e, tp, sl, b):
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return o[j], j, 'saat'
        pts = path(j)
        for q in range(q0 + 1 if j == j0 else 0, 4):
            p = pts[q]
            if (d > 0 and p >= tp) or (d < 0 and p <= tp): return (p if q == 0 else tp), j, 'hedef'
            if (d > 0 and p <= sl) or (d < 0 and p >= sl): return (p if q == 0 else sl), j, 'stop'
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return c[j], j, 'seans'
        j += 1
    return c[b - 1], b - 1, 'gun'


def trade(j0, q0, d, e, spf, b):
    cost = e * spf
    tp = e + d * (TP_USD / (100 * L) + cost); sl = e - d * (SL_USD / (100 * L) - cost)
    x, jo, why = race(j0, q0, d, e, tp, sl, b)
    return ((x - e) * d - cost) * 100 * L, jo, why


def first_cross(a, b, up, dw):
    j = a
    while j < b and sm[j] <= LAST_S:
        pts = path(j)
        for q in range(4):
            if pts[q] > up: return j, q, 1
            if pts[q] < dw: return j, q, -1
        j += 1
    return -1, -1, 0


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
rows = []
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, qx, d = first_cross(a, b, up, dw)
    if d == 0: continue
    jT = a + int(np.searchsorted(sm[a:b], T_ATT))
    if jx < jT:
        if jT >= b or sm[jT] > LAST_S: continue
        j0, q0, e = jT, 0, o[jT]
    else:
        j0, q0, e = jx, qx, (o[jx] if qx == 0 else (up if d > 0 else dw))
    for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
        pnl, jo, why = trade(j0, q0, d, e, spf, b)
        rows.append((t[a], sname, 1, pnl, 0.0))
        k = 1
        while why == 'hedef' and k < 5 and jo + 1 < b and sm[jo + 1] <= LAST_S and tmin[jo + 1] - tmin[jo] < 30:
            k += 1
            j1 = jo + 1; e1 = o[j1]
            pnl, jo2, why2 = trade(j1, 0, d, e1, spf, b)
            pr, _, _ = trade(j1, 0, -d, e1, spf, b)
            rows.append((t[a], sname, k, pnl, (pnl + pr) / 2))
            jo, why = jo2, why2

X = pd.DataFrame(rows, columns=['gun', 'spread', 'sira', 'kar', 'rast'])
PER = (('2022-24', '2022-01-01', '2025-01-01'), ('2025', '2025-01-01', '2026-01-01'), ('2026', '2026-01-01', '2026-12-11'),
       ('son 30 gun', '2026-11-10', '2026-12-11'))
out = []
def yaz(s=''):
    print(s); out.append(s)
yaz(__doc__.split('\n')[0]); yaz('')
for sname in ('panel', 'zor'):
    yaz(f'Spread {sname}: islem sirasi -> islem sayisi, +200 orani, islem basina $ (rastgele yon), | gun toplami: her +200\'den sonra SIFIRLA')
    for pn, a0, b0 in PER:
        g = X[(X.spread == sname) & (X.gun >= a0) & (X.gun < b0)]
        parts = []
        for k in (1, 2, 3):
            x = g[g.sira == k]
            if len(x) == 0: continue
            parts.append(f'{k}. {len(x):3d} islem %{(x.kar >= 199).mean()*100:3.0f} +200, {x.kar.mean():+6.1f} $' + (f' ({x.rast.mean():+6.1f})' if k > 1 else ''))
        day1 = g[g.sira == 1].groupby('gun').kar.sum(); dall = g.groupby('gun').kar.sum()
        yaz(f'  {pn:10s}: ' + ' | '.join(parts) + f' || gunde: yalniz 1. islem {day1.mean():+6.1f} $, SIFIRLA ile {dall.mean():+6.1f} $, '
            f'+400 ve ustu gun %{(dall >= 399).mean()*100:.0f}')
    yaz('')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_68_sifirla.txt'), 'w').write('\n'.join(out) + '\n')
