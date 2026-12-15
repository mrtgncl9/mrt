"""15 Aralik 2026: "Bizim sorunu cozmemiz icin gerekli ne var, tek dert yon gibi geliyor bana."
YON YARISI: sepet (5 x 0.03 = 15 ons, stop yok) acildiktan sonra fiyat ONCE +20 $ (spread dahil) mi olur, yoksa ONCE -200 $ mi?
Ayni anlarda secilen yon, TERS yon ve rastgele zamanlar karsilastirilir; basa bas icin gereken kazanma orani 200 / 220 = %90.9.
Gunde 300 $ icin gereken kazanma orani da hesaplanir. Panel spreadi 0.20 $ (0.000054), Subat 2022 - 10 Aralik 2026.
  python3 -I altin_yon_ne_lazim.py  (sonuc: altin_yon_ne_lazim.csv, ozet altin_yon_ne_lazim.txt)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def race(o, h, l, ks, ds, oz, sp, tg, loss):
    """her giris icin 1 = once +tg, 0 = once -loss (ayni dakikada ikisi de olursa kayip sayilir), -1 = veri bitti; ve dakika."""
    n = len(o); res = np.full(len(ks), -1, np.int64); dur = np.zeros(len(ks), np.int64)
    for i in range(len(ks)):
        k = ks[i]; d = ds[i]
        if k + 1 >= n: continue
        e = o[k + 1]; cost = oz * e * sp
        for j in range(k + 1, n):
            wp = l[j] if d == 1 else h[j]; bp = h[j] if d == 1 else l[j]
            if oz * d * (wp - e) - cost <= -loss:
                res[i] = 0; dur[i] = j - k; break
            if oz * d * (bp - e) - cost >= tg:
                res[i] = 1; dur[i] = j - k; break
    return res, dur

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
    st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); s61 = np.where(ext == st, ext, 0).astype(np.int64)
    vd = np.flatnonzero(T.valid); k0 = A.D0[vd[0]]; k1 = A.D1[vd[-1]]
    yr = M.index.year.values
    win = T.win.copy(); win[:k0] = False; win[k1:] = False
    def starts(sig):                                  # her sinyal dizisinin ilk dakikasi (ust uste ayni sinyal tek sayilir)
        s = sig.copy(); s[~win] = 0
        prev = np.r_[0, s[:-1]]
        return np.flatnonzero((s != 0) & (s != prev))
    rng = np.random.default_rng(7)
    sets = {'rastgele zaman, rastgele yon': None, 'RSI 72/28 geri donus (surum 55)': ext, 'surum 61-62 (2 saat trend yonunde)': s61}
    rows = []; sp = 0.000054; oz = 15.0
    for nm, sig in sets.items():
        if sig is None:
            ks = np.flatnonzero(win)[::15]; ds = rng.choice(np.array([-1, 1]), len(ks)).astype(np.int64)
        else:
            ks = starts(sig); ds = sig[ks]
        for lab, dd in (('secilen yon', ds), ('TERS yon', -ds)):
            if sig is None and lab == 'TERS yon': continue
            r, du = race(o, h, l, ks, dd, oz, sp, 20.0, 200.0)
            ok = r >= 0
            for per, m in (('hepsi', ok), ('2022-24', ok & (yr[ks] <= 2024)), ('2025-26', ok & (yr[ks] >= 2025))):
                p = r[m].mean()
                rows.append(dict(giris=nm, yon=lab, donem=per, sepet=int(m.sum()), kazanma=p, sepet_basi=p * 20 - (1 - p) * 200,
                                 kazanan_dk_medyan=float(np.median(du[m & (r == 1)]))))
    df = pd.DataFrame(rows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_yon_ne_lazim.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250)
    print(df.round(4).to_string(index=False))
    print('basa bas kazanma orani: %.2f%%' % (100 * 200 / 220))
    for N in (5, 10, 15, 20, 30):
        p = (300 / N + 200) / 220
        print(f'gunde {N} sepetle 300 $ icin gereken kazanma orani: %{100 * p:.1f}' if p <= 1 else f'gunde {N} sepetle 300 $: imkansiz (%100 bile yetmez)')
