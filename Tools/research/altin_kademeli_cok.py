"""15 Aralik 2026: "Son surum iyi hos ta tek islem aciyor" (surum 49: 200 $ ile 1 islem + 6 $ terste 1 ekleme).
Sepeti daha COK islemle acan kademeli ayarlar: ilk islem sayisi 1/2/3/4/hepsi x islem basina para 25/50/100 $ (200 $'da en fazla 8/4/2)
x ekleme adimi 3/4/6/8/10 $ x hedef (toplam 20/40 $, islem basi 5/10 $). Yon RSI asiri uc geri donus. Akis altin_kademeli.py ile ayni.
islem_sepet: sepet basina ortalama islem, islem_gun: gunde acilan islem.
  python3 -I altin_kademeli_cok.py  (sonuc: altin_kademeli_cok.csv, ozet altin_kademeli_cok.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run10(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nmax, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake):
    """Stopsuz sepet + KADEMELI EKLEME: sepet 'first' islemle acilir (0 = hepsi), fiyat her 'step' $ ters gidince 1 islem eklenir
    (en fazla m = E // ptb). Hedef: btp_fix > 0 ise toplam sabit, degilse islem basina tpt. Akis run8 ile ayni (kilitte kar cekilir,
    200 $ biterse yeniden 200 $). Donus: net, batma, sepet, derin (en kotu anda bakiyenin %50'si eksi olan sepet)."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; nw = 0; nb = 0; ntr = 0; cnt = 0; m = 0; last = 0.0; deep = 0; isdeep = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            added = False
            if step > 0.0:
                while cnt < m:
                    nx = last - d * step
                    if (d == 1 and wp <= nx) or (d == -1 and wp >= nx):
                        px = nx
                        if (d == 1 and o[k] < nx) or (d == -1 and o[k] > nx): px = o[k]
                        e = (e * q + px * oz) / (q + oz); q += oz; cost += oz * px * sp; cnt += 1; ntr += 1; last = px; added = True
                    else:
                        break
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if worst <= -0.5 * E and not isdeep:
                isdeep = True; deep += 1
            if E + worst <= 0.0:
                op = False; nw += 1; dep += stake; E = stake; peak = 0.0; wait = k + 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                E += (lv - P) if po > lv - P else po
                op = False; nb += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1
                continue
            btp = btp_fix if btp_fix > 0.0 else tpt * cnt
            r = 0.0; done = False
            fc = q * d * (c[k] - e) - cost
            if added:
                if fc >= btp: r = fc; done = True
            elif po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E + out - dep, nw, nb, deep, ntr
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; m = nmax
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > nmax: m = nmax
            cnt = m if first == 0 else min(first, m)
            q = oz * cnt; cost = q * e * sp; op = True; last = e; isdeep = False; ntr += cnt
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb, deep, ntr

if __name__ == '__main__':
    S = YY.signals(); sig = S['rsi_asiri_geri']
    ilk = {'1': 1, '2': 2, '3': 3, '4': 4, 'hepsi': 0}
    boy = {'25 $/islem': 25.0, '50 $/islem': 50.0, '100 $/islem': 100.0}
    adim = (3.0, 4.0, 6.0, 8.0, 10.0)
    hedef = {'toplam 20': (20.0, 0.0), 'toplam 40': (40.0, 0.0), 'islem basi 5': (0.0, 5.0), 'islem basi 10': (0.0, 10.0)}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time(); seen = set()
    for iname, bn, st, hn in itertools.product(ilk, boy, adim, hedef):
        fi = ilk[iname]; ptb = boy[bn]; bf, tp = hedef[hn]
        if fi == 0: st = 0.0
        if (fi, ptb, st, hn) in seen: continue
        seen.add((fi, ptb, st, hn))
        res = np.empty((len(starts), 5))
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            res[i] = run10(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, 8, ptb, fi, st, bf, tp, 0.0001, 300.0, 0.75, 100.0, 200.0)
        dn_, dw, db, dd, dt = run10(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, 8, ptb, fi, st, bf, tp, 0.0001, 300.0, 0.75, 100.0, 200.0)
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(ilk=iname, boy=bn, adim=st, hedef=hn, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                         arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                         derin_pay=dp.sum() / max(nb.sum(), 1), sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22,
                         islem_sepet=ntr.sum() / max(nb.sum(), 1), aralik=dn_, aralik_batma=dw))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_kademeli_cok.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
