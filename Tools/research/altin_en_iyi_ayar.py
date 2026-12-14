"""14 Aralik 2026: "En iyi sekilde gunluk en cok kazanmak ayarlari dene, yon konusunda da gelistirme bak."
AYAR IZGARASI (2304 ayar): 8 yon x 3 saat x 4 islem sayisi x 3 sepet hedefi x 4 kar kilidi x 2 gunluk cekim. Kullanicinin akisi:
200 $ ile baslar, kilitte kar cekilir ve 200 $ ile devam (surum 47 kasa), 200 $ biterse yeniden 200 $ yatirilir. Stopsuz sepet,
spread %0.01, 1:2000, gun +300 $ hedefi; 22 islem gunluk 112 pencere (2022-24 / 2025-26) + 1-10 Ara 2026.
  python3 -I altin_en_iyi_ayar.py  (sonuc: altin_en_iyi_ayar.csv, ozet altin_en_iyi_ayar.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run8(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nmax, ptb, btp, sp, target, lockf, lockmin, daily_out, stake):
    """Stopsuz sepet, kullanicinin gercek akisi: 200 $ ile baslar; kar kilidi calisirsa kar cekilir, 200 $ ile devam;
    hesap biterse 200 $ yeniden yatirilir; daily_out: her gun basi 200 $ ustu cekilir. Donus: net (son + cekilen - yatirilan), batma sayisi, sepet."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; nw = 0; nb = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
            if daily_out and not op and E > stake:
                out += E - stake; E = stake; peak = 0.0
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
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
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E + out - dep, nw, nb
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; m = nmax
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > nmax: m = nmax
            q = oz * m; cost = q * e * sp; op = True
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb

if __name__ == '__main__':
    S = YY.signals()
    yonler = ['rastgele', 'uyum4', 'rsi_asiri_geri', 'geri_don_5dk_4$', 'geri_don_5dk_2$', 'ort240_geri_5$', 'bollinger_geri', 'h1_ema50_trend']
    hr = A.M.index.hour.values
    wins = {'tum gun': T.win, 'TR 08-15': T.win & (hr >= 5) & (hr < 12), 'TR 15-23:45': T.win & (hr >= 12)}
    boy = {'hep 8': (8, 0.0), 'hep 4': (4, 0.0), '50 $/islem': (8, 50.0), '100 $/islem': (8, 100.0)}
    kilit = {'kilit yok': (0.0, 0.0), 'kilit %75/100': (0.75, 100.0), 'kilit %50/50': (0.5, 50.0), 'kilit %75/50': (0.75, 50.0)}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for yn, wn, bn, btp, kn, dout in itertools.product(yonler, wins, boy, (10.0, 20.0, 40.0), kilit, (0, 1)):
        sig = S[yn]; win = wins[wn]; nmax, ptb = boy[bn]; lf, lm = kilit[kn]
        net = np.empty(len(starts)); nw = np.empty(len(starts)); nb = np.empty(len(starts))
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            net[i], nw[i], nb[i] = run8(o, h, l, c, sig, win, T.dstart, A.D0[d0], A.D1[d1], 3.0, nmax, ptb, btp, 0.0001, 300.0, lf, lm, dout, 200.0)
        dn, dw, db = run8(o, h, l, c, sig, win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nmax, ptb, btp, 0.0001, 300.0, lf, lm, dout, 200.0)
        rows.append(dict(yon=yn, saat=wn, boy=bn, hedef=btp, kilit=kn, her_gun_cek=dout, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                         arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                         sepet_gun=nb.mean() / 22, aralik=dn, aralik_batma=dw))
    df = pd.DataFrame(rows); df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_en_iyi_ayar.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
