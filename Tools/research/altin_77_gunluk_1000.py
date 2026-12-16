"""SURUM 77: "GUNLUK EN AZ 1000 DOLAR" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin.
Hesap 200 $: gunde +1000 $ icin bakiyenin 5 kati kazanmak gerekir. Tek yol: buyuk lot, gunde tek islem, stop = bakiyenin tamami
(190 $, 10 $ pay), hedef +1000 $ (stopun 5.3 kati). Her gun 200 $ ile baslanir: +1000 gelirse cekilir, 200 giderse ertesi gun 200 yatirilir.
Giris: surum 75/76 (TR 10:00 = NY 02:00'dan sonra fiyat gun acilisi + 0.3 x dunku araligin ustundeyse AL, alti SAT; TR 00:30 son giris,
TR 00:55 kapanis). Lot: sabit (0.05-1.0) ya da hedef fiyat mesafesi = f x dunku aralik olacak sekilde; 1:2000 teminatla sinirli
(lot <= 0.9 x 200 x 2000 / (100 x fiyat)). Spread panel (0.000054 x fiyat); zor spread (0.0001 x fiyat) ayrica.
Dakika ici yol: motorun yolu (yukselen mum acilis -> dip -> tepe -> kapanis); KOTU yol: her mumda once aleyhte uc (stop ve hedef ayni
mumdaysa stop sayilir). Buyuk lotta stop 1-4 $ fiyat: 1 dk mum icinde sirasi belirsiz, iki yol arasi gercegin sinirlari.
Karsilastirma: ters yon, rastgele yon (yon bilgisi bir sey katiyor mu), rastgele yuruyus beklentisi 190 / 1190 = %16.
  BTC1M=<duzeltilmis pkl> python3 -I altin_77_gunluk_1000.py   -> altin_77_gunluk_1000.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P
import altin_75_motor as M

D, o, h, l, c, sm, tmin, G = M.load_days()
DA = G.a.values.astype(np.int64); DB = G.b.values.astype(np.int64); DR = G.R.values; DO = G.O.values
ND = len(G); yr = G.yil.values; bas = G.bas.values
FS = M.ny2sm(2); K = 0.3
BAL = 200.0; RISK = 190.0; HEDEF = 1000.0; LEV = 2000.0
PER = (('A 2022-24', (yr <= 2024) & bas), ('B 2025', yr == 2025), ('C 2026', yr == 2026), ('D son 30 gun', G.son30.values),
       ('2022-26 hepsi', bas))
out = []


def yaz(x=''):
    print(x); out.append(x)


@njit(cache=True)
def walk2(o, h, l, c, tmin, sm, j0, q0, e, d, s, tp, cost, exit_s, kotu):
    """Net hedef tp, net stop -s (fiyat $, 1 ons). kotu=1: her mumda once aleyhte uc. Donus (net $, kod +1/-1/0, cikis j)."""
    n = len(c)
    TPL = tp + cost
    sf = -(s - cost)
    j = j0
    while True:
        if j > j0 and sm[j] >= exit_s:
            return (o[j] - e) * d - cost, 0, j
        if kotu == 1:
            if d > 0: p1 = l[j]; p2 = h[j]
            else: p1 = h[j]; p2 = l[j]
        elif c[j] >= o[j]:
            p1 = l[j]; p2 = h[j]
        else:
            p1 = h[j]; p2 = l[j]
        for q in range(4):
            if j == j0 and q <= q0:
                continue
            if q == 0: p = o[j]
            elif q == 1: p = p1
            elif q == 2: p = p2
            else: p = c[j]
            fav = (p - e) * d
            if fav <= sf:
                if q == 0: return fav - cost, -1, j
                return sf - cost, -1, j
            if fav >= TPL:
                if q == 0: return fav - cost, 1, j
                return TPL - cost, 1, j
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30:
            return (c[j] - e) * d - cost, 0, j
        j += 1


# girisler (surum 75 kurali)
EJ = np.full(ND, -1, np.int64); EQ = np.zeros(ND, np.int64); ED = np.zeros(ND, np.int64); EE = np.zeros(ND)
for k in range(ND):
    up = DO[k] + K * DR[k]; dw = DO[k] - K * DR[k]
    j, q, d, e = M.cross(o, h, l, c, sm, DA[k], DB[k], up, dw, FS, M.LAST_S)
    EJ[k] = j; EQ[k] = q; ED[k] = d; EE[k] = e
rng = np.random.default_rng(77)
RD = rng.choice(np.array([-1, 1]), ND)


def run(lot_fn, sp, kotu=0, ydir=1, rnd=False):
    """Gun gun sonuc ($, 200 $ hesap). lot_fn(k, e) -> lot. Donus: res ($, islem yoksa nan), kod, lot."""
    res = np.full(ND, np.nan); cd = np.zeros(ND, np.int64); LT = np.zeros(ND); MN = np.full(ND, np.nan)
    for k in range(ND):
        j = EJ[k]
        if j < 0: continue
        e = EE[k]; d = int(RD[k]) if rnd else int(ED[k]) * ydir
        lot = lot_fn(k, e)
        lmax = 0.9 * BAL * LEV / (100.0 * e)
        lot = max(0.01, min(lot, lmax))
        lot = np.floor(lot * 100 + 1e-9) / 100
        oz = lot * 100
        s = RISK / oz; tp = HEDEF / oz
        r, code, x = walk2(o, h, l, c, tmin, sm, j, EQ[k], e, d, s, tp, e * sp, M.EXIT_S, kotu)
        v = max(r * oz, -BAL)                       # negatif bakiye korumasi: en cok 200 $
        res[k] = v; cd[k] = code; LT[k] = lot; MN[k] = tmin[x] - tmin[j]
    run.mn = MN
    return res, cd, LT


def ozet(res, cd, mask):
    g = res[mask]; c2 = cd[mask]
    n = len(g); tr = ~np.isnan(g)
    gv = np.where(tr, g, 0.0)
    hit = (c2 == 1) & tr; lost = tr & (gv <= -RISK + 0.5); ex = tr & (c2 == 0)
    sd = gv.std(ddof=1) if n > 2 else np.nan
    t = gv.mean() / sd * np.sqrt(n) if sd and sd > 0 else np.nan
    exm = gv[ex].mean() if ex.any() else 0.0
    return dict(n=n, islem=tr.mean() * 100, hit=hit.mean() * 100, lost=lost.mean() * 100, ex=ex.mean() * 100, exm=exm,
                gun=gv.mean(), ay=gv.mean() * 22, t=t)


def satir(ad, res, cd, LT=None):
    s = []
    for pn, mk in PER:
        z = ozet(res, cd, mk)
        s.append('%+7.1f $ (+1000 %%%4.1f, -200 %%%4.1f)' % (z['gun'], z['hit'], z['lost']))
    yaz('  %-34s| %s' % (ad, ' | '.join(s)))


yaz('SURUM 77: "GUNLUK EN AZ 1000 DOLAR" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin, %d islem gunu (2022-26).' % bas.sum())
yaz('Hesap her gun 200 $: tek islem, stop = -190 $ (bakiyenin tamami), hedef +1000 $; +1000 gelirse cekilir, 200 giderse ertesi gun yeniden 200.')
yaz('Giris surum 75 kirilimi (TR 10:00 sonrasi). Rastgele yuruyuste hedefin once gelme olasiligi 190 / 1190 = %16; gun basi beklenti ~0 $ eksi spread.')
yaz('Tablo: gunde ortalama $ (bugun +1000 alinan gun %, 200 $ kaybedilen gun %). Islemsiz gunler 0 sayildi.')
yaz()

LOTS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0)
FS_ = (0.25, 0.5, 1.0, 1.5, 2.0)
for kotu, kad in ((0, 'MOTOR YOLU'), (1, 'KOTU YOL (ayni mumda stop once)')):
    yaz('%d) %s, panel spread. Donemler: %s' % (1 + kotu, kad, ' | '.join(p for p, _ in PER)))
    for L in LOTS:
        r, cdd, LT = run(lambda k, e, L=L: L, P.SP, kotu)
        satir('sabit %.2f lot (stop %.1f $ fiyat)' % (L, RISK / (L * 100)), r, cdd)
    for f in FS_:
        r, cdd, LT = run(lambda k, e, f=f: HEDEF / (f * DR[k]) / 100.0, P.SP, kotu)
        satir('hedef = %.2f x dunku aralik' % f, r, cdd)
    yaz()

yaz('3) YON BILGISI BIR SEY KATIYOR MU (motor yolu, panel spread, sabit 0.3 lot ve hedef = 1 x aralik)')
for ad, fn in (('sabit 0.3 lot', lambda k, e: 0.3), ('hedef = 1 x aralik', lambda k, e: HEDEF / DR[k] / 100.0)):
    r, cdd, _ = run(fn, P.SP, 0, 1); satir(ad + ' kirilim yonu', r, cdd)
    r, cdd, _ = run(fn, P.SP, 0, -1); satir(ad + ' TERS yon', r, cdd)
    r, cdd, _ = run(fn, P.SP, 0, 1, True); satir(ad + ' RASTGELE yon', r, cdd)
    r, cdd, _ = run(fn, 0.0, 0, 1); satir(ad + ' spread 0', r, cdd)
    r, cdd, _ = run(fn, P.SP2, 0, 1); satir(ad + ' ZOR spread', r, cdd)
yaz()

# secim yalniz A (2022-24), iki yolun ortalamasi. HEDEF ICIN: A'da +1000 gunu en sik olan ayar. ORTALAMA ICIN: A'da gunde $ en iyi olan.
cands = [('sabit %.2f lot' % L, (lambda k, e, L=L: L)) for L in LOTS] + \
        [('hedef = %.2f x aralik' % f, (lambda k, e, f=f: HEDEF / (f * DR[k]) / 100.0)) for f in FS_]
sc_hit = []; sc_gun = []
for ad, fn in cands:
    za = ozet(*run(fn, P.SP, 0)[:2], PER[0][1]); zb = ozet(*run(fn, P.SP, 1)[:2], PER[0][1])
    sc_hit.append((za['hit'] + zb['hit']) / 2); sc_gun.append((za['gun'] + zb['gun']) / 2)
ih = int(np.argmax(sc_hit)); ig = int(np.argmax(sc_gun))
SEC = (('4a) HEDEF ICIN SECILEN (A\'da +1000 gunu en sik, %%%.1f)' % sc_hit[ih], cands[ih]),
       ('4b) ORTALAMA ICIN SECILEN (A\'da gunde $ en iyi, %+.1f $)' % sc_gun[ig], cands[ig]))
for baslik, (bad, bfn) in SEC:
    yaz('%s: %s' % (baslik, bad))
    for kotu in (0, 1):
        r, cdd, LT = run(bfn, P.SP, kotu); MN = run.mn
        yaz('  %s:' % ('motor yolu' if kotu == 0 else 'kotu yol'))
        for pn, mk in PER:
            z = ozet(r, cdd, mk)
            sel = mk & ~np.isnan(r)
            lt = LT[sel]; mh = MN[sel & (cdd == 1)]; ml = MN[sel & (r <= -RISK + 0.5)]
            yaz('    %-14s gunde %+7.1f $, ayda (22 gun) %+6.0f $, t %+.2f | islemli %%%3.0f, +1000 %%%4.1f, -200 %%%4.1f, '
                'gun sonu %%%4.1f (ort %+.0f $) | lot medyan %.2f | hedefe medyan %s dk, stopa %s dk' %
                (pn, z['gun'], z['ay'], z['t'], z['islem'], z['hit'], z['lost'], z['ex'], z['exm'],
                 np.median(lt) if len(lt) else 0, '%.0f' % np.median(mh) if len(mh) else '-', '%.0f' % np.median(ml) if len(ml) else '-'))
    yaz()

yaz('5) 22 ISLEM GUNLUK AYLAR (2022-26, her gun baslangicli pencere): net (cekilen - yatirilan), yatirilan 200 $ toplami, +1000 gunu sayisi')
for baslik, (bad, bfn) in SEC:
    for kotu, ad in ((0, 'motor yolu'), (1, 'kotu yol')):
        rr = run(bfn, P.SP, kotu)[0]
        v = np.where(np.isnan(rr), 0.0, rr)[bas]
        W = 22; nets = []; deps = []; hits = []
        for i in range(len(v) - W + 1):
            w = v[i:i + W]
            deps.append((w <= -RISK + 0.5).sum() * BAL); hits.append((w >= HEDEF - 0.5).sum()); nets.append(w.sum())
        nets = np.array(nets); deps = np.array(deps); hits = np.array(hits)
        yaz('  %-22s %-10s net medyan %+6.0f $, kotu %%10 %+6.0f, iyi %%10 %+6.0f | yatirilan medyan %4.0f $ (en cok %4.0f) | '
            '+1000 gunu medyan %d (hic olmayan ay %%%.0f) | net eksi ay %%%.0f' %
            (bad, ad, np.median(nets), np.percentile(nets, 10), np.percentile(nets, 90), np.median(deps), deps.max(),
             np.median(hits), (hits == 0).mean() * 100, (nets < 0).mean() * 100))
yaz()
yaz('6) GUNDE ORTALAMA 1000 $ ICIN (surum 75 kirilimi, gunde 1 islem, 0.01 lotta gunde $ ve stop medyani ile): gereken lot ve %5 riskle sermaye')
r75, d75, e75, s75, c75, j75 = M.s1_run(o, h, l, c, tmin, sm, DA, DB, DR, DO, np.ones(ND, np.bool_), K, 0.75, 0.0, 0.0, 0.0, 0.0,
                                        FS, M.LAST_S, P.SP, 1, 0.0)
for pn, mk in PER:
    g = np.where(np.isnan(r75[mk]), 0.0, r75[mk]).mean()
    st = np.nanmedian(s75[mk & ~np.isnan(r75)])
    if g > 0:
        lot = HEDEF / g * 0.01
        yaz('  %-14s 0.01 lotta gunde %+.2f $ -> %.1f lot, tek zararli islem ~%.0f $, sermaye ~%.0f $' % (pn, g, lot, lot * 100 * st, lot * 100 * st / 0.05))
    else:
        yaz('  %-14s 0.01 lotta gunde %+.2f $ -> ortalama eksi, hicbir lotla olmaz' % (pn, g))
yaz()
yaz('NOT: 1:200 (Strategy Tester) teminatla en buyuk lot 10 kat kucuk (~0.1 lot): hedef 1000 $ icin 100 $ fiyat hareketi gerekir.')

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_77_gunluk_1000.txt'), 'w') as f:
    f.write('\n'.join(out) + '\n')
