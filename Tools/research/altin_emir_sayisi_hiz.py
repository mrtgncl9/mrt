"""15 Aralik 2026: "Emir sayisini cogaltsak, rastgele de olsa o 2 dk mumda kar hedefi dusuk oldugu icin hizli kar almis oluruz."
YON YARISI emir sayisina gore: N x 0.03 sepet (3N ons, stop yok) acildiktan sonra fiyat ONCE +20 $ (spread dahil) mi, ONCE -200 $ mi?
Rastgele zaman + rastgele yon ve surum 61-62 yonu; kazanma orani, sepet basi $, kazanan / kaybeden sepetin medyan suresi, +20 icin ve
-200 icin gereken fiyat hareketi. Panel spreadi 0.20 $, Subat 2022 - 10 Aralik 2026.
  python3 -I altin_emir_sayisi_hiz.py  (sonuc: altin_emir_sayisi_hiz.csv, ozet altin_emir_sayisi_hiz.txt)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_yon_ne_lazim import race
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
    st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); s61 = np.where(ext == st, ext, 0).astype(np.int64)
    vd = np.flatnonzero(T.valid); k0 = A.D0[vd[0]]; k1 = A.D1[vd[-1]]
    win = T.win.copy(); win[:k0] = False; win[k1:] = False
    s = s61.copy(); s[~win] = 0; prev = np.r_[0, s[:-1]]
    k61 = np.flatnonzero((s != 0) & (s != prev)); d61 = s61[k61]
    rng = np.random.default_rng(7)
    kr = np.flatnonzero(win)[::15]; dr = rng.choice(np.array([-1, 1]), len(kr)).astype(np.int64)
    sp = 0.000054; px = float(np.median(c[k0:k1])); rows = []
    for nm, ks, ds in (('rastgele yon', kr, dr), ('surum 61-62 yonu', k61, d61)):
        for N in (1, 2, 3, 5, 8, 10, 15, 20, 30):
            oz = 3.0 * N
            r, du = race(o, h, l, ks, ds, oz, sp, 20.0, 200.0)
            m = r >= 0; p = r[m].mean()
            rows.append(dict(yon=nm, emir=N, lot=round(0.03 * N, 2), sepet=int(m.sum()), kazanma=p, sepet_basi=p * 20 - (1 - p) * 200,
                             spread_sepet=oz * px * sp, hedef_hareket=(20 + oz * px * sp) / oz, kayip_hareket=(200 - oz * px * sp) / oz,
                             basabas=200 / 220, kazanan_dk=float(np.median(du[m & (r == 1)])), kaybeden_dk=float(np.median(du[m & (r == 0)])),
                             kayip_her_kac_sepet=1 / max(1 - p, 1e-9)))
    df = pd.DataFrame(rows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_emir_sayisi_hiz.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250)
    print('medyan fiyat', round(px, 1))
    print(df.round(3).to_string(index=False))
