"""15 Aralik 2026: "Biraz hizli olsun, bunu bu kadar bekleyecek" (surum 52: RSI 75/25, ilk sinyal medyan 68 dk). BIRAZ HIZLI:
(a) sabit esik 75 .. 70 ve islem sayisi X / son 60 dk aralik (X 40 / 30 / 20); (b) GEVSEYEN ESIK: sepet yokken ilk W dk sadece 75/25,
W dk sinyal gelmezse 72/28, 70/30 ya da 65/35 de kabul (W 15 / 30 / 45 / 60; sayac sepet kapaninca ve gun basinda sifirlanir).
bekleme: gun icindeki her dakikadan (bot o an takilmis / sepet yeni kapanmis gibi) ilk sepete medyan dk. Akis altin_piyasaya_gore.py
(run13) ile ayni: hepsi ayni anda, +20 $, kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $.
  python3 -I altin_biraz_hizli.py  (sonuc: altin_biraz_hizli.csv, ozet altin_biraz_hizli.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run14(o, h, l, c, sig, sigb, wrelax, win, dstart, k0, k_stop, oz, narr, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake):
    """run13 + GEVSEYEN ESIK: sepet yokken ilk wrelax dakika sadece sig (siki esik), sonra sig veya sigb (gevsek esik).
    Bekleme sayaci sepet kapaninca ve gun basinda sifirlanir."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; t0 = k0; nw = 0; nb = 0; ntr = 0; cnt = 0; k_open = 0; durs = np.empty(n, np.int64); nd = 0; m = 0; last = 0.0; deep = 0; isdeep = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
            if not op: t0 = k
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
                op = False; nw += 1; dep += stake; E = stake; peak = 0.0; wait = k + 1; t0 = k + 1
                durs[nd] = -(k - k_open + 1); nd += 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                E += (lv - P) if po > lv - P else po
                op = False; nb += 1
                durs[nd] = k - k_open + 1; nd += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1; t0 = k + 1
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
                E += r; dreal += r; op = False; nb += 1; t0 = k
                durs[nd] = k - k_open + 1; nd += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E + out - dep, nw, nb, deep, ntr, durs[:nd]
        s = sig[k]
        if s == 0 and k - t0 >= wrelax: s = sigb[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s; m = narr[k]
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > 8: m = 8
            cnt = m if first == 0 else min(first, m)
            q = oz * cnt; cost = q * e * sp; op = True; last = e; isdeep = False; ntr += cnt; k_open = k + 1
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb, deep, ntr, durs[:nd]

@njit(cache=True)
def waits2(siga, sigb, W, win, dstart):
    """her pencere dakikasindan ayni gunde ilk sepete dk: siga hemen, sigb W dk sonra (-1 = gun icinde yok)"""
    n = len(siga); w = np.full(n, -2, np.int64)
    for k in range(n):
        if not win[k]: continue
        w[k] = -1; j = k
        while j < n and win[j] and (j == k or dstart[j] < 0):
            if siga[j] != 0 or (j - k >= W and sigb[j] != 0):
                w[k] = j - k; break
            j += 1
    return w

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    S = {H: np.where(rsi > H, -1, np.where(rsi < 100 - H, 1, 0)).astype(np.int64) for H in (75, 74, 73, 72, 71, 70, 65)}
    rng = (M.h.rolling(60).max() - M.l.rolling(60).min()).values
    NA = {X: np.clip(np.floor(X / np.nan_to_num(rng, nan=1e9)), 1, 8).astype(np.int64) for X in (40.0, 30.0, 20.0)}
    spreads = {'panel 0.20 $': 0.000054, 'test %0.01': 0.0001}
    cfg = [(f'sabit {H}/{100-H}', H, H, 10**9) for H in (75, 74, 73, 72, 71, 70)]
    cfg += [(f'75/25, {W} dk sonra {Hb}/{100-Hb}', 75, Hb, W) for Hb in (72, 70, 65) for W in (15, 30, 45, 60)]
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for name, Ha, Hb, W in cfg:
        sa, sb = S[Ha], S[Hb]
        w = waits2(sa, sb, min(W, 10**6), T.win, T.dstart); ww = w[w >= -1]; got = ww[ww >= 0]
        for X, spn in itertools.product(NA, spreads):
            narr = NA[X]; sp = spreads[spn]
            res = np.empty((len(starts), 5)); D = []
            for i, s0 in enumerate(starts):
                d0, d1 = vidx[s0], vidx[s0 + 21]
                *r, du = run14(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
                res[i] = r; D.append(du)
            *rd, dd = run14(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            D = np.concatenate(D); wn = D[D > 0]
            net, nw, nb, dp, ntr = res.T
            rows.append(dict(sinyal=name, boy=f'{X:.0f} / aralik', spread=spn, bekleme_medyan=float(np.median(got)),
                             dk30_ici=((ww >= 0) & (ww <= 30)).mean(), dk60_ici=((ww >= 0) & (ww <= 60)).mean(), gun_icinde_yok=(ww < 0).mean(),
                             gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                             batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), kazanan=len(wn) / max(len(D), 1), sure_medyan=float(np.median(wn)) if len(wn) else 0.0,
                             sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22, aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_biraz_hizli.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
    print(df[df.spread == 'panel 0.20 $'].drop(columns=['spread', 'arti_a', 'arti_b', 'kazanan']).round(2).to_string())
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn')
