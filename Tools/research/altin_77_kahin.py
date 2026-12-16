"""YON MU, KALDIRAC MI? KAHIN TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin.
Kullanici: "200 $ kasayla 1 saat demeden 1000 $'a ulasiyorlar; yonu iyi olan bot 200 $ ile gunde 5000 bile yapar".
Soru: yonu KUSURSUZ bilen bir bot 200 $ hesapla (stop = bakiyenin tamami, -190 $) gunde +1000 / +5000 $'i ne siklikla alir?
Giris: surum 75 giris ani (TR 10:00 sonrasi ilk kirilim) ve ayrica tam TR 10:00 / 14:00 / 17:00 (kirilimdan bagimsiz).
Lot: 1:2000 teminatla en buyuk (~0.9 x 200 x 2000 / (100 x fiyat), 2026'da ~1 lot) ve surum 77 (hedef = 0.25 x dunku aralik).
Yon secenekleri:
  kirilim     = surum 75/77 yonu
  rastgele    = yazi tura
  KAHIN-1S    = 1 saat sonraki fiyati bilir (o yone girer)
  KAHIN-GUN   = gun sonu (TR 00:55) fiyatini bilir
  KAHIN-TAM   = iki yonden hangisinin hedefe once ulasacagini bilir (yol bilgisi; hicbir analiz bunu bilemez: ust sinir)
Spread panel (0.000054 x fiyat). Dakika ici yol motorun yolu.
  BTC1M=<duzeltilmis pkl> python3 -I altin_77_kahin.py   -> altin_77_kahin.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pro_lib as P
import altin_75_motor as M
import altin_77_gunluk_1000 as V      # walk2, girisler (surum 77 testi)

o, h, l, c, sm, tmin, G = V.o, V.h, V.l, V.c, V.sm, V.tmin, V.G
ND = V.ND; DA = V.DA; DB = V.DB; DR = V.DR; bas = V.bas; yr = G.yil.values
PER = (('2022-24', (yr <= 2024) & bas), ('2025', yr == 2025), ('2026', yr == 2026), ('son 30 gun', G.son30.values), ('2022-26', bas))
out = []


def yaz(x=''):
    print(x); out.append(x)


def giris_saat(k, s0):
    """gunun sm >= s0 ilk mumu (acilis fiyatindan giris)."""
    for j in range(DA[k], DB[k]):
        if sm[j] >= s0: return j
    return -1


def gelecek(j, b, dk):
    """j'den dk dakika sonraki ilk mumun acilisi (yoksa gun sonu)."""
    t = tmin[j] + dk
    for x in range(j, b):
        if tmin[x] >= t or sm[x] >= M.EXIT_S: return o[x]
    return c[b - 1]


def kos(entry_mode, lot_mode, hedef):
    """Her gun: (sonuc_al, sonuc_sat, kirilim yonu, 1 saat sonrasi yonu, gun sonu yonu). Sonuc $ (200 $ hesap)."""
    R = np.full((ND, 2), np.nan); KY = np.zeros(ND, int); Y1 = np.zeros(ND, int); YG = np.zeros(ND, int)
    MN = np.full((ND, 2), np.nan)
    for k in range(ND):
        if entry_mode == 'kirilim':
            j = V.EJ[k]; q = V.EQ[k]; e = V.EE[k]; KY[k] = V.ED[k]
        else:
            j = giris_saat(k, M.ny2sm(entry_mode)); q = 0
            if j < 0: continue
            e = o[j]; KY[k] = 0
        if j < 0: continue
        lmax = 0.9 * V.BAL * V.LEV / (100.0 * e)
        lot = lmax if lot_mode == 'max' else min(hedef / (0.25 * DR[k]) / 100.0, lmax)
        lot = max(0.01, np.floor(lot * 100 + 1e-9) / 100); oz = lot * 100
        s = V.RISK / oz; tp = hedef / oz
        for i, d in enumerate((1, -1)):
            r, code, x = V.walk2(o, h, l, c, tmin, sm, j, q, e, d, s, tp, e * P.SP, M.EXIT_S, 0)
            R[k, i] = max(r * oz, -V.BAL); MN[k, i] = tmin[x] - tmin[j]
        Y1[k] = 1 if gelecek(j, DB[k], 60) >= e else -1
        YG[k] = 1 if gelecek(j, DB[k], 10 ** 6) >= e else -1
    return R, KY, Y1, YG, MN


def sec(R, yon):
    """yon +1 -> al sutunu, -1 -> sat."""
    v = np.where(yon > 0, R[:, 0], R[:, 1])
    v[yon == 0] = np.nan
    return v


