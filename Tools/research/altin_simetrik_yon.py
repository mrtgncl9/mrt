"""14 Aralik 2026: yon yontemleri stoplu islemde ise yarar mi? Sinyalden sonra once +X $ net kar mi, once -X $ net zarar mi
(spread %0.01 dahil; basabas %50). 2022-24 / 2025-26 / 1-10 Ara 2026.
  python3 -I altin_simetrik_yon.py  (sonuc: altin_simetrik_yon.txt)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def race2(o, h, l, sig, win, step, X, sp, maxbars):
    """Net simetrik +-X $ (spread dahil): kazanc fiyat X + spread lehte, kayip X - spread aleyhte."""
    n = len(o); ks = np.empty(n // step + 10, np.int64); rs = np.empty(n // step + 10, np.int64); m = 0; nxt = 0
    for k in range(n - 1):
        if k < nxt or sig[k] == 0 or not win[k]: continue
        e = o[k + 1]; d = sig[k]; s = e * sp; res = -1
        for j in range(k + 1, min(n, k + 1 + maxbars)):
            adv = (e - l[j]) if d == 1 else (h[j] - e)
            fav = (h[j] - e) if d == 1 else (e - l[j])
            if adv >= X - s: res = 0; break
            if fav >= X + s: res = 1; break
        ks[m] = k; rs[m] = res; m += 1; nxt = k + step
    return ks[:m], rs[:m]

S = YY.signals()
di = np.searchsorted(A.D0, np.arange(len(c)), side='right') - 1
yr = np.where(di >= 0, A.yrs[np.clip(di, 0, None)], 0); dc = np.where(di >= 0, A.dec[np.clip(di, 0, None)], False)
print('SIMETRIK YON (stoplu islem icin): sinyalden sonra once +X $ net kar mi, once -X $ net zarar mi (spread %0.01 dahil, basabas %50)', flush=True)
names = ['rastgele', 'uyum4', 'son15', 'h1_ema50_trend', 'rsi_asiri_geri', 'geri_don_5dk_4$', 'geri_don_5dk_2$', 'geri_don_15dk_4$', 'geri_don_30dk_8$',
         'ort240_geri_5$', 'bollinger_geri', 'devam_5dk_4$']
for name in names:
    sig = S[name]; line = f'{name:>18} |'
    for X in (2.0, 3.0, 5.0, 10.0):
        ks, rs = race2(o, h, l, sig, T.win, 15, X, 0.0001, 4320)
        a = (yr[ks] <= 2024) & (rs >= 0); b = (yr[ks] >= 2025) & ~dc[ks] & (rs >= 0); d_ = dc[ks] & (rs >= 0)
        line += f' {X:>4.0f} $: %{100 * rs[a].mean():4.1f} / %{100 * rs[b].mean():4.1f} / Ara %{100 * rs[d_].mean():4.1f} ({a.sum() + b.sum()}) |'
    print(line, flush=True)
