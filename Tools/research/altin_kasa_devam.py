"""14 Aralik 2026: "Kar kilidi devreye girdi kapandi da baska bir cozum yok, bir daha kendi acilmiyor mu?"
Kar kilidinden sonra ne yapmali: (0) bot durur, kar cekilir (surum 46); (1) 1 dk sonra kendi devam, yeni baslangic (kasa yok);
(2) 1 dk sonra kendi devam + KASA: kilitlenen kar bir daha riske girmez, her tur en fazla 200 $ kaybeder, biterse bot durur (surum 47).
Stopsuz sepet +20 $, 50 $ / islem (en fazla 8), kilit %75 / 100 $, M1 uyum4, 200 $, 1:2000; 22 islem gunluk 112 pencere 2022-26.
  python3 -I altin_kasa_devam.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x', 'kutuphane']
import numpy as np
from numba import njit
import altin_stopsuz as T
import altin_m1_yon as Mx
A = T.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run6(o, h, l, c, sig, win, dstart, oz, nmax, btp, sp, target, k0, k_stop, E0, ptb, lockf, lockmin, mode, R, pause):
    """Stopsuz sepet + bakiyeye gore islem (ptb $ / islem) + kar kilidi.
    mode 0: kilitten sonra bot durur (surum 46). mode 1: pause dk sonra kendi devam eder, yeni baslangic (kasa yok, tum bakiye riskte).
    mode 2: pause dk sonra kendi devam eder; KASA: kilitlenen kar bir daha riske girmez, her tur en fazla R $ kaybedebilir;
            R biterse bot tamamen durur. Islem sayisi riskteki paraya gore.
    Donus: son bakiye, kilit sayisi, risk bitti / sifirlandi mi."""
    n = len(c); E = E0; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    base = 0.0; peak = 0.0; nl = 0; wait = 0
    Rr = R if R < E0 else E0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        P = E - E0
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if mode == 2 and P + worst <= base - Rr:
                E += (base - Rr - P) if po > base - Rr - P else po
                return E, nl, True
            if E + worst <= 0.0:
                return 0.0, nl, True
            lv = lockf * peak
            if peak >= lockmin and (P - base) + worst <= lv:
                E += (lv - (P - base)) if po > lv - (P - base) else po
                op = False; nl += 1
                if mode == 0: return E, nl, False
                base = E - E0; peak = 0.0; wait = k + pause
                continue
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False
                if E - E0 - base > peak: peak = E - E0 - base
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, nl, False
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]
            cap = (E - E0 - base + Rr) if mode == 2 else E
            m = int(cap // ptb)
            if m < 1: m = 1
            if m > nmax: m = nmax
            q = oz * m; cost = q * e * sp; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E, nl, E <= 0.0

S = Mx.signals(); sig = S['uyum4']
vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
dv = np.flatnonzero(T.valid & A.dec)
print('KILITTEN SONRA KENDI DEVAM: stopsuz sepet +20 $, 50 $ / islem (en fazla 8), kilit %75 / 100 $, M1 uyum4, 200 $, 1:2000; 22 islem gunu x 112 pencere', flush=True)
names = {0: 'kilitte dur (surum 46)', 1: '1 dk sonra devam, kasa yok', 2: '1 dk sonra devam + kasa (risk 200 $)'}
for mode in (0, 1, 2):
    fin = []; nls = []; dead = []
    for s0 in starts:
        d0, d1 = vidx[s0], vidx[s0 + 21]
        E, nl, dd = run6(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[d0], A.D1[d1], 200.0, 50.0, 0.75, 100.0, mode, 200.0, 1)
        fin.append(E); nls.append(nl); dead.append(dd)
    fin = np.array(fin); nls = np.array(nls)
    E, nl, dd = run6(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[dv[0]], A.D1[dv[-1]], 200.0, 50.0, 0.75, 100.0, mode, 200.0, 1)
    print(f'{names[mode]:>38} | 22 gun sonra: 200 ustu {(fin > 200).sum():3d}/112, 0-200 arasi {((fin > 0) & (fin <= 200)).sum():3d}, sifir {(fin <= 0).sum():3d} | '
          f'ort son {fin.mean():5.0f} $ ({(fin.mean() - 200) / 22:+6.2f} $/gun), medyan {np.median(fin):5.0f}, en iyi {fin.max():5.0f} | kilit/pencere {nls.mean():4.1f} | 1-10 Ara 200 -> {E:.0f} $ ({nl} kilit)', flush=True)
