"""15 Aralik 2026 (TR 15:25, surum 55 yine 0 islem, RSI 64): "Bekliyoruz hala". EN GEC W DAKIKADA GIR: sepet yokken once RSI(14) 72/28 aranir;
W dk icinde gelmezse RSI tarafina gore yine de girilir (RSI 50 ustu SAT, alti AL = geri donus yonu; ya da 60/40, 55/45). W 0 = hep RSI
tarafi (sepet kapanir kapanmaz yenisi). Sabit esikler 72 .. 50 de var. Sepet surum 55: 5 x 0.03 lot ayni anda, +20 $, kilit %75 / 100 $,
kilitte kar cekilir, 200 $ biterse yeniden 200 $. Ayrica 3 x 0.03. bekleme: bot takildigi / sepet kapandigi dakikadan ilk sepete dk.
Akis altin_biraz_hizli.py (run14, waits2) ile ayni.
  python3 -I altin_hemen_gir.py  (sonuc: altin_hemen_gir.csv, ozet altin_hemen_gir.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_biraz_hizli import run14, waits2
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    S = {H: np.where(rsi > H, -1, np.where(rsi < 100 - H, 1, 0)).astype(np.int64) for H in (72, 70, 67, 65, 62, 60, 55)}
    S[50] = np.where(rsi >= 50, -1, 1).astype(np.int64)
    cfg = [(f'sabit {H}/{100-H}' if H > 50 else 'hep RSI tarafi (50)', H, H, 10**9) for H in (72, 70, 67, 65, 62, 60, 55, 50)]
    cfg += [(f'72/28, {W} dk sonra {Hb}/{100-Hb}' if Hb > 50 else f'72/28, {W} dk sonra RSI tarafi', 72, Hb, W) for Hb in (60, 50) for W in (5, 10, 15, 20, 30)]
    sizes = {'5 x 0.03': np.full(len(c), 5, np.int64), '3 x 0.03': np.full(len(c), 3, np.int64)}
    spreads = {'panel 0.20 $': 0.000054, 'test %0.01': 0.0001}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for name, Ha, Hb, W in cfg:
        sa, sb = S[Ha], S[Hb]
        w = waits2(sa, sb, min(W, 10**6), T.win, T.dstart); ww = w[w >= -1]; got = ww[ww >= 0]
        for (zn, narr), (spn, sp) in itertools.product(sizes.items(), spreads.items()):
            res = np.empty((len(starts), 5)); D = []
            for i, s0 in enumerate(starts):
                d0, d1 = vidx[s0], vidx[s0 + 21]
                *r, du = run14(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
                res[i] = r; D.append(du)
            *rd, dd = run14(o, h, l, c, sa, sb, W, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            D = np.concatenate(D); wn = D[D > 0]
            net, nw, nb, dp, ntr = res.T
            rows.append(dict(giris=name, boy=zn, spread=spn, bekleme_medyan=float(np.median(got)), dk15_ici=((ww >= 0) & (ww <= 15)).mean(),
                             dk60_ici=((ww >= 0) & (ww <= 60)).mean(), gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                             arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                             batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), sure_medyan=float(np.median(wn)) if len(wn) else 0.0,
                             dk5_ici=(wn <= 5).sum() / max(len(wn), 1), sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22, aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_hemen_gir.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 100)
    print(df[df.spread == 'panel 0.20 $'].drop(columns=['spread', 'arti_a', 'arti_b']).round(2).to_string())
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn')
