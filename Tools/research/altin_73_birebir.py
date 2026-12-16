"""SURUM 73: VIDEODAKI BOTUN "AYNISI" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Kullanici: "kar edecek oyle aynisini yap botun". Videodaki gibi: gun hedefi yok, sepet bakiyeyi ikiye katlayinca kapanir, stop yok
(bakiye sifirlaninca biter), lot her sepette yeni bakiyeden (1 lot / 200 $, 1:2000 teminat siniri), emirler sepete tek tek eklenir
(videoda saniyeler icinde; 1 dk veride hepsi ayni anda sayilir). Para cekilmez, eklenmez.
Soru 1: 200 $ ile TR 10:00'da baslayip gun boyu katlarsa gun sonu bakiye dagilimi.
Soru 2: 200 $ ile basla, gunler boyunca katla (en cok 22 islem gunu): 1 000 / 10 000 $'a mi varir, sifirlanir mi?
Dakika ici yol: yukselen mumda acilis -> dip -> tepe -> kapanis, dusende acilis -> tepe -> dip -> kapanis.
  BTC1M=<duzeltilmis pkl> python3 -I altin_73_birebir.py   -> altin_73_birebir.txt"""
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
ATT = {'TR 10:00': (2 * 60 - 1020) % 1440}


@njit(cache=True)
def run(o, h, l, c, sm, tmin, j0, b, jx, dday, dopen, mode, usdlot, T, S, spf, bal0, target, wipe, lev, exit_s, last_s):
    """Donus: sepet sayisi, kazanan, gun sonu bakiye - bal0, hedefe vardi mi, sifirlandi mi, sepette gecen dakika toplami, en derin sepet (bakiye %)."""
    nn = len(c)
    j = j0; cnt = 0; win = 0; bal = bal0; mins = 0.0; worst = 0.0; mx = bal0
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
        if bal > mx: mx = bal
        cnt += 1
        if pnl > 0: win += 1
        if target > 0 and bal - bal0 >= target:
            reached = 1; break
        if bal < wipe:
            wiped = 1; break
        if done: break
        j = jj + 1
        if j < nn and j < b and tmin[j] - tmin[jj] >= 30: break
    return cnt, win, bal - bal0, reached, wiped, mins, worst, mx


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
out = []
def yaz(x=''):
    print(x); out.append(x)

def gun(i, mode, bal, target, spf=P.SP, usdlot=200.0, T=1.0, S=1.0):
    g, a, b, jx, d, js, dop = days[i]
    j0 = max(js['TR 10:00'], a + 5)
    if j0 >= b or sm[j0] > LAST_S: return None
    return run(o, h, l, c, sm, tmin, j0, b, jx, d, dop, MODES.index(mode), usdlot, T, S, spf, bal, target, 20.0, 2000, EXIT_S, LAST_S)

yaz(__doc__.split('\n')[0]); yaz(f'{len(days)} islem gunu. Sepet: 1 lot / 200 $ (1:2000 siniri), hedef bakiyenin %100\'u, stop yok, panel spread.'); yaz('')
yaz('1) TEK GUN: 200 $ ile TR 10:00, gun boyu katla (hedef yok). Gun sonu ortalama bakiye / gun sonu 20 $ alti % / gun icinde bakiyenin')
yaz('   ulastigi en yuksek: 400+ % / 800+ % / 1600+ % / 3200+ % (video gibi o an durdurulsa) / gunde sepet:')
for mode in MODES:
    for pn, a0, b0 in PER:
        idx = np.nonzero((GUN >= a0) & (GUN < b0))[0]
        ends = []; nb = []; mxs = []
        for i in idx:
            r = gun(i, mode, 200.0, 0.0)
            if r is None: continue
            ends.append(200.0 + r[2]); nb.append(r[0]); mxs.append(r[7])
        e = np.array(ends); m = np.array(mxs)
        yaz(f'  {mode:8s} {pn:15s}: ort {e.mean():8.1f} $ | sifir %{(e < 20).mean()*100:4.1f} | en yuksek 400+ %{(m >= 400).mean()*100:4.1f} | 800+ %{(m >= 800).mean()*100:4.1f}'
            f' | 1600+ %{(m >= 1600).mean()*100:4.1f} | 3200+ %{(m >= 3200).mean()*100:4.1f} | sepet {np.mean(nb):4.1f}')
    yaz('')
yaz('2) GUNLER BOYU KATLA: 200 $ ile her islem gunu ayri baslangic, para cekilmez, en cok 22 islem gunu:')
yaz('   20 $ altina inen % / 1 000 $\'a dokunan % / 10 000 $\'a varan % / 22 gun sonra ortanca bakiye / sifirlananlarda ortanca gun')
for mode in ('kirilim', 'son1', 'rastgele'):
    for pn, a0, b0 in PER[:4]:
        idx = np.nonzero((GUN >= a0) & (GUN < b0))[0]
        wiped = []; r1k = []; r10k = []; endb = []; wd = []
        for s0 in idx:
            bal = 200.0; hit1 = False; hit10 = False; w = False; k = 0
            for i in range(s0, min(s0 + 22, len(days))):
                r = gun(i, mode, bal, 10000.0 - bal)
                if r is None: continue
                if r[7] >= 1000: hit1 = True
                bal = max(0.0, bal + r[2]); k += 1
                if bal >= 10000: hit10 = True; break
                if bal < 20: w = True; wd.append(k); break
            wiped.append(w); r1k.append(hit1); r10k.append(hit10); endb.append(bal)
        yaz(f'  {mode:8s} {pn:15s}: sifir %{np.mean(wiped)*100:5.1f} | 1 000 $ %{np.mean(r1k)*100:4.1f} | 10 000 $ %{np.mean(r10k)*100:4.1f}'
            f' | ortanca son {np.median(endb):7.1f} $ | sifirlanma ortanca {np.median(wd) if wd else 0:.0f}. gun')
    yaz('')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_73_birebir.txt'), 'w').write('\n'.join(out) + '\n')
