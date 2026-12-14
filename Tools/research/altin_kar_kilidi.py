"""Istek (14 Aralik 2026): surum 44 strateji testinde 200 $ -> 916 $, sonra 3 Aralik'ta tek SAT sepeti -872 $ ile hesabi bitirdi
("stopsuz kazaniyor ama cozumu ne, neyde patladi"). Stopsuz sepete eklenebilecek korumalar (8 x 0.03 lot ayni anda, toplam +20 $,
M1 uyum4 yonu, hedefe kadar tut; 200 $; 22 islem gunluk 112 pencere 2022-26; 1-10 Aralik 2026 ayri):
  1) felaket stopu: sepet zarari bakiyenin %25 / %50 / %75'i olunca kapat; teminat sinirli (test cihazi 1:200) ile / olmadan
  2) KAR KILIDI (surum 45): bot kari >= 100 / 200 $ olduktan sonra en yuksek karin %50 / %75'ine inerse kapat, bot durur
  3) kilitten sonra: bot durur / ertesi gun cekmeden devam / her sabah 200 $ ile basla ustunu cek
  python3 -I altin_kar_kilidi.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x', 'kutuphane']
import numpy as np
from numba import njit
import altin_stopsuz as T
import altin_m1_yon as Mx
A = T.A; o, h, l, c = T.o, T.h, T.l, T.c


@njit(cache=True)
def run2(o, h, l, c, sig, win, dstart, dend, oz, nmax, btp, sp, target, carry, k0, k_stop, E0, lev, stop_frac):
    """lev>0: sepetteki islem sayisi teminatla sinirli (her islem 3 ons * fiyat / lev, 0.9 * serbest teminat kurali; test cihazi 1:200 gibi).
    stop_frac>0: sepet zarari sepet acilistaki bakiyenin bu orani olunca hepsi kapanir (felaket stopu)."""
    n = len(c); E = E0; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; nb = 0; q = 0.0; S = 0.0; ns = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            r = 0.0; done = False
            if stop_frac > 0.0 and worst <= -S:
                r = po if po <= -S else -S; done = True; ns += 1
            elif E + worst <= 0.0:
                return 0.0, True, nb, ns
            elif po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
                elif (not carry) and dend[k]: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1
                if E <= 0.0: return 0.0, True, nb, ns
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, False, nb, ns
        if (not op) and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; m = 0
            if lev > 0.0:
                mg = oz * e / lev
                while m < nmax and mg <= 0.9 * (E - m * mg): m += 1
            else:
                m = nmax
            if m < 1: return E, True, nb, ns
            d = sig[k]; q = oz * m; cost = q * e * sp; S = stop_frac * E; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E, E <= 0.0, nb, ns

S = Mx.signals(); sig = S['uyum4']
vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
dv = np.flatnonzero(T.valid & A.dec)
print('M1 uyum4, sepet +20 $, hedefe kadar tut; 22 islem gunluk 112 pencere (2022-26), 200 $ ile baslar; 1-10 Ara 2026 ayri', flush=True)
for lev, lname in ((0.0, '8 islem hep (1:2000 hesap)'), (200.0, 'teminat sinirli (1:200 test)')):
    for sf in (0.0, 0.25, 0.5, 0.75):
        fin = []; dead = []; nstop = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            E, dd, nb, ns = run2(o, h, l, c, sig, T.win, T.dstart, T.dend, 3.0, 8, 20.0, 0.0001, 300.0, 1, A.D0[d0], A.D1[d1], 200.0, lev, sf)
            fin.append(E); dead.append(dd); nstop.append(ns)
        fin = np.array(fin); dead = np.array(dead)
        E, dd, nb, ns = run2(o, h, l, c, sig, T.win, T.dstart, T.dend, 3.0, 8, 20.0, 0.0001, 300.0, 1, A.D0[dv[0]], A.D1[dv[-1]], 200.0, lev, sf)
        print(f'{lname:>28} | felaket stopu {"yok" if sf == 0 else f"bakiyenin %{100*sf:.0f}"} | biten {dead.sum():3d}/112 | 22 gun sonra: medyan {np.median(fin):6.0f} $, '
              f'200 ustu %{100*(fin > 200).mean():3.0f}, ortalama {(fin.mean() - 200) / 22:+6.2f} $/gun | felaket stopu/pencere {np.mean(nstop):.1f} | 1-10 Ara: 200 -> {E:.0f} $ ({nb} sepet)', flush=True)


@njit(cache=True)
def run3(o, h, l, c, sig, win, dstart, dend, oz, nmax, btp, sp, target, k0, k_stop, E0, lev, lockf, lockmin):
    """Stopsuz sepet + KAR KILIDI: botun kari (E - E0) en yuksek kar seviyesinin lockf katina inerse (en yuksek kar >= lockmin iken)
    hepsi kapanir ve bot durur (kullanici kari ceker). Donus: son bakiye, bitti mi, kilit calisti mi, en yuksek bakiye."""
    n = len(c); E = E0; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0; peak = 0.0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            fl = E0 + lockf * peak
            if lockf > 0.0 and peak >= lockmin and E + worst <= fl:
                r = (fl - E) if po > fl - E else po
                E += r
                return E, E <= 0.0, True, E0 + peak
            if E + worst <= 0.0:
                return 0.0, True, False, E0 + peak
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False
                if E - E0 > peak: peak = E - E0
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, False, False, E0 + peak
        if (not op) and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; m = 0
            if lev > 0.0:
                mg = oz * e / lev
                while m < nmax and mg <= 0.9 * (E - m * mg): m += 1
            else:
                m = nmax
            if m < 1: return E, True, False, E0 + peak
            d = sig[k]; q = oz * m; cost = q * e * sp; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E, E <= 0.0, False, E0 + peak

print('KAR KILIDI: M1 uyum4, 8 x 0.03 stopsuz sepet +20 $, 200 $ ile 22 islem gunu (112 pencere 2022-26); kilit calisinca bot durur, kar cekilir', flush=True)
for lev, lname in ((0.0, '1:2000 (8 islem hep)'), (200.0, '1:200 (teminat sinirli)')):
    for lf, lm in ((0.0, 0.0), (0.5, 100.0), (0.5, 200.0), (0.75, 100.0)):
        fin = []; dead = []; lk = []; pk = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            E, dd, kl, p = run3(o, h, l, c, sig, T.win, T.dstart, T.dend, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[d0], A.D1[d1], 200.0, lev, lf, lm)
            fin.append(E); dead.append(dd); lk.append(kl); pk.append(p)
        fin = np.array(fin); dead = np.array(dead); lk = np.array(lk); pk = np.array(pk)
        E, dd, kl, p = run3(o, h, l, c, sig, T.win, T.dstart, T.dend, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[dv[0]], A.D1[dv[-1]], 200.0, lev, lf, lm)
        nm = 'kilit yok' if lf == 0 else f'kilit: karin %{100*lf:.0f}u, kar >= {lm:.0f} $ olunca'
        print(f'{lname:>24} | {nm:>34} | sifirlanan {dead.sum():3d}/112 | kilit calisti {lk.sum():3d} | 200 $ ustunde biten {(fin > 200).sum():3d}/112 | '
              f'en yuksek bakiyesi 400+ olan {(pk >= 400).sum():3d} | ort son {fin.mean():5.0f} $ ({(fin.mean() - 200) / 22:+6.2f} $/gun) | 1-10 Ara 200 -> {E:.0f} $ (en yuksek {p:.0f})', flush=True)


@njit(cache=True)
def run4(o, h, l, c, sig, win, dstart, oz, nmax, btp, sp, target, k0, k_stop, E0, lockf, lockmin, mode):
    """mode 0: kilitten sonra bot tamamen durur. mode 1: kilitten sonra ertesi gun yeni baslangicla devam (para cekilmez).
    mode 2: her gun basi 200 $ ustu cekilir; hesap bittiyse ertesi gun 200 $ yeniden yatirilir (kullanicinin plani).
    Donus: son bakiye, cekilen, yatirilan, kilit sayisi, sifirlanma sayisi."""
    n = len(c); E = E0; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    base = E0; peak = 0.0; out = 0.0; dep = E0; nlock = 0; nwipe = 0; paused = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
            if mode == 2 and not op:
                if E > E0: out += E - E0; E = E0
                elif E <= 0.0: E = E0; dep += E0
                base = E; peak = 0.0
            if paused and mode >= 1 and not op:
                paused = False; base = E; peak = 0.0
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            fl = base + lockf * peak
            if lockf > 0.0 and peak >= lockmin and E + worst <= fl:
                E += (fl - E) if po > fl - E else po
                op = False; nlock += 1; paused = True
                if mode == 0: return E, out, dep, nlock, nwipe
                continue
            if E + worst <= 0.0:
                E = 0.0; op = False; nwipe += 1
                if mode != 2: return E, out, dep, nlock, nwipe
                ddone = True
                continue
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False
                if E - base > peak: peak = E - base
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, out, dep, nlock, nwipe
        if (not op) and (not paused) and E > 0.0 and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; q = oz * nmax; cost = q * e * sp; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E, out, dep, nlock, nwipe

print('8 x 0.03 stopsuz sepet +20 $ (1:2000, 8 islem hep), M1 uyum4, 200 $; 22 islem gunu x 112 pencere 2022-26 (+ 1-10 Ara 2026)', flush=True)
names = {0: 'kilitten sonra bot durur (kar cekilir)', 1: 'kilitten sonra ertesi gun devam (cekmeden)', 2: 'her sabah 200 $ ile basla, ustunu cek'}
for mode in (0, 1, 2):
    for lf, lm in ((0.0, 0.0), (0.75, 100.0), (0.5, 100.0)):
        if mode < 2 and lf == 0.0 and mode == 1: continue
        net = []; wipes = []; locks = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            E, out, dep, nl, nw = run4(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[d0], A.D1[d1], 200.0, lf, lm, mode)
            net.append(E + out - dep); wipes.append(nw); locks.append(nl)
        net = np.array(net)
        E, out, dep, nl, nw = run4(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[dv[0]], A.D1[dv[-1]], 200.0, lf, lm, mode)
        nm = 'kilit yok' if lf == 0 else f'kilit %{100*lf:.0f} (kar >= {lm:.0f})'
        print(f'{names[mode]:>44} | {nm:>22} | 22 gunde net: ort {net.mean():+7.0f} $ ({net.mean()/22:+6.2f} $/gun), medyan {np.median(net):+6.0f}, arti biten %{100*(net>0).mean():3.0f} | '
              f'sifirlanma/pencere {np.mean(wipes):4.1f}, kilit/pencere {np.mean(locks):4.1f} | 1-10 Ara net {E + out - dep:+5.0f} $', flush=True)
