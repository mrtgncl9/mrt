"""SURUM 66: "HIZLI ISLEM BULMUYOR" ICIN IKI EK KURAL TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Temel kural (surum 65 K2): islem gunu acilisi (NY 17:00) +- 0.25 x dunku aralik R; ilk gecilen yonde, giris seviyede, stop 0.5 R;
NY 16:55 acilisinda ya da seans bitmeden (30 dk'dan uzun bosluk oncesi son mum kapanisi) kapanir. Maliyet: fiyat x %0.01 (zor spread).
Dikkat: k 0.25 ve stop 0.5 R'de AL'in stopu tam SAT seviyesidir (ve tersi).
TEST 1 (GEC TAKILMA): bot NY saati T'de takilir ve o gun kirilim T'den once olmustur. Secenekler:
  a) bekle (surum 65: o gun islem yok);
  b) katil: ilk kirilim islemi T'de hala aciksa (stop olmadiysa) ayni yonde T'de gir, ayni stop;
  c) yeni stop: ilk kirilim yonunde T'de gir, stop T fiyatindan 0.5 R;
  d) rastgele yon (c'nin iki yonunun ortalamasi).
TEST 2 (STOP OLUNCA TERS ISLEM): ilk islem stop olursa (fiyat karsi seviyeye gelmistir) karsi yonde ikinci islem, stop 0.5 R; gunde en
  fazla 2 (ya da 3) islem. Rastgele kiyas: ayni anda iki yonun ortalamasi.
TEST 3 (STOPTAN SONRA AYNI YONE TEKRAR): ilk islem stop olduktan sonra fiyat ilk seviyeyi yeniden gecerse ayni yonde giris, stop 0.5 R
  (k 0.25 / stop 0.5 R'de bu, test 2'nin 3. islemiyle ayni noktadir; sonuclar da ayni cikar).
Donemler: A = 2022-24 (secim), B = 2025, C = 2026 (10 Ara'ya kadar). Birim: islem basina baz puan (bp) ve 0.01 lotta $.
Ortam: STOPX (stop / R, varsayilan 0.5), CAP (200 $ hesapta 0.01 lot riski / bakiye, varsayilan 0.40), CIKTI_EK (cikti adi eki).
  BTC1M=<duzeltilmis pkl> python3 -I altin_66_test.py   -> altin_66_test.txt
  STOPX=0.3 CAP=0.25 CIKTI_EK=_s0.3_c0.25 ...; STOPX=0.5 CAP=0.25 CIKTI_EK=_s0.5_c0.25 ...   (karsilastirma)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = (nym - 1020) % 1440
tmin = t.values.astype('datetime64[m]').astype(np.int64)
SP = P.SP2
K, M = 0.25, float(os.environ.get('STOPX', '0.5'))      # STOPX: stop = M x dunku aralik
CAP = float(os.environ.get('CAP', '0.40'))               # 200 $ hesapta 0.01 lot riski bakiyenin en fazla bu kadari
EXIT_S = (1015 - 1020) % 1440        # 1435
LAST_S = (990 - 1020) % 1440         # 1410


def path(j):
    return (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])


def walk(j0, q0, d, e, slp, b):
    """j0 mumunun yol noktasi q0'dan (q0 dahil degil) sonra yuru; donus (cikis fiyati, cikis indeksi, neden, yol noktasi)."""
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return o[j], j, 'saat', 0
        pts = path(j)
        start = q0 + 1 if j == j0 else 0
        for q in range(start, 4):
            p = pts[q]
            if (d > 0 and p <= slp) or (d < 0 and p >= slp):
                return (p if q == 0 else slp), j, 'stop', q
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return c[j], j, 'seans', 3
        j += 1
    return c[b - 1], b - 1, 'gun', 3


# gunler
starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
days = []
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    days.append((a, b, R))


def first_cross(a, b, up, dw, jfrom=None, qfrom=-1):
    j = a if jfrom is None else jfrom
    while j < b and sm[j] <= LAST_S:
        pts = path(j)
        for q in range(qfrom + 1 if j == jfrom else 0, 4):
            p = pts[q]
            if p > up: return j, q, 1
            if p < dw: return j, q, -1
        j += 1
    return -1, -1, 0


def res(d, e, x):
    return ((x - e) * d - e * SP), ((x - e) * d - e * SP) / e * 1e4


