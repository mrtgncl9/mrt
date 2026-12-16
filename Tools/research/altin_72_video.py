"""SURUM 72: KULLANICININ VIDEOSUNDAKI "GOLD SCALPER BOT" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Videoda (TikTok, telefon MT5, XAUUSDm, fiyat ~5083 -> veride yalniz 26 Ocak - 13 Mart 2026): bakiye 5.49 -> 8.25 -> 14.90 -> 32.17 -> 62.71
 -> 161.18 -> 361.58 -> 684.72 $, telefon saati 5:04 -> 5:07 (video 32 sn, kesilmis). Her sepet ayni yonde cok emir (0.01 ... 0.08 lot),
 toplam lot bakiyeyle buyur (5.49 $'da 0.04 lot, 361 $'da ~1.6-2 lot = her ~100-200 $ icin 1 lot), sepet bakiyenin %50-157'si kadar
 kazaninca hepsi kapanir; stop gorunmuyor (361 $'da sepet -227 $'a, bakiye %63 eksiye indi, sonra +174 $ ile kapandi).
 5.49 $'da 0.04 lot 1:2000 ile acilmaz (en cok 0.01): hesap "sinirsiz kaldirac".
Kural (test): sepet = tek pozisyon gibi (toplam lot L, ayni fiyat): L = bakiye / USD_LOT (1:2000'de bos teminatin %90'i ile sinirli),
 hedef +T x bakiye, stop -S x bakiye (S 1 = stop yok, bakiye sifirlanir), sepet kapaninca sonraki mumda yenisi, lot yeni bakiyeden.
 Yon: kirilim (gunun ilk Williams kirilim yonu, kirilim yoksa fiyat gun acilisinin ustu AL), son1 (son kapanan M1 mumu), son5 (son 5 dk),
 ters1 (son mumun tersi), rastgele.
Gun testi: her islem gunu TR 10:00'da 200 $ ile basla; +200 $ (400 $) olunca ya da bakiye 20 $ altina inince o gun biter; NY 16:55 kapanir.
Video testi: 5.49 $ ile basla (sinirsiz kaldirac), 684.72 $'a varmak mi, sifirlanmak mi once (her gun TR 10:00 / 14:00 / 18:00).
Dakika ici yol: yukselen mumda acilis -> dip -> tepe -> kapanis, dusende acilis -> tepe -> dip -> kapanis. Secim yalniz A (2022-24) ile.
  BTC1M=<duzeltilmis pkl> python3 -I altin_72_video.py   -> altin_72_video.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = ((nym - 1020) % 1440).astype(np.int64)
tmin = t.values.astype('datetime64[m]').astype(np.int64)
K = 0.25
EXIT_S = (1015 - 1020) % 1440
LAST_S = (990 - 1020) % 1440
ATT = {'TR 10:00': (2 * 60 - 1020) % 1440, 'TR 14:00': (6 * 60 - 1020) % 1440, 'TR 18:00': (10 * 60 - 1020) % 1440}


@njit(cache=True)
def run(o, h, l, c, sm, tmin, j0, b, jx, dday, dopen, mode, usdlot, T, S, spf, bal0, target, wipe, lev, exit_s, last_s):
    """Donus: sepet sayisi, kazanan, gun sonu bakiye - bal0, hedefe vardi mi, sifirlandi mi, sepette gecen dakika toplami, en derin sepet (bakiye %)."""
    nn = len(c)
    j = j0; cnt = 0; win = 0; bal = bal0; mins = 0.0; worst = 0.0
    pts = np.empty(4)
    reached = 0; wiped = 0
    while j < b and sm[j] <= last_s:
        if mode == 0:
            if jx >= 0 and j > jx: d = dday
            else: d = 1 if o[j] >= dopen else -1
        elif mode == 1: d = 1 if c[j - 1] >= o[j - 1] else -1
        elif mode == 2: d = 1 if o[j] >= o[j - 5] else -1
        elif mode == 3: d = -1 if c[j - 1] >= o[j - 1] else 1
        else: d = 1 if ((j * 2654435761) >> 7) % 2 == 0 else -1
        e = o[j]; cost = e * spf
        L = bal / usdlot
        if lev > 0:
            cap = bal * lev * 0.9 / (100.0 * e)
            if L > cap: L = cap
        L = np.floor(L * 100.0 + 1e-9) / 100.0
        if L < 0.01:
            wiped = 1; break
        vpp = L * 100.0
        tpd = T * bal / vpp; sld = S * bal / vpp - cost
        if sld < 0.0: sld = 0.0
        tpp = e + d * (tpd + cost); slp = e - d * sld
        done = False; x = 0.0; jj = j; deep = 0.0
        while jj < b:
            if jj > j and sm[jj] >= exit_s:
                x = o[jj]; done = True; break
            pts[0] = o[jj]
            if c[jj] >= o[jj]:
                pts[1] = l[jj]; pts[2] = h[jj]
            else:
                pts[1] = h[jj]; pts[2] = l[jj]
            pts[3] = c[jj]
            hit = False
            for q in range(1 if jj == j else 0, 4):
                p = pts[q]
                adv = (e - p) * d
                if adv > deep: deep = adv
                if (d > 0 and p <= slp) or (d < 0 and p >= slp):
                    x = p if q == 0 else slp; hit = True; break
                if (d > 0 and p >= tpp) or (d < 0 and p <= tpp):
                    x = p if q == 0 else tpp; hit = True; break
            if hit: break
            if jj + 1 >= nn or tmin[jj + 1] - tmin[jj] >= 30:
                x = c[jj]; done = True; break
            jj += 1
        if jj >= b:
            x = c[b - 1]; done = True; jj = b - 1
        pnl = vpp * ((x - e) * d - cost)
        dd = vpp * (deep + cost) / bal
        if dd > worst: worst = dd
        mins += jj - j + 1
        bal += pnl
        if bal < 0.0: bal = 0.0                      # Exness: eksi bakiye korumasi
        cnt += 1
        if pnl > 0: win += 1
        if target > 0 and bal - bal0 >= target:
            reached = 1; break
        if bal < wipe:
            wiped = 1; break
        if done: break
        j = jj + 1
        if j < nn and j < b and tmin[j] - tmin[jj] >= 30: break
    return cnt, win, bal - bal0, reached, wiped, mins, worst


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
days = []
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, d = -1, 0
    for j in range(a, b):
        if sm[j] > LAST_S: break
        if h[j] > up and l[j] < dw: d = -1 if c[j] >= o[j] else 1; jx = j; break
        if h[j] > up: d = 1; jx = j; break
        if l[j] < dw: d = -1; jx = j; break
    js = {k: a + int(np.searchsorted(sm[a:b], v)) for k, v in ATT.items()}
    days.append((pd.Timestamp(t[a]), a, b, jx, d, js, o[a]))
GUN = pd.DatetimeIndex([x[0] for x in days])
PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'), ('E video donemi', '2026-01-26', '2026-03-14'))
MODES = ('kirilim', 'son1', 'son5', 'ters1', 'rastgele')
USDLOT = (100.0, 150.0, 200.0, 300.0, 500.0, 1000.0)
TS = (0.10, 0.25, 0.50, 1.00)
SS = (0.50, 1.00)

out = []
def yaz(x=''):
    print(x); out.append(x)


def gunler(mode, usdlot, T, S, spf, bal0, target, wipe, lev, att='TR 10:00'):
    res = np.zeros((len(days), 7))
    for i, (g, a, b, jx, d, js, dop) in enumerate(days):
        j0 = max(js[att], a + 5)
        if j0 >= b or sm[j0] > LAST_S: continue
        res[i] = run(o, h, l, c, sm, tmin, j0, b, jx, d, dop, MODES.index(mode), usdlot, T, S, spf, bal0, target, wipe, lev, EXIT_S, LAST_S)
    return res


yaz(__doc__.split('\n')[0]); yaz(f'{len(days)} islem gunu.'); yaz('')

# 1) video testi: 5.49 $ -> 684.72 $ (sinirsiz kaldirac), her gun 3 baslangic saati
yaz('1) VIDEO: 5.49 $ ile basla, 684.72 $ (125 kat) mi once, sifir (0.01 lot acilamaz) mi? Sinirsiz kaldirac, panel spread, stop yok (S 1).')
yaz('   Her gun TR 10:00 / 14:00 / 18:00 ayri deneme; gun icinde (NY 16:55\'e kadar). varan %, sifirlanan %, kazanan sepet %:')
for mode in MODES:
    for usdlot in (100.0, 150.0, 200.0):
        for T in (0.5, 1.0):
            line = f'  {mode:8s} 1 lot / {usdlot:3.0f} $  sepet hedefi %{T*100:3.0f}:'
            for pn, a0, b0 in PER:
                sel = (GUN >= a0) & (GUN < b0)
                rr = np.vstack([gunler(mode, usdlot, T, 1.0, P.SP, 5.49, 684.72 - 5.49, 0.0, 0, att)[sel] for att in ATT])
                rr = rr[rr[:, 0] > 0]
                line += f' | {pn[:6]} varan %{rr[:, 3].mean()*100:4.1f} sifir %{rr[:, 4].mean()*100:3.0f} kaz %{rr[:, 1].sum()/max(1, rr[:, 0].sum())*100:3.0f}'
            yaz(line)
yaz('')

# 2) gun testi: 200 $ ile, +200 hedef, 1:2000
rows = []
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    for mode in MODES:
        for usdlot in USDLOT:
            for T in TS:
                for S in SS:
                    res = gunler(mode, usdlot, T, S, spf, 200.0, 200.0, 20.0, 2000)
                    for pn, a0, b0 in PER:
                        r = res[(GUN >= a0) & (GUN < b0)]
                        r = r[r[:, 0] > 0]
                        rows.append((sname, mode, usdlot, T, S, pn, len(r), r[:, 2].mean(), r[:, 3].mean(), r[:, 4].mean(), r[:, 0].mean(),
                                     r[:, 1].sum() / max(1, r[:, 0].sum()), r[:, 5].sum() / max(1, r[:, 0].sum()), np.median(r[:, 6])))
X = pd.DataFrame(rows, columns=['spread', 'yon', 'usdlot', 'TT', 'S', 'donem', 'gun_say', 'gun', 'hedef', 'sifir', 'sepet', 'kazanan', 'dk', 'derin'])
A = X[(X.donem == 'A 2022-24') & (X.spread == 'panel')]
yaz('2) GUN TESTI (kullanicinin plani): her gun TR 10:00\'da 200 $, 1:2000 (200 $ ile en cok ~1-1.9 lot), +200 $ olunca ya da 20 $ altinda gun biter.')
yaz('   Sutunlar: gunde $ / +200 gun % / sifirlanan gun % / gunde sepet; A ile siralanmis en iyi 15 ayar (panel spread):')
yaz('  yon      $/lot  hedef  stop | A gunde  +200%  sifir%  sepet  kaz%  dk/sepet | B 2025 gunde +200% sifir% | C 2026 | D son 30 gun | E video donemi')
def q(r, pn, sp='panel'):
    return X[(X.spread == sp) & (X.yon == r.yon) & (X.usdlot == r.usdlot) & (X.TT == r.TT) & (X.S == r.S) & (X.donem == pn)].iloc[0]
for _, r in A.sort_values('gun', ascending=False).head(15).iterrows():
    line = (f'  {r.yon:8s} {r.usdlot:5.0f}  %{r.TT*100:3.0f}  %{r.S*100:3.0f} | {r.gun:+7.2f}  %{r.hedef*100:4.1f}  %{r.sifir*100:4.1f}  {r.sepet:4.1f}  '
            f'%{r.kazanan*100:3.0f}  {r.dk:6.1f}')
    for pn in ('B 2025', 'C 2026', 'D son 30 gun', 'E video donemi'):
        z = q(r, pn)
        line += f' | {z.gun:+7.2f} %{z.hedef*100:3.0f} %{z.sifir*100:3.0f}'
    yaz(line)
yaz('')
yaz(f'   A\'da arti ortalama gunu olan ayar: {(A.gun > 0).sum()} / {len(A)}; her donemde arti: '
    f'{sum(1 for _, r in A.iterrows() if all(q(r, pn).gun > 0 for pn, _, _ in PER[:3]))} / {len(A)}')
yaz('')
yaz('   Yon karsilastirmasi (1 lot / 200 $, hedef %100, stop yok = videoya en yakin; panel): gunde $ / +200 gun % / sifirlanan gun % / kazanan sepet %')
for mode in MODES:
    line = f'  {mode:8s}'
    for pn, _, _ in PER:
        z = X[(X.spread == 'panel') & (X.yon == mode) & (X.usdlot == 200.0) & (X.TT == 1.0) & (X.S == 1.0) & (X.donem == pn)].iloc[0]
        line += f' | {pn[:6]} {z.gun:+7.2f} %{z.hedef*100:3.0f} %{z.sifir*100:3.0f} kaz %{z.kazanan*100:3.0f}'
    yaz(line)
yaz('')
yaz('   Sepet hedefi buyudukce (kirilim yonu, 1 lot / 200 $, stop yok, panel, A): hedef -> gunde $, +200 gun %, sifirlanan gun %, sepet/gun, en derin sepet ortancasi')
for T in TS:
    z = A[(A.yon == 'kirilim') & (A.usdlot == 200.0) & (A.TT == T) & (A.S == 1.0)].iloc[0]
    yaz(f'  hedef %{T*100:3.0f}: {z.gun:+7.2f} $  +200 %{z.hedef*100:4.1f}  sifir %{z.sifir*100:4.1f}  {z.sepet:4.1f} sepet  derin %{z.derin*100:3.0f}')
yaz('')
yaz('   Lot kuculdukce (kirilim, hedef %100, stop yok, panel): $/lot -> A / B / C gunde $, +200 gun %, sifir gun %')
for u in USDLOT:
    line = f'  1 lot / {u:5.0f} $:'
    for pn in ('A 2022-24', 'B 2025', 'C 2026'):
        z = X[(X.spread == 'panel') & (X.yon == 'kirilim') & (X.usdlot == u) & (X.TT == 1.0) & (X.S == 1.0) & (X.donem == pn)].iloc[0]
        line += f' | {pn[:6]} {z.gun:+7.2f} +200 %{z.hedef*100:3.0f} sifir %{z.sifir*100:3.0f}'
    yaz(line)
yaz('')
yaz('   Zor spread (0.37 $), A ile en iyi 5 ayar: gunde $ A / B / C')
for _, r in A.sort_values('gun', ascending=False).head(5).iterrows():
    yaz(f'  {r.yon:8s} {r.usdlot:5.0f} %{r.TT*100:3.0f} %{r.S*100:3.0f}: ' + ' / '.join(f'{q(r, pn, "zor").gun:+7.2f}' for pn in ('A 2022-24', 'B 2025', 'C 2026')))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_72_video.txt'), 'w').write('\n'.join(out) + '\n')
