"""15 Aralik 2026: "Gunluk 300 kazanmak en az" (surum 58 gunluk hedefi 60 $; kullanici en az 300 $ / gun istiyor). GUN GUN SONUC:
surum 58 sepeti (5 x 0.03 ayni anda, stop yok, +20 $, RSI 72/28, trend koruma 60 dk %0.25, kurtarma -150 -> -50) gunluk hedef 300 / 60,
surum 57 (en gec 15 dk, koruma yok), surum 58 + en gec 15 dk, ve daha buyuk sepetler (5 x 0.06 +40 $, 5 x 0.10 +60 $, 5 x 0.15 +100 $).
Her gunun kari (kapanan, gun basindan gun basina), +300 / +60 olan gun payi, 200 $ giden gun payi, $/gun. 22 islem gunluk 112 pencere.
  python3 -I altin_gunluk_300.py  (sonuc: altin_gunluk_300.csv, ozet altin_gunluk_300.txt)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
from altin_zarar_cozum import guard
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run16d(o, h, l, c, sig, sigb, wrelax, win, dstart, k0, k_stop, oz, narr, btp_fix, sp, target, lockf, lockmin, stake, resR, resT):
    """altin_zarar_cozum.run16 (sepet stopu yok) + GUNLUK SONUC: her gun basinda (kapanan kar toplami, 200 $ gitme sayisi) kaydi.
    Donus: net, batma, sepet, gun basi kapanan kar dizisi, gun basi batma dizisi."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; t0 = k0; nw = 0; nb = 0; resc = False; resn = False
    dp = np.empty(400); dw = np.empty(400, np.int64); nd = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            if nd < 400 and k < k_stop:
                dp[nd] = E + out - dep; dw[nd] = nw; nd += 1
            dreal = 0.0; ddone = False
            if not op: t0 = k
        if op:
            if resn: resc = True
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if E + worst <= 0.0:
                op = False; nw += 1; dep += stake; E = stake; peak = 0.0; wait = k + 1; t0 = k + 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                E += (lv - P) if po > lv - P else po
                op = False; nb += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1; t0 = k + 1
                continue
            btp = resT if resc else btp_fix
            r = 0.0; done = False
            fc = q * d * (c[k] - e) - cost
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1; t0 = k
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
            elif resR > 0.0 and worst <= -resR:
                resn = True
        if (not op) and k >= k_stop:
            if nd < 400:
                dp[nd] = E + out - dep; dw[nd] = nw; nd += 1
            return E + out - dep, nw, nb, dp[:nd], dw[:nd]
        s = sig[k]
        if s == 0 and k - t0 >= wrelax: s = sigb[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s; m = narr[k]
            q = oz * m; cost = q * e * sp; op = True; resc = False; resn = False
    if op: E += q * d * (c[n - 1] - e) - cost
    if nd < 400:
        dp[nd] = E + out - dep; dw[nd] = nw; nd += 1
    return E + out - dep, nw, nb, dp[:nd], dw[:nd]

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    sa = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64); sb = np.where(rsi >= 50, -1, 1).astype(np.int64)
    ch60 = (cs / cs.shift(60) - 1).fillna(0).values * 100
    ga, gb = guard(sa, ch60, 0.25), guard(sb, ch60, 0.25)
    n5 = np.full(len(c), 5, np.int64)
    BIG = 10**9
    # ad, siga, sigb, W, oz (ons/emir), hedef $, gunluk hedef, kurtarma R, Tr
    cfg = [('surum 58, gun +60', ga, gb, BIG, 3.0, 20.0, 60.0, 150.0, -50.0),
           ('surum 58, gun +300', ga, gb, BIG, 3.0, 20.0, 300.0, 150.0, -50.0),
           ('surum 58 + en gec 15 dk, gun +300', ga, gb, 15, 3.0, 20.0, 300.0, 150.0, -50.0),
           ('surum 57 (en gec 15 dk, koruma yok), gun +300', sa, sb, 15, 3.0, 20.0, 300.0, 0.0, 0.0),
           ('surum 58, 5 x 0.06, +40 $, gun +300', ga, gb, BIG, 6.0, 40.0, 300.0, 150.0, -50.0),
           ('surum 58, 5 x 0.10, +60 $, gun +300', ga, gb, BIG, 10.0, 60.0, 300.0, 150.0, -50.0),
           ('surum 58, 5 x 0.15, +100 $, gun +300', ga, gb, BIG, 15.0, 100.0, 300.0, 150.0, -50.0)]
    sp = 0.000054
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for name, s1, s2, W, oz, tg, H, R, Tr in cfg:
        per = {True: [], False: []}; res = np.empty((len(starts), 3))
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            net, nw, nb, dp, dw = run16d(o, h, l, c, s1, s2, W, T.win, T.dstart, A.D0[d0], A.D1[d1], oz, n5, tg, sp, H, 0.75, 100.0, 200.0, R, Tr)
            res[i] = (net, nw, nb)
            per[bool(yrw[i] <= 2024)].append(np.column_stack([np.diff(dp), np.diff(dw)]))
        net, nw, nb = res.T
        rd = run16d(o, h, l, c, s1, s2, W, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], oz, n5, tg, sp, H, 0.75, 100.0, 200.0, R, Tr)
        ddec = np.diff(rd[3])
        row = dict(ayar=name)
        for key, flag in (('a', True), ('b', False)):
            X = np.vstack(per[flag]); g = X[:, 0]
            row[f'gun300_{key}'] = (g >= 299.5).mean(); row[f'gun100_{key}'] = (g >= 99.5).mean(); row[f'gun60_{key}'] = (g >= 59.5).mean()
            row[f'arti_gun_{key}'] = (g > 0).mean(); row[f'gitti_gun_{key}'] = (X[:, 1] > 0).mean()
        row.update(gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), sepet_gun=nb.mean() / 22,
                   aralik=rd[0], aralik_batma=rd[1], aralik_gun300=int((ddec >= 299.5).sum()), aralik_gun=len(ddec))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_gunluk_300.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250)
    print(df.round(3).to_string(index=False))
    print(f'{time.time() - t0:.0f} sn')