rows = []
late_rows = []
re_rows = []
LATE_T = (20 * 60, 23 * 60, 2 * 60, 5 * 60, 8 * 60)        # NY saat
for (a, b, R) in days:
    dop = o[a]; up = dop + K * R; dw = dop - K * R
    yr = pd.Timestamp(t[a]).year
    if pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    jx, qx, d = first_cross(a, b, up, dw)
    if d == 0: continue
    lev = up if d > 0 else dw
    e = max(o[jx], up) if (d > 0 and qx == 0) else (min(o[jx], dw) if (d < 0 and qx == 0) else lev)
    slp = e - d * M * R
    x, jo, why, qo = walk(jx, qx, d, e, slp, b)
    usd, bp = res(d, e, x)
    rows.append((yr, 1, d, usd, bp, why, jx, jo, 0.0, 0.0, a))
    # 2. ve 3. islem: stop olduysa karsi yonde, ayni mumdaki stop noktasindan
    nth = 1; jprev, why_prev, dprev, xprev, qprev = jo, why, d, x, qo
    while why_prev == 'stop' and nth < 3 and sm[jprev] <= LAST_S:
        nth += 1
        d2 = -dprev; e2 = xprev; slp2 = e2 - d2 * M * R           # stop noktasinda karsi yone gir
        x2, jo2, why2, q2 = walk(jprev, qprev, d2, e2, slp2, b)
        usd2, bp2 = res(d2, e2, x2)
        xr, _, _, _ = walk(jprev, qprev, -d2, e2, e2 + d2 * M * R, b)     # rastgele kiyas: diger yon
        usdr, bpr = res(-d2, e2, xr)
        rows.append((yr, nth, d2, usd2, bp2, why2, jprev, jo2, (usd2 + usdr) / 2, (bp2 + bpr) / 2, a))
        jprev, why_prev, dprev, xprev, qprev = jo2, why2, d2, x2, q2
    # TEST 3: stop olduktan sonra fiyat ilk seviyeyi yeniden gecerse ayni yonde tekrar giris (stop 0.5 R)
    if why == 'stop' and sm[jo] <= LAST_S:
        jy, qy, dy = first_cross(a, b, up if d > 0 else 1e18, dw if d < 0 else -1e18, jfrom=jo, qfrom=qo)
        if dy == d:
            ey = o[jy] if qy == 0 else (up if d > 0 else dw)
            xy, _, _, _ = walk(jy, qy, d, ey, ey - d * M * R, b); uy, by = res(d, ey, xy)
            xz, _, _, _ = walk(jy, qy, -d, ey, ey + d * M * R, b); uz, bz = res(-d, ey, xz)
            re_rows.append((yr, uy, by, (uy + uz) / 2, (by + bz) / 2))
    # gec takilma
    for T in LATE_T:
        sT = (T - 1020) % 1440
        jT = a + int(np.searchsorted(sm[a:b], sT))
        if jT >= b or sm[jT] > LAST_S: continue
        if jx >= jT: continue                                  # kirilim T'den sonra: normal kural
        eT = o[jT]
        # b) katil: ilk islem T mumunun acilisinda hala aciksa ayni yon, ayni stop
        if jo >= jT and ((d > 0 and eT > slp) or (d < 0 and eT < slp)):
            xb, _, _, _ = walk(jT, 0, d, eT, slp, b); ub, bb = res(d, eT, xb)
        else:
            ub = bb = np.nan
        # c) yeni stop
        xc, _, _, _ = walk(jT, 0, d, eT, eT - d * M * R, b); uc, bc = res(d, eT, xc)
        xr, _, _, _ = walk(jT, 0, -d, eT, eT + d * M * R, b); ur, brr = res(-d, eT, xr)
        beyond = (eT > up) if d > 0 else (eT < dw)
        late_rows.append((yr, T, d, ub, bb, uc, bc, (uc + ur) / 2, (bc + brr) / 2, beyond, a, jT))

X = pd.DataFrame(rows, columns=['yil', 'sira', 'yon', 'usd', 'bp', 'neden', 'jg', 'jc', 'r_usd', 'r_bp', 'gun'])
L = pd.DataFrame(late_rows, columns=['yil', 'T', 'yon', 'b_usd', 'b_bp', 'c_usd', 'c_bp', 'r_usd', 'r_bp', 'otede', 'gun', 'jT'])
X['donem'] = np.where(X.yil <= 2024, 'A 2022-24', np.where(X.yil == 2025, 'B 2025', 'C 2026'))
L['donem'] = np.where(L.yil <= 2024, 'A 2022-24', np.where(L.yil == 2025, 'B 2025', 'C 2026'))
Y = pd.DataFrame(re_rows, columns=['yil', 'usd', 'bp', 'r_usd', 'r_bp'])
Y['donem'] = np.where(Y.yil <= 2024, 'A 2022-24', np.where(Y.yil == 2025, 'B 2025', 'C 2026'))

