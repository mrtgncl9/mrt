"""SURUM 78: "200 $ KASAYLA 1 SAAT DEMEDEN 1000 $" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin.
Bot grafige eklenince HEMEN girer (TR 10:00 / kirilim beklemez), 1:2000'de en buyuk lot (~0.9 x 200 x 2000 / (100 x fiyat)),
hedef +1000 $, stop -190 $ (bakiyenin tamami). 1 SAAT SINIRI: hedef ya da stop 60 dk icinde gelmezse kapanir (karsilastirma: sinirsiz,
TR 00:55'e kadar). Eklenme saati: NY 02:00 - 14:00 her saat basi (TR 10:00 - 22:00 kis), hepsinin ortalamasi.
Yon kurallari (giris aninda bilinen bilgiyle):
  acilis      = fiyat gun acilisinin ustundeyse AL, altindaysa SAT
  (seviye kurali = gun acilisi +- 0.3 x aralik, arasinda acilis: her zaman acilis kuraliyla ayni yonu verir, cikarildi)
  son60       = son 60 dk yukseldiyse AL (momentum)      son60_ters = tersi
  son15       = son 15 dk yonu                          son15_ters = tersi
  rastgele    = yazi tura
Secim yalniz A (2022-24); B 2025, C 2026, D son 30 gun kontrol. Spread panel (0.000054 x fiyat); zor spread ayrica.
  BTC1M=<duzeltilmis pkl> python3 -I altin_78_bir_saat.py   -> altin_78_bir_saat.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from numba import njit
import pro_lib as P
import altin_75_motor as M

D, o, h, l, c, sm, tmin, G = M.load_days()
DA = G.a.values.astype(np.int64); DB = G.b.values.astype(np.int64); DR = G.R.values; DO = G.O.values
ND = len(G); yr = G.yil.values; bas = G.bas.values
BAL = 200.0; RISK = 190.0; HEDEF = 1000.0; LEV = 2000.0
PER = (('A 2022-24', (yr <= 2024) & bas), ('B 2025', yr == 2025), ('C 2026', yr == 2026), ('D son 30', G.son30.values), ('2022-26', bas))
SAATLER = np.array([M.ny2sm(x) for x in range(2, 15)], np.int64)       # NY 02:00 - 14:00
YONLER = ('acilis', 'son60', 'son60_ters', 'son15', 'son15_ters', 'rastgele')
out = []


def yaz(x=''):
    print(x); out.append(x)


@njit(cache=True)
def walk3(o, h, l, c, tmin, sm, j0, e, d, s, tp, cost, exit_s, cap):
    """j0 mumunun acilisindan giris. cap > 0: cap dk sonra o mumun acilisinda cikis. Donus (net $ / ons, kod, dk)."""
    n = len(c)
    TPL = tp + cost; sf = -(s - cost); j = j0
    while True:
        if j > j0 and (sm[j] >= exit_s or (cap > 0 and tmin[j] - tmin[j0] >= cap)):
            return (o[j] - e) * d - cost, 0, tmin[j] - tmin[j0]
        if c[j] >= o[j]:
            p1 = l[j]; p2 = h[j]
        else:
            p1 = h[j]; p2 = l[j]
        for q in range(4):
            if j == j0 and q == 0:
                continue
            if q == 0: p = o[j]
            elif q == 1: p = p1
            elif q == 2: p = p2
            else: p = c[j]
            fav = (p - e) * d
            if fav <= sf:
                return (fav - cost if q == 0 else sf - cost), -1, tmin[j] - tmin[j0]
            if fav >= TPL:
                return (fav - cost if q == 0 else TPL - cost), 1, tmin[j] - tmin[j0]
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30:
            return (c[j] - e) * d - cost, 0, tmin[j] - tmin[j0]
        j += 1


@njit(cache=True)
def back(o, tmin, a, j, dk):
    """j'den dk dakika onceki (ayni gun icinde) mumun acilisi; yoksa gun acilisi."""
    t = tmin[j] - dk
    x = j
    while x > a and tmin[x] > t:
        x -= 1
    return o[x]


