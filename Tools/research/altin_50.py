"""Istek (12 Aralik 2026): "23 surum kar hedefi cok uzun, her islem 50 dolar kar dene, daha cok kazanir".
Surum 23 + islem basi kar +50 $ (net, spread dahil): islem kar alda (+50) ya da stopta kapanir, gun icinde
toplam +200 $ olana ya da -200 $ (kasa - 3 $) gidene kadar yeni islem acilir; 20:45 UTC'de kapanir.
Stop fiyatin %'si; lot = islem riski / stop -> TP mesafesi = 50 / risk x stop. Islem riski 50 / 100 / 200 $
(kalan zarar hakkiyla sinirli). Ilk islem surum 23 gibi (sinyal, 3 saat yoksa H1 trend); sonrakiler:
'hemen' (kapaninca hemen H1 trend yonunde) ya da 'sinyal' (siradaki surum 7 sinyalini bekler, yoksa trend).
Her sabah 200 $. SECIM (onceden): 2022-2024, spread %0.01, ortalama gun."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
from altin_kisa import walk2
o1, h1, l1, t1, i15 = A.o1, A.h1, A.l1, A.t1, A.i15
TRD = pd.Series(A.trend_h.values, index=A.H.index + pd.Timedelta(hours=1)).reindex(A.M.index, method='ffill').fillna(0).values.astype(np.int64)

def next_entry(j, jend, mode, first):
    """j: en erken giris dakikasi. Donus (j, yon) ya da None."""
    if mode == 'hemen' and not first:
        return j, (TRD[j] or 1)
    k = max(np.searchsorted(i15, t1[j], 'left'), 0); tlim = t1[j] + int(3 * 3600e9)
    while k < len(i15) - 1 and i15[k] + 15 * 60e9 <= tlim:
        if (A.sigA[k] != 0 or A.sigB[k] != 0) and i15[k] >= t1[j] - 15 * 60e9:
            jj = np.searchsorted(t1, i15[k] + int(15 * 60e9))
            if jj >= j: return jj, (A.sigA[k] if A.sigA[k] != 0 else A.sigB[k])
        k += 1
    jj = np.searchsorted(t1, tlim)
    return jj, (TRD[min(jj, len(TRD) - 1)] or 1)

def day(di, p, sp, risk_max, mode, per=50.0, target=200.0, loss=197.0):
    j, jend = A.D0[di], A.D1[di]
    if jend - j < 60: return None
    g = 0.0; n = 0; first = True
    while j < jend - 1 and g < target - 1e-6 and g > -loss + 1e-6:
        x = next_entry(j, jend, mode, first)
        if x is None: break
        j, pos = x
        if j >= jend - 1: break
        first = False
        ep = o1[j]; d = p * ep
        risk = min(risk_max, loss + g)                     # kalan zarar hakki
        need = min(per, target - g)
        oz = risk / (d + ep * sp); tpd = (need + oz * ep * sp) / oz
        xp, res, kx = walk2(o1, h1, l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
        g += oz * pos * (xp - ep) - oz * ep * sp; n += 1
        if res == 0: break
        j = kx + 1
    return max(-200.0, g), n

if __name__ == '__main__':
    sel = (A.yrs <= 2024); tst = (A.yrs >= 2025) & ~A.dec
    rows = []
    for sp in (0.0001, 0.0002):
        for mode in ('hemen', 'sinyal'):
            for rk in (50.0, 100.0, 200.0):
                for p in (0.001, 0.0015, 0.002):
                    R = [(di, *x) for di in range(len(A.days)) if (x := day(di, p, sp, rk, mode)) is not None]
                    di = np.array([r[0] for r in R]); g = np.array([r[1] for r in R]); n = np.array([r[2] for r in R])
                    a, b, c = sel[di], tst[di], A.dec[di]
                    rows.append(dict(spread=sp, giris=mode, risk=rk, stop=p * 100, tp_mesafe=50 / rk * p * 3670,
                                     win_a=100 * (g[a] >= 199).mean(), lose_a=100 * (g[a] <= -190).mean(), ort_a=g[a].mean(),
                                     win_b=100 * (g[b] >= 199).mean(), ort_b=g[b].mean(), dec=g[c].sum(), decw=int((g[c] >= 199).sum()),
                                     islem=n[~c].mean(), net=g[~c].sum()))
                    print(rows[-1] and f"{sp * 100:.2f} {mode:6s} risk {rk:3.0f} stop %{p * 100:.2f} (TP ~{50 / rk * p * 3670:4.1f} $) | 22-24 +200 %{rows[-1]['win_a']:4.1f} -200 %{rows[-1]['lose_a']:4.1f} ort {rows[-1]['ort_a']:+6.1f} | "
                          f"25-26 +200 %{rows[-1]['win_b']:4.1f} ort {rows[-1]['ort_b']:+6.1f} | Ara {rows[-1]['dec']:+5.0f} ({rows[-1]['decw']}/8) | {rows[-1]['islem']:.1f} islem/gun | net {rows[-1]['net']:+7,.0f}", flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_50_sonuc.csv'), index=False)
