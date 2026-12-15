"""15 Aralik 2026 ("Bekliyoruz hala", surum 52 TR 11:34'te 0 islem): daha az bekleyen bir yon sinyali surum 52'den az mi kaybeder?
RSI periyodu 3 / 5 / 7 / 9 / 14 / 21 x esik 70..95 ve Bollinger (10 / 20 / 40, 1.5..3 sapma) geri donus. bekle: gun icindeki her
dakikadan ilk sinyale medyan dakika; yok: gun bitene kadar sinyal yok payi. Sepet surum 52 (40 / son 60 dk aralik, +20 $, kilit,
spread 0.20 $). Akis altin_rsi_esik.py ile ayni.
  python3 -I altin_sinyal_bekleme.py  (sonuc: altin_sinyal_bekleme.csv)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_piyasaya_gore import run13
from altin_rsi_esik import waits
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c
M = A.M; cs = M.c
rng = (M.h.rolling(60).max() - M.l.rolling(60).min()).values
narr = np.clip(np.floor(40.0 / np.nan_to_num(rng, nan=1e9)), 1, 8).astype(np.int64)
vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
dv = np.flatnonzero(T.valid & A.dec)
def ev(sig, sp=0.000054):
    w = waits(sig, T.win, T.dstart); ww = w[w >= -1]; got = ww[ww >= 0]
    res = np.empty((len(starts), 5))
    for i, s0 in enumerate(starts):
        d0, d1 = vidx[s0], vidx[s0 + 21]
        *r, du = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0); res[i] = r
    *rd, dd = run13(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, sp, 300.0, 0.75, 100.0, 200.0)
    net, nw, nb, dp, ntr = res.T
    return dict(bekle=float(np.median(got)), yok=(ww < 0).mean(), gun_a=net[wa].mean()/22, gun_b=net[wb].mean()/22, batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), sepet=nb.mean()/22, dec=rd[0], decw=rd[1])
rows = []
d = cs.diff()
for P in (3, 5, 7, 9, 14, 21):
    up = d.clip(lower=0).ewm(alpha=1/P, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/P, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    for H in (70, 75, 80, 85, 90, 95):
        sig = np.where(rsi > H, -1, np.where(rsi < 100 - H, 1, 0)).astype(np.int64)
        rows.append(dict(yon=f'RSI{P} {H}/{100-H}', **ev(sig)))
for N in (10, 20, 40):
    m = cs.rolling(N).mean(); sd = cs.rolling(N).std()
    for k in (1.5, 2.0, 2.5, 3.0):
        sig = np.where(cs > m + k * sd, -1, np.where(cs < m - k * sd, 1, 0)).astype(np.int64)
        rows.append(dict(yon=f'BB{N} {k}', **ev(sig)))
df = pd.DataFrame(rows); pd.set_option('display.width', 250); pd.set_option('display.max_rows', 200)
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_sinyal_bekleme.csv'), index=False, float_format='%.4f')
print(df.round(2).to_string())