@njit(cache=True)
def kos(o, h, l, c, tmin, sm, DA, DB, DR, DO, saatler, ymode, cap, sp, rnd, exit_s, last_s):
    """Her gun x her saat: sonuc $ (200 $ hesap), kod, dk. ymode: 0 acilis 1 son60 2 son60_ters 3 son15 4 son15_ters 5 rastgele."""
    nd = len(DA); ns = len(saatler)
    res = np.full((nd, ns), np.nan); cd = np.zeros((nd, ns), np.int64); mn = np.zeros((nd, ns))
    for k in range(nd):
        a = DA[k]; b = DB[k]
        for i in range(ns):
            j0 = -1
            for j in range(a, b):
                if sm[j] >= saatler[i]:
                    j0 = j; break
            if j0 < 0 or sm[j0] > last_s or sm[j0] - saatler[i] > 10: continue
            e = o[j0]
            if ymode == 0: d = 1 if e >= DO[k] else -1
            elif ymode == 1 or ymode == 2:
                d = 1 if e >= back(o, tmin, a, j0, 60) else -1
                if ymode == 2: d = -d
            elif ymode == 3 or ymode == 4:
                d = 1 if e >= back(o, tmin, a, j0, 15) else -1
                if ymode == 4: d = -d
            else:
                d = rnd[k * ns + i]
            lot = 0.9 * 200.0 * 2000.0 / (100.0 * e)
            lot = np.floor(lot * 100 + 1e-9) / 100
            if lot < 0.01: lot = 0.01
            oz = lot * 100
            s = 190.0 / oz; tp = 1000.0 / oz
            r, code, m = walk3(o, h, l, c, tmin, sm, j0, e, d, s, tp, e * sp, exit_s, cap)
            v = r * oz
            if v < -200.0: v = -200.0
            res[k, i] = v; cd[k, i] = code; mn[k, i] = m
    return res, cd, mn


rng = np.random.default_rng(78)
RND = rng.choice(np.array([-1, 1]), ND * len(SAATLER)).astype(np.int64)


def run(ym, cap, sp=P.SP):
    return kos(o, h, l, c, tmin, sm, DA, DB, DR, DO, SAATLER, ym, cap, sp, RND, M.EXIT_S, M.LAST_S)


def oz(res, cd, mn, mk):
    r = res[mk]; k = cd[mk]; m = mn[mk]
    tr = ~np.isnan(r)
    r = r[tr]; k = k[tr]; m = m[tr]
    if len(r) == 0: return dict(n=0, gun=0, hit=0, lost=0, h60=0, ex=0, exm=0, t=0)
    hit = (k == 1); lost = r <= -RISK + 0.5; ex = (k == 0)
    sd = r.std(ddof=1)
    return dict(n=len(r), gun=r.mean(), hit=hit.mean() * 100, lost=lost.mean() * 100, h60=(hit & (m <= 60)).mean() * 100,
                ex=ex.mean() * 100, exm=r[ex].mean() if ex.any() else 0.0, t=r.mean() / sd * np.sqrt(len(r) / len(SAATLER)) if sd > 0 else 0)


yaz('SURUM 78: "200 $ KASAYLA 1 SAAT DEMEDEN 1000 $" TESTI (16 Aralik 2026). %d islem gunu x %d eklenme saati (TR 10:00 - 22:00).' % (bas.sum(), len(SAATLER)))
yaz('Eklenince hemen giris, ~1 lot (1:2000), hedef +1000 $, stop -190 $. Tablo: deneme basina $ (+1000 %%, -200 %%, 1 saat dolunca kapanan %% ve ortalamasi).')
yaz('t: gunluk ortalamalarin t degeri (saatler ayni gunde bagimli, gun basina sayildi).')
yaz()
SON = {}
for cap, cad in ((60, '1 SAAT SINIRI (60 dk)'), (0, 'SINIRSIZ (TR 00:55e kadar)')):
    yaz('%s. Donemler: %s' % (cad, ' | '.join(p for p, _ in PER)))
    for ym, yad in enumerate(YONLER):
        res, cd, mn = run(ym, cap)
        SON[(cap, ym)] = (res, cd, mn)
        s = []
        for pn, mk in PER:
            z = oz(res, cd, mn, mk)
            s.append('%+6.1f $ (+1000 %%%4.1f, -200 %%%4.1f, kapanan %%%4.1f %+4.0f)' % (z['gun'], z['hit'], z['lost'], z['ex'], z['exm']))
        z = oz(res, cd, mn, PER[4][1])
        yaz('  %-11s| %s | t %+.2f' % (yad, ' | '.join(s), z['t']))
    yaz()

