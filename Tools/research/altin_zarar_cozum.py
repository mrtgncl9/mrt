"""15 Aralik 2026: "bot zarar etmeye basladi, bak suna, guzel cozum bul" (surum 55-57: 5 x 0.03 ayni anda, stop yok, +20 $, RSI 72/28,
surum 56-57 en gec 15 dk sonra RSI tarafi). ZARAR COZUMU adaylari, hepsi surum 56 / 55 sepetinin ustune:
 (1) KURTARMA: sepet -R $ gorunce hedef +20 $'dan Tr $'a iner (0 = basabas, eksi = kucuk zararla cik);
 (2) TREND KORUMA: son 60 dk / 240 dk fiyat %G'den fazla bir yone gittiyse o yonun tersine sepet acma;
 (3) SEPET STOPU + BEKLEME: sepet -S $'da kapanir, C dk yeni sepet yok;
 (4) GUNLUK HEDEF: gunun kapanan kari +H $ olunca o gun yeni sepet yok (surum 55-57: 300 $).
Akis run14 (altin_biraz_hizli.py) ile ayni: kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $. 22 islem gunluk 112 pencere.
  python3 -I altin_zarar_cozum.py  (sonuc: altin_zarar_cozum.csv, ozet altin_zarar_cozum.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run16(o, h, l, c, sig, sigb, wrelax, win, dstart, k0, k_stop, oz, narr, btp_fix, sp, target, lockf, lockmin, stake, resR, resT, stopS, cool):
    """run14 (hepsi ayni anda) + KURTARMA (sepet bir kez -resR gorunce sonraki dakikadan hedef resT) + SEPET STOPU (-stopS, sonra cool dk bekle).
    resR <= 0 / stopS <= 0 = kapali. Donus: net, batma, sepet, stop/kurtarma sayisi, islem, sepet sureleri (eksi = batma)."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; t0 = k0; nw = 0; nb = 0; ntr = 0; k_open = 0; durs = np.empty(n, np.int64); nd = 0; nres = 0; resc = False; resn = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
            if not op: t0 = k
        if op:
            if resn: resc = True
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if E + worst <= 0.0:
                op = False; nw += 1; dep += stake; E = stake; peak = 0.0; wait = k + 1; t0 = k + 1
                durs[nd] = -(k - k_open + 1); nd += 1
                continue
            if stopS > 0.0 and worst <= -stopS:
                r = po if po < -stopS else -stopS
                E += r; dreal += r; op = False; nb += 1; nres += 1; wait = k + 1 + cool; t0 = k + 1 + cool
                durs[nd] = k - k_open + 1; nd += 1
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
            btp = resT if resc else btp_fix
            r = 0.0; done = False
            fc = q * d * (c[k] - e) - cost
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= target: r = fc; done = True
            if done:
                if resc: nres += 1
                E += r; dreal += r; op = False; nb += 1; t0 = k
                durs[nd] = k - k_open + 1; nd += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
            elif resR > 0.0 and worst <= -resR:
                resn = True
        if (not op) and k >= k_stop:
            return E + out - dep, nw, nb, nres, ntr, durs[:nd]
        s = sig[k]
        if s == 0 and k - t0 >= wrelax: s = sigb[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s; m = narr[k]
            q = oz * m; cost = q * e * sp; op = True; resc = False; resn = False; ntr += m; k_open = k + 1
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb, nres, ntr, durs[:nd]

def guard(s, ch, G):
    """trend koruma: son donemde fiyat %G'den fazla yukari gittiyse SAT yok, asagi gittiyse AL yok"""
    s = s.copy(); s[(s == -1) & (ch > G)] = 0; s[(s == 1) & (ch < -G)] = 0; return s

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    sa0 = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    sb0 = np.where(rsi >= 50, -1, 1).astype(np.int64)
    ch60 = (cs / cs.shift(60) - 1).fillna(0).values * 100; ch240 = (cs / cs.shift(240) - 1).fillna(0).values * 100
    guards = {'yok': (sa0, sb0)}
    for nm, ch, G in (('60 dk %0.25', ch60, 0.25), ('60 dk %0.4', ch60, 0.4), ('240 dk %0.5', ch240, 0.5), ('240 dk %0.8', ch240, 0.8)):
        guards[nm] = (guard(sa0, ch, G), guard(sb0, ch, G))
    narr = np.full(len(c), 5, np.int64)
    spreads = {'panel 0.20 $': 0.000054, 'test %0.01': 0.0001}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    cfg = []
    for W in (15, 10**9):
        for gn in guards:
            for H in (300.0, 100.0, 60.0, 40.0):
                for (R, Tr) in ((0, 0), (60, 0), (100, 0), (60, -20), (100, -40), (150, -50)):
                    cfg.append((W, gn, H, R, Tr, 0.0, 0))
                for (S, C) in ((60, 60), (100, 60), (100, 0)):
                    cfg.append((W, gn, H, 0, 0, S, C))
    rows = []; t0 = time.time()
    for (W, gn, H, R, Tr, S, C) in cfg:
        sa, sb = guards[gn]
        for spn, sp in spreads.items():
            res = np.empty((len(starts), 5)); D = []
            for i, s0 in enumerate(starts):
                d0, d1 = vidx[s0], vidx[s0 + 21]
                *r, du = run16(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 20.0, sp, H, 0.75, 100.0, 200.0,
                               float(R), float(Tr), float(S), C)
                res[i] = r; D.append(du)
            *rd, dd = run16(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 20.0, sp, H, 0.75, 100.0, 200.0,
                            float(R), float(Tr), float(S), C)
            D = np.concatenate(D); wn = D[D > 0]
            net, nw, nb, nres, ntr = res.T
            rows.append(dict(giris='en gec 15 dk (56)' if W == 15 else 'sadece 72/28 (55)', trend=gn, gun_hedef=H,
                             kurtarma=(f'-{R} $ -> {Tr:+d} $' if R else 'yok'), stop=(f'-{S:.0f} $, {C} dk bekle' if S else 'yok'), spread=spn,
                             gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                             batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), sepet_gun=nb.mean() / 22, kurt_gun=nres.mean() / 22,
                             sure_medyan=float(np.median(wn)) if len(wn) else 0.0, aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_zarar_cozum.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 400)
    p = df[df.spread == 'panel 0.20 $'].drop(columns=['spread']).copy(); p['enkotu'] = p[['gun_a', 'gun_b']].min(axis=1)
    print(p.sort_values('enkotu', ascending=False).head(40).round(2).to_string())
    print(f'{len(df)} satir, {time.time() - t0:.0f} sn')