out = []
def yaz(s=''):
    print(s); out.append(s)

yaz(__doc__.split('\n')[0]); yaz(f'STOP = {M} x dunku aralik, 200 $ hesapta 0.01 lot riski en fazla %{CAP * 100:.0f}'); yaz('')
nd = X[X.sira == 1].groupby('donem').size()
yaz('TEST 2: STOP OLUNCA TERS ISLEM (islem basina bp; 0.01 lotta yil toplam $; rastgele = ayni anda iki yonun ortalamasi)')
for s in (1, 2, 3):
    x = X[X.sira == s]
    parts = []
    for dnm, g in x.groupby('donem'):
        parts.append(f'{dnm}: {len(g):4d} islem, {g.bp.mean():+6.2f} bp' + (f' (rastgele {g.r_bp.mean():+6.2f})' if s > 1 else '') +
                     f', kazanan %{(g.usd > 0).mean()*100:3.0f}')
    yaz(f'  {s}. islem | ' + ' | '.join(parts))
    yaz('           yil $: ' + '  '.join(f'{y} {g.usd.sum():+6.0f}' for y, g in x.groupby('yil')))
yaz('TEST 3: STOPTAN SONRA AYNI YONDE TEKRAR GIRIS (fiyat ilk seviyeyi yeniden gecerse)')
yaz('  ' + ' | '.join(f'{dnm}: {len(g):3d} islem {g.bp.mean():+6.2f} bp (rastgele {g.r_bp.mean():+6.2f}), kazanan %{(g.usd > 0).mean()*100:3.0f}'
                       for dnm, g in Y.groupby('donem')))
yaz('  yil $: ' + '  '.join(f'{y} {g.usd.sum():+5.0f}' for y, g in Y.groupby('yil')))
yaz('')
yaz('TEST 1: GEC TAKILMA (kirilim T\'den once olmus gunler; T = NY saati; bp / islem)')
for T in LATE_T:
    x = L[L['T'] == T]
    trh = f'NY {T//60:02d}:00 (TR {(T//60 + 8) % 24:02d}:00 kis / {(T//60 + 7) % 24:02d}:00 yaz)'
    yaz(f'  {trh}: bu saatte kirilim olmus gun orani %{len(x) / nd.sum() * 100:.0f}')
    for dnm, g in x.groupby('donem'):
        gb = g.dropna(subset=['b_bp'])
        go = g[g.otede]
        yaz(f'    {dnm}: b) katil {len(gb):3d} gun {gb.b_bp.mean():+6.2f} bp | c) yeni stop {len(g):3d} gun {g.c_bp.mean():+6.2f} bp '
            f'(fiyat hala seviyenin otesinde {len(go):3d} gun {go.c_bp.mean():+6.2f}) | d) rastgele {g.r_bp.mean():+6.2f} bp')
    yaz('      yil $ (0.01): b) ' + '  '.join(f'{y} {g.b_usd.sum():+5.0f}' for y, g in x.groupby('yil')) +
        ' | c) ' + '  '.join(f'{y} {g.c_usd.sum():+5.0f}' for y, g in x.groupby('yil')))
