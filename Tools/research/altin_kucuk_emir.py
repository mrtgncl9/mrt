"""15 Aralik 2026: "Sinyal buldu diyelim, tek emir mi acacak? Bizim amac cok emir ama patlamamak." Surum 53 hareketli piyasada cogu sepeti
1 x 0.03 lot ile acar. Hesabi bitiren emir SAYISI degil TOPLAM LOT: 8 x 0.01 = 0.08 lot, 2.7 x 0.03 kadar risk. KUCUK EMIR: her emir 0.01 lot
(1 ons), emir sayisi = K / son 60 dk aralik $ (en az mn, en fazla 24) ya da sabit N (4..12), hepsi ayni anda; K = 90 surum 53 ile ayni toplam lot (30 x 3 ons).
Yon RSI(14) 72/28 (surum 53). Spread panel 0.20 $ (%0.0054) ve test %0.01. Akis altin_piyasaya_gore.py (run13) ile ayni: +20 $, kilit
%75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $.
  python3 -I altin_kucuk_emir.py  (sonuc: altin_kucuk_emir.csv, ozet altin_kucuk_emir.txt)"""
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
    sig = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    rng = np.nan_to_num((M.h.rolling(60).max() - M.l.rolling(60).min()).values, nan=1e9)
    sizes = {'surum 53: 0.03 x (30 / aralik, 1..8)': (3.0, np.clip(np.floor(30.0 / rng), 1, 8).astype(np.int64))}
    for K, mn in itertools.product((30.0, 45.0, 60.0, 90.0, 120.0, 180.0), (1, 3, 4, 5, 6)):
        if mn > 3 and K > 60.0: continue
        sizes[f'0.01 x ({K:.0f} / aralik, {mn}..24)'] = (1.0, np.clip(np.floor(K / rng), mn, 24).astype(np.int64))
    for N in (4, 6, 8, 10, 12):
        sizes[f'0.01 x hep {N}'] = (1.0, np.full(len(c), N, np.int64))
    spreads = {'panel 0.20 $': 0.000054, 'test %0.01': 0.0001}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for (zn, (oz, narr)), (spn, sp) in itertools.product(sizes.items(), spreads.items()):
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], oz, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            res[i] = r; D.append(du)
        *rd, dd = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], oz, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
        D = np.concatenate(D); wn = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(boy=zn, spread=spn, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                         batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), kazanan=len(wn) / max(len(D), 1),
                         sure_medyan=float(np.median(wn)) if len(wn) else 0.0, dk5_ici=(wn <= 5).sum() / max(len(wn), 1), sepet_gun=nb.mean() / 22,
                         emir_sepet=ntr.sum() / max(nb.sum(), 1), lot_sepet=ntr.sum() / max(nb.sum(), 1) * oz / 100, aralik=rd[0], aralik_batma=rd[1],
                         aralik_emir_sepet=rd[4] / max(rd[2] + rd[1], 1)))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_kucuk_emir.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 100)
    print(df.round(2).to_string())
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn')
