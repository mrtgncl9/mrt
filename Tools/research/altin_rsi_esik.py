"""15 Aralik 2026: kullanici surum 52'yi TR 11:34'te gosterdi: "Bekliyoruz hala" (panel: RSI 53 | 75 ustu SAT, 25 alti AL bekler, 0 islem).
RSI ESIGI: RSI(14) 1 dk 75 / 25 yerine 72 / 28, 70 / 30, 67 / 33, 65 / 35, 60 / 40 ile sepet ne kadar beklemeden acilir, kar / zarar ne olur.
Bekleme: gun icindeki (TR 08:00-23:45) her dakikadan ayni gun icindeki ilk sinyale kadar gecen dakika (bot o an takilmis gibi);
gun icinde sinyal yoksa 'gun icinde yok'. Sepet: surum 52 (islem = 40 / son 60 dk aralik $, 1..8, hepsi ayni anda, +20 $, kilit %75 / 100 $,
kilitte kar cekilir, 200 $ biterse yeniden 200 $). Akis altin_piyasaya_gore.py (run13) ile ayni.
  python3 -I altin_rsi_esik.py  (sonuc: altin_rsi_esik.csv, ozet altin_rsi_esik.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
from altin_piyasaya_gore import run13
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def waits(sig, win, dstart):
    """her pencere dakikasi icin ayni gunde ilk sinyale kadar dakika (-1 = gun icinde yok)"""
    n = len(sig); w = np.full(n, -2, np.int64); nxt = -1
    for k in range(n - 1, -1, -1):
        if not win[k]:
            nxt = -1; continue
        if sig[k] != 0: nxt = k
        w[k] = (nxt - k) if nxt >= 0 else -1
        if dstart[k] >= 0: nxt = -1
    return w

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    rng = (M.h.rolling(60).max() - M.l.rolling(60).min()).values
    narr = np.clip(np.floor(40.0 / np.nan_to_num(rng, nan=1e9)), 1, 8).astype(np.int64)
    spreads = {'%0.0054 (0.20 $, panel)': 0.000054, '%0.01 (test)': 0.0001}
    esik = [75, 72, 70, 67, 65, 60]
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    hr = ((M.index.hour.values + 3) % 24)
    rows = []; hrows = []; t0 = time.time()
    for H in esik:
        L = 100 - H
        sig = np.where(rsi > H, -1, np.where(rsi < L, 1, 0)).astype(np.int64)
        w = waits(sig, T.win, T.dstart)
        ww = w[w >= -1]; got = ww[ww >= 0]
        for hh in range(8, 24):
            sel = (w >= -1) & (hr == hh)
            x = w[sel]; g = x[x >= 0]
            hrows.append(dict(esik=f'{H}/{L}', saat_tr=hh, bekleme_medyan=float(np.median(g)) if len(g) else np.nan, saatte_yok=(x < 0).mean() + (x > 60).mean()))
        for spn, sp in spreads.items():
            res = np.empty((len(starts), 5)); D = []
            for i, s0 in enumerate(starts):
                d0, d1 = vidx[s0], vidx[s0 + 21]
                *r, du = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
                res[i] = r; D.append(du)
            *rd, dd = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            D = np.concatenate(D); wn = D[D > 0]
            net, nw, nb, dp, ntr = res.T
            rows.append(dict(esik=f'{H}/{L}', spread=spn, bekleme_medyan=float(np.median(got)), bekleme_15dk_ici=(ww >= 0).mean() and ((ww >= 0) & (ww <= 15)).mean(),
                             bekleme_60dk_ici=((ww >= 0) & (ww <= 60)).mean(), gun_icinde_yok=(ww < 0).mean(),
                             gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                             batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), kazanan=len(wn) / max(len(D), 1), sure_medyan=float(np.median(wn)) if len(wn) else 0.0,
                             sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22, aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows); hd = pd.DataFrame(hrows)
    R = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(R, 'altin_rsi_esik.csv'), index=False, float_format='%.4f')
    hd.to_csv(os.path.join(R, 'altin_rsi_esik_saat.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250)
    print(df.round(3).to_string()); print(hd.pivot(index='saat_tr', columns='esik', values='bekleme_medyan').to_string())
    print(f'{time.time() - t0:.0f} sn')
