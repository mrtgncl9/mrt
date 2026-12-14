"""15 Aralik 2026: "Bot zarar etmiyor ama islem girdi yere bak, bakiye yetmese hesap biterdi. Cozum ne?"
Sepetin girdigi yer: (1) hepsi birden (surum 42-48) ile KADEMELI GIRIS (1 islemle ac, fiyat her X $ ters gidince 1 ekle) karsilastirmasi,
(2) uyum4 + dipte satma / tepede alma filtresi (RSI 30 / 70), (3) RSI asiri uc geri donus. 4 yon x 5 giris x 4 hedef x 2 islem sayisi = 160 ayar.
Akis altin_en_iyi_ayar.py ile ayni (200 $, kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $; 22 islem gunluk 112 pencere).
derin_pay: en kotu anda bakiyenin %50si eksiye dusen sepetlerin payi.
  python3 -I altin_kademeli.py  (sonuc: altin_kademeli.csv, ozet altin_kademeli.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run9(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nmax, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake):
    """Stopsuz sepet + KADEMELI EKLEME: sepet 'first' islemle acilir (0 = hepsi), fiyat her 'step' $ ters gidince 1 islem eklenir
    (en fazla m = E // ptb). Hedef: btp_fix > 0 ise toplam sabit, degilse islem basina tpt. Akis run8 ile ayni (kilitte kar cekilir,
    200 $ biterse yeniden 200 $). Donus: net, batma, sepet, derin (en kotu anda bakiyenin %50'si eksi olan sepet)."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; nw = 0; nb = 0; cnt = 0; m = 0; last = 0.0; deep = 0; isdeep = False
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
                        e = (e * q + px * oz) / (q + oz); q += oz; cost += oz * px * sp; cnt += 1; last = px; added = True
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
            return E + out - dep, nw, nb, deep
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; m = nmax
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > nmax: m = nmax
            cnt = m if first == 0 else min(first, m)
            q = oz * cnt; cost = q * e * sp; op = True; last = e; isdeep = False
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb, deep

if __name__ == '__main__':
    S = YY.signals()
    d = A.M.c.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    u4 = S['uyum4']
    S['uyum4_dipte_satma'] = np.where((u4 == -1) & (rsi > 30), -1, np.where((u4 == 1) & (rsi < 70), 1, 0)).astype(np.int64)
    yonler = ['rastgele', 'uyum4', 'uyum4_dipte_satma', 'rsi_asiri_geri']
    giris = {'hepsi birden': (0, 0.0), '1 + her 2 $': (1, 2.0), '1 + her 4 $': (1, 4.0), '1 + her 6 $': (1, 6.0), '1 + her 10 $': (1, 10.0)}
    hedef = {'toplam 20': (20.0, 0.0), 'toplam 40': (40.0, 0.0), 'islem basi 5': (0.0, 5.0), 'islem basi 10': (0.0, 10.0)}
    boy = {'50 $/islem': 50.0, '100 $/islem': 100.0}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for yn, gn, hn, bn in itertools.product(yonler, giris, hedef, boy):
        sig = S[yn]; fi, st = giris[gn]; bf, tp = hedef[hn]; ptb = boy[bn]
        res = np.empty((len(starts), 4))
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            res[i] = run9(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, 8, ptb, fi, st, bf, tp, 0.0001, 300.0, 0.75, 100.0, 200.0)
        dn_, dw, db, dd = run9(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, 8, ptb, fi, st, bf, tp, 0.0001, 300.0, 0.75, 100.0, 200.0)
        net, nw, nb, dp = res.T
        rows.append(dict(yon=yn, giris=gn, hedef=hn, boy=bn, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                         arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                         derin_pay=dp.sum() / max(nb.sum(), 1), sepet_gun=nb.mean() / 22, aralik=dn_, aralik_batma=dw))
    df = pd.DataFrame(rows); df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_kademeli.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
