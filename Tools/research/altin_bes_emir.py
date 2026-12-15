"""15 Aralik 2026: "En dusuk 0.03 lot; gerekirse emir sayisi 5 olmali. Maksat islem girdik mi uzun sure beklememek." BES EMIR: her emir 0.03 lot,
sinyalde en az 5 emir ayni anda (0.15 lot; +20 $ icin ~1.3 $ + spread yeter), sakin piyasada K / son 60 dk aralik $ ile en fazla 8 / 10.
Yon RSI(14) 75/25 (surum 52) ve 72/28 (surum 53-54). Spread panel 0.20 $ ve test %0.01. Akis altin_piyasaya_gore.py (run13) ile ayni:
+20 $, kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $.
  python3 -I altin_bes_emir.py  (sonuc: altin_bes_emir.csv, ozet altin_bes_emir.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_piyasaya_gore import run13
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    S = {f'RSI {H}/{100-H}': np.where(rsi > H, -1, np.where(rsi < 100 - H, 1, 0)).astype(np.int64) for H in (75, 72)}
    rng = np.nan_to_num((M.h.rolling(60).max() - M.l.rolling(60).min()).values, nan=1e9)
    sizes = {'surum 53: 0.03 x (30 / aralik, 1..8)': np.clip(np.floor(30.0 / rng), 1, 8).astype(np.int64),
             '0.03 x hep 3': np.full(len(c), 3, np.int64), '0.03 x hep 4': np.full(len(c), 4, np.int64),
             '0.03 x hep 5': np.full(len(c), 5, np.int64), '0.03 x hep 8 (surum 51)': np.full(len(c), 8, np.int64)}
    for K, mx in itertools.product((40.0, 60.0, 80.0), (8, 10)):
        sizes[f'0.03 x ({K:.0f} / aralik, 5..{mx})'] = np.clip(np.floor(K / rng), 5, mx).astype(np.int64)
    spreads = {'panel 0.20 $': 0.000054, 'test %0.01': 0.0001}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for (yn, sig), (zn, narr), (spn, sp) in itertools.product(S.items(), sizes.items(), spreads.items()):
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            res[i] = r; D.append(du)
        *rd, dd = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
        D = np.concatenate(D); wn = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(yon=yn, boy=zn, spread=spn, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                         batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), kazanan=len(wn) / max(len(D), 1),
                         sure_medyan=float(np.median(wn)) if len(wn) else 0.0, dk5_ici=(wn <= 5).sum() / max(len(wn), 1), dk15_ici=(wn <= 15).sum() / max(len(wn), 1),
                         sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22, aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_bes_emir.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 100)
    print(df.drop(columns=['arti_a', 'arti_b', 'kazanan']).round(2).to_string())
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn')