# secim: kullanici "1 saat" istedi -> 1 saat sinirli ayarlar arasinda A'da deneme basina $ en iyi yon
best = max([kk for kk in SON if kk[0] == 60], key=lambda kk: oz(*SON[kk], PER[0][1])['gun'])
bs = max(SON, key=lambda kk: oz(*SON[kk], PER[0][1])['gun'])
yaz('Not: sinir dahil tum ayarlar arasinda A en iyisi %s %s (A %+.1f $); farklar sans duzeyinde, hepsi eksi.' %
    (YONLER[bs[1]], '1 saat' if bs[0] else 'sinirsiz', oz(*SON[bs], PER[0][1])['gun']))
cap, ym = best
res, cd, mn = SON[best]
yaz('SECILEN (1 saat sinirlilar icinde yalniz 2022-24, deneme basina $): yon %s, %s' % (YONLER[ym], '1 saat siniri' if cap else 'sinirsiz'))
for pn, mk in PER:
    z = oz(res, cd, mn, mk)
    yaz('  %-10s deneme basina %+6.1f $ (t %+.2f) | +1000 %%%4.1f (1 saat icinde %%%4.1f), -200 %%%4.1f, sure dolunca kapanan %%%4.1f (ort %+.0f $)' %
        (pn, z['gun'], z['t'], z['hit'], z['h60'], z['lost'], z['ex'], z['exm']))
r2, c2, m2 = run(ym, cap, P.SP2)
z = oz(r2, c2, m2, PER[4][1])
yaz('  zor spread 2022-26: deneme basina %+6.1f $, +1000 %%%4.1f, -200 %%%4.1f' % (z['gun'], z['hit'], z['lost']))
yaz()
yaz('SAAT SAAT (secilen, 2022-26): eklenme saati TR (kis) -> deneme basina $, +1000 %, -200 %')
for i, s0 in enumerate(SAATLER):
    mk = bas & ~np.isnan(res[:, i])
    r = res[mk, i]; k = cd[mk, i]
    yaz('  TR %02d:00  %+6.1f $  +1000 %%%4.1f  -200 %%%4.1f' % (10 + i, r.mean(), (k == 1).mean() * 100, (r <= -RISK + 0.5).mean() * 100))
yaz()
# ayda: her gun TR 10:00'da eklenir (secilen), 22 gun
r10 = np.where(np.isnan(res[:, 0]), 0.0, res[:, 0])[bas]
W = 22; nets = np.array([r10[i:i + W].sum() for i in range(len(r10) - W + 1)])
deps = np.array([(r10[i:i + W] <= -RISK + 0.5).sum() * 200 for i in range(len(r10) - W + 1)])
hits = np.array([(r10[i:i + W] >= HEDEF - 0.5).sum() for i in range(len(r10) - W + 1)])
yaz('22 GUNLUK AY (secilen, her gun TR 10:00 eklenir, 200 $; 2022-26): net medyan %+.0f $, kotu %%10 %+.0f, iyi %%10 %+.0f | '
    'yeniden yatirilan medyan %.0f $ | +1000 gunu medyan %d | net eksi ay %%%.0f' %
    (np.median(nets), np.percentile(nets, 10), np.percentile(nets, 90), np.median(deps), np.median(hits), (nets < 0).mean() * 100))

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_78_bir_saat.txt'), 'w') as f:
    f.write('\n'.join(out) + '\n')
