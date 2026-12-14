"""14 Aralik 2026: kullanici surum 44'u demoda 200 $ ile calistirdi, 14 sepet +20 $ (bakiye 482.80 $), 15. SAT sepeti altin yukari
kacinca -189 $ ve daha fazlasini gordu, bakiye yetti: "ilk islemde bu olsaydi hesap coktan stop olmustu".
Stopsuz sepette islem sayisini bakiyeye gore ayarlamak (her X $ icin 1 islem, en az 1, en fazla 8) + kar kilidi %75 / 100 $ (surum 45).
200 $, 1:2000, M1 uyum4, sepet +20 $; 22 islem gunluk 112 pencere 2022-26; kilit calisinca bot durur (kar cekilir).
  python3 -I altin_bakiye_olcek.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x', 'kutuphane']
import numpy as np
from numba import njit
import altin_stopsuz as T
import altin_m1_yon as Mx
A = T.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run5(o, h, l, c, sig, win, dstart, oz, nmax, btp, sp, target, k0, k_stop, E0, ptb, lockf, lockmin):
    """Stopsuz sepet; sepetteki islem sayisi bakiyeye gore: min(nmax, max(1, bakiye // ptb)) (ptb=0: hep nmax).
    Kar kilidi: kar >= lockmin olduktan sonra en yuksek karin lockf katina inerse kapanir, bot durur.
    Donus: son bakiye, sifirlandi mi, kilit calisti mi, en buyuk acik zarar, sepet sayisi."""
    n = len(c); E = E0; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0; peak = 0.0; mae = 0.0; nb = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if worst < mae: mae = worst
            fl = E0 + lockf * peak
            if lockf > 0.0 and peak >= lockmin and E + worst <= fl:
                E += (fl - E) if po > fl - E else po
                return E, E <= 0.0, True, mae, nb
            if E + worst <= 0.0:
                return 0.0, True, False, mae, nb
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1
                if E - E0 > peak: peak = E - E0
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, False, False, mae, nb
        if (not op) and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]
            m = nmax
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > nmax: m = nmax
            q = oz * m; cost = q * e * sp; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E, E <= 0.0, False, mae, nb

S = Mx.signals(); sig = S['uyum4']
vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
dv = np.flatnonzero(T.valid & A.dec)
print('BAKIYEYE GORE ISLEM SAYISI: stopsuz sepet 0.03 lot x m, toplam +20 $; m = bakiye / X (en az 1, en fazla 8); M1 uyum4; 200 $, 1:2000;', flush=True)
print('22 islem gunu x 112 pencere 2022-26; ilk sepet: 200 $ ile kac islem; dayanabildigi ters hareket = 200 / (3 ons x m)', flush=True)
for ptb in (0.0, 50.0, 75.0, 100.0, 150.0):
    for lf, lm in ((0.0, 0.0), (0.75, 100.0)):
        fin = []; dead = []; lk = []; nbs = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            E, dd, kl, mae, nb = run5(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[d0], A.D1[d1], 200.0, ptb, lf, lm)
            fin.append(E); dead.append(dd); lk.append(kl); nbs.append(nb)
        fin = np.array(fin); dead = np.array(dead); lk = np.array(lk)
        E, dd, kl, mae, nb = run5(o, h, l, c, sig, T.win, T.dstart, 3.0, 8, 20.0, 0.0001, 300.0, A.D0[dv[0]], A.D1[dv[-1]], 200.0, ptb, lf, lm)
        m0 = 8 if ptb == 0 else max(1, min(8, int(200 // ptb)))
        nm = 'hep 8 islem' if ptb == 0 else f'her {ptb:.0f} $ icin 1 islem'
        kn = 'kilit yok' if lf == 0 else 'kilit %75 / 100 $'
        print(f'{nm:>22} (ilk sepet {m0}, {200 / (3 * m0):4.1f} $ dayanir) | {kn:>17} | sifirlanan {dead.sum():3d}/112 | karda durdu {lk.sum():3d} | 200 ustu biten {(fin > 200).sum():3d} | '
              f'ort son {fin.mean():5.0f} $ ({(fin.mean() - 200) / 22:+6.2f} $/gun), medyan {np.median(fin):5.0f} | sepet/pencere {np.mean(nbs):5.1f} | 1-10 Ara 200 -> {E:.0f} $ ({nb} sepet)', flush=True)
