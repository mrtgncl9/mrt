"""15 Aralik 2026: hizli sepetin (surum 51) asil maliyeti spread mi? Yonsuz piyasada sepetin ortalama sonucu ~ -(odenen spread).
Testlerde spread %0.01 (3 700 $'da 0.37 $ / ons, 8 x 0.03 = 24 ons -> 8.9 $ / sepet) varsayildi; kullanicinin panelinde (Exness Standard,
XAUUSDm) 0.200 $ goruldu (%0.0054). Raw Spread / Zero hesap: spread ~0 + komisyon (~7 $ / lot gidis-donus -> 24 ons ~1.7 $ / sepet).
Spread %0.01 / %0.0054 (0.20 $) / %0.0019 (Raw ~1.7 $ / sepet) / 0; yon RSI / 5 dk geri donus / uyum4 / rastgele; ayni anda 8 / 4 / 2 islem.
Akis altin_hizli_sepet.py ile ayni (kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $).
  python3 -I altin_spread_etkisi.py  (sonuc: altin_spread_etkisi.csv, ozet altin_spread_etkisi.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_hizli_sepet import run11
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    S = YY.signals()
    spreads = {'%0.01 (0.37 $, test)': 0.0001, '%0.0054 (0.20 $, panel)': 0.000054, '%0.0019 (Raw, ~7 $/lot)': 0.000019, '0': 0.0}
    yonler = ['rsi_asiri_geri', 'geri_don_5dk_2$', 'uyum4', 'rastgele']
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for yn, spn, nmax in itertools.product(yonler, spreads, (8, 4, 2)):
        sig = S[yn]; sp = spreads[spn]
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run11(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
            res[i] = r; D.append(du)
        *rd, dd = run11(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
        D = np.concatenate(D); wn = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(yon=yn, spread=spn, islem=nmax, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(),
                         arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), kazanan=len(wn) / max(len(D), 1),
                         sure_medyan=float(np.median(wn)) if len(wn) else 0.0, batma_sonrasi_sepet=len(D) / max(nw.sum(), 1),
                         sepet_gun=nb.mean() / 22, sepet_basi=net.sum() / max(nb.sum(), 1), aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_spread_etkisi.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