yaz('')
yaz('SECIM (yalniz A 2022-24\'e bakarak): c) yeni stop, A\'da 23:00 / 02:00 / 05:00\'te b)\'den iyi; "fiyat hala otede" filtresi A\'da tutarli degil.')
yaz('  Surum 66: bot takildiginda (ya da yeniden baslarsa) bugun kirilim olmus ve bugun K2 islemi acilmamissa, ilk kirilim yonunde hemen girer, stop 0.5 R.')
yaz('  Stop olunca ters islem (test 2) ve ayni yonde tekrar giris (test 3) B/C\'de kaybetti: alinmadi.')
yaz('  Stop 0.5 R kaldi (A\'da 0.3 R\'den iyi: gunluk akista +1.02 / +0.73 $). 200 $ hesapta 0.01 lot riski siniri %40 (surum 65: %25): 2026\'da')
yaz('  dunku aralik cogu gun 100 $\'in ustunde, %25 sinirla gunlerin ancak yarisinda islem acilabiliyordu. A bu siniri ayirt etmez (araliklar kucuktu);')
yaz('  bu bir risk tercihi: tek stop 200 $\'in %40\'ina (80 $) kadar. Karsilastirma: altin_66_test_s0.5_c0.25.txt, altin_66_test_s0.3_c0.25.txt.')
yaz('')
yaz('GUNLUK AKIS: her islem gunu NY 02:00\'de (TR 10:00 kis / 09:00 yaz) takil, 0.01 lot, o gun tek islem (kirilim olduysa hemen, olmadiysa kirilimda):')
first = X[X.sira == 1].set_index('gun')
for dnm, (y0, y1) in (('A 2022-24', ('2022-01-01', '2025-01-01')), ('B 2025', ('2025-01-01', '2026-01-01')),
                      ('C 2026', ('2026-01-01', '2026-12-11')), ('son 30 gun (10 Kas - 10 Ara 2026)', ('2026-11-10', '2026-12-11'))):
    for T in (2 * 60,):
        lt = L[(L['T'] == T)].set_index('gun')
        vals = []; now = 0; old65 = []; cap = []
        for (a, b, R) in days:
            if not (pd.Timestamp(y0) <= pd.Timestamp(t[a]) < pd.Timestamp(y1)): continue
            sT = (T - 1020) % 1440
            jT = a + int(np.searchsorted(sm[a:b], sT))
            if jT >= b: continue
            if a in lt.index:
                vals.append(lt.loc[a, 'c_usd']); now += 1; old65.append(0.0)
            elif a in first.index and first.loc[a, 'jg'] >= jT:
                vals.append(first.loc[a, 'usd']); old65.append(first.loc[a, 'usd'])
            else:
                vals.append(0.0); old65.append(0.0)
            cap.append(vals[-1] if M * R * 1.0 <= CAP * 200.0 else 0.0)     # 200 $, 0.01 riski CAP'ten fazlaysa islem yok
        v = np.array(vals); w = np.array(old65); z = np.array(cap)
        yaz(f'  {dnm}: {len(v)} gun | surum 66: islemli gun %{(v != 0).mean()*100:.0f} (takilir takilmaz %{now / len(v) * 100:.0f}), gunde {v.mean():+.2f} $, '
            f'kazanan gun %{(v > 0).mean()*100:.0f}, en iyi / en kotu gun {v.max():+.0f} / {v.min():+.0f} $ | surum 65 ayni saatte: islemli gun %{(w != 0).mean()*100:.0f}, gunde {w.mean():+.2f} $')
        yaz(f'      her gun 200 $ ile (risk %2 -> hep 0.01 lot; 0.01 riski {CAP * 200:.0f} $\'dan buyukse islem yok): islemli gun %{(z != 0).mean()*100:.0f}, gunde {z.mean():+.2f} $, '
            f'en iyi / en kotu gun {z.max():+.0f} / {z.min():+.0f} $, +200 $ gun {(z >= 200).sum()}')
yaz('')
# ilk islemin giris saati dagilimi (TR)
g1 = X[X.sira == 1]
ent = pd.to_datetime(t[g1.jg.values]).tz_localize('UTC').tz_convert('Europe/Istanbul')
hh = pd.Series(ent.hour)
yaz('Ilk islemin giris saati (TR, 2022 - 10 Ara 2026, islemlerin %): ' +
    '  '.join(f'{k:02d}-{(k + 2) % 24:02d} %{v*100:.0f}' for k, v in (hh // 2 * 2).value_counts(normalize=True).sort_index().items()))
if os.environ.get('CIKTI_EK', '') == '':
    import altin_64_ea_tekrar as A
    yaz('')
    yaz('SUREKLI ACIK (gec giris yalniz takildigi gun ise yarar; gerisi surum 65 ile ayni). altin_64_ea_tekrar, K2, seans sonu kapanis, risk %2, gun +200 $:')
    for mm in (0.25, 0.40):
        for st in (200.0, 1000.0):
            for (pn, a0, b0) in (('2022-24', '2022-01-01', '2025-01-01'), ('2025 - 10 Ara 2026', '2025-01-01', '2026-12-11'),
                                 ('1 Oca - 10 Ara 2026', '2026-01-01', '2026-12-11'), ('10 Kas - 10 Ara 2026', '2026-11-10', '2026-12-11')):
                bal, mdd, T, dp = A.tekrar(a0, b0, risk=0.02, maxmin=mm, H=200.0, start=st, use=(2,), seans_kapat=True)
                yaz(f'  sinir %{mm*100:.0f} {st:5.0f} $ {pn:21s}: -> {bal:6.0f} $  en buyuk dusus %{mdd*100:3.0f}  islem {len(T):4d}  +200 gun {int((dp >= 200).sum()):2d}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'altin_66_test{os.environ.get("CIKTI_EK", "")}.txt'), 'w').write('\n'.join(out) + '\n')