def tablo(baslik, R, KY, Y1, YG, MN, hedef):
    yaz(baslik)
    rng = np.random.default_rng(7)
    RY = rng.choice(np.array([-1, 1]), ND)
    tam = np.where(R[:, 0] >= R[:, 1], 1, -1)
    sec_ = [('rastgele', RY), ('KAHIN-1S (1 saat sonrasini bilir)', Y1), ('KAHIN-GUN (gun sonunu bilir)', YG),
            ('KAHIN-TAM (yarisi bilir, ust sinir)', tam)]
    if KY.any(): sec_.insert(0, ('kirilim (surum 77)', KY))
    for ad, yon in sec_:
        v = sec(R, yon)
        mn = np.where(yon > 0, MN[:, 0], MN[:, 1])
        s = []
        for pn, mk in PER:
            g = v[mk]; tr = ~np.isnan(g); gv = np.where(tr, g, 0.0)
            hit = (gv >= hedef - 0.5).mean() * 100; lost = (gv <= -V.RISK + 0.5).mean() * 100
            s.append('%+7.0f $ (+%d %%%4.1f, -200 %%%4.1f)' % (gv.mean(), hedef, hit, lost))
        mk = bas & ~np.isnan(v)
        h1 = ((v >= hedef - 0.5) & (mn <= 60))[mk].mean() * 100
        yaz('  %-38s| %s | 1 saatte hedef %%%.1f' % (ad, ' | '.join(s), h1))
    yaz()


yaz('YON MU, KALDIRAC MI? KAHIN TESTI (16 Aralik 2026). 200 $ hesap, stop -190 $ (bakiyenin tamami), gunde tek islem.')
yaz('Tablo: gunde ortalama $ (hedef alinan gun %, 200 $ kaybedilen gun %) | 2022-26 hedefin 1 saat icinde geldigi gun %.')
yaz('Donemler: ' + ' | '.join(p for p, _ in PER))
yaz()
for hedef in (1000.0, 5000.0):
    R, KY, Y1, YG, MN = kos('kirilim', 'max', hedef)
    tablo('HEDEF +%d $, EN BUYUK LOT (1:2000, ~1 lot), giris surum 75 kirilimi' % hedef, R, KY, Y1, YG, MN, hedef)
R, KY, Y1, YG, MN = kos('kirilim', 'r', 1000.0)
tablo('HEDEF +1000 $, SURUM 77 LOTU (hedef = 0.25 x aralik), giris surum 75 kirilimi', R, KY, Y1, YG, MN, 1000.0)
for hh, tr in ((2, '10:00'), (6, '14:00'), (9, '17:00')):
    R, KY, Y1, YG, MN = kos(hh, 'max', 1000.0)
    tablo('HEDEF +1000 $, EN BUYUK LOT, giris tam TR %s (NY %02d:00, kis)' % (tr, hh), R, KY, Y1, YG, MN, 1000.0)

# kirilim yonu ne kadar dogru (gun sonu ve 1 saat sonrasi)
R, KY, Y1, YG, MN = kos('kirilim', 'max', 1000.0)
yaz('KIRILIM YONUNUN DOGRULUGU (fiyat 1 saat sonra / gun sonunda giris yonunde mi):')
for pn, mk in PER:
    m2 = mk & (KY != 0)
    yaz('  %-10s 1 saat %%%.1f, gun sonu %%%.1f' % (pn, (KY[m2] == Y1[m2]).mean() * 100, (KY[m2] == YG[m2]).mean() * 100))
yaz()
# 1 lotta stop kac dakikada / ne kadar fiyat hareketiyle gelir: gun sonunu bilen kahin bile ilk once aleyhte ne kadar gidiyor
yaz('KAHIN-GUN girisinden sonra fiyat once ne kadar ALEYHTE gidiyor (kirilim ani, gun sonu yonunde, en kotu nokta, $ fiyat):')
mae = []
for k in range(ND):
    if not bas[k] or V.EJ[k] < 0: continue
    j = V.EJ[k]; e = V.EE[k]; d = YG[k]; b = DB[k]
    xs = range(j, b)
    w = min(((l[x] - e) if d > 0 else (e - h[x])) for x in xs if sm[x] < M.EXIT_S) if b > j else 0.0
    mae.append(-w)
mae = np.array(mae)
for t in (1.9, 5.0, 10.0, 20.0):
    yaz('  gun icinde en az %4.1f $ aleyhte gidilen gun %%%.0f' % (t, (mae >= t).mean() * 100))
yaz('  (1:2000 ve 200 $ ile ~1 lotta 1.9 $ aleyhte hareket 190 $ = bakiyenin tamami)')

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_77_kahin.txt'), 'w') as f:
    f.write('\n'.join(out) + '\n')
