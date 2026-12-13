"""Istek (13 Aralik 2026): "Kar hedefine az tut diyorum, islem acmiyor" (surum 34 sadece sabah ilk islemi aciyordu).
Kucuk kar, ilk islem HEMEN H1 trend yonunde (sinyal beklemeden), sonra her kapanista hemen yenisi, her islem H1 trend.
Stop %0.5, lot = risk / stop (0.01 adim; risk en kucuk lota yetmezse kalan gunluk zarar hakki yetiyorsa 0.01).
1) Baslama saati TR 08 / 12 / 16, gun sonu TR 23:45: islem +3/+5/+10 $, risk 5/10 $, gunluk zarar 30/50 $.
2) Gun sonu TR 23:45 ile 24 saat (gece dahil) karsilastirma.
BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil, spread %0.0136, 200 $ hesap."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import walk2

SP = 0.000136


def day(di, T, R, p, L, start_h=5, end_h=20.75):
    """start_h / end_h: UTC saat (gun basina gore; end_h > 24 ertesi gun)."""
    j = np.searchsorted(A.t1, (A.days[di] + pd.Timedelta(hours=start_h)).value)
    jend = np.searchsorted(A.t1, (A.days[di] + pd.Timedelta(hours=end_h)).value); g = 0.0; n = 0
    if jend - j < 60: return None
    while j < jend - 1 and -L < g < 300.0:
        kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = int(A.tr15[kk]) or 1
        ep = A.o1[j]; d = p * ep; r = min(R, L + g)
        oz = np.floor(r / (d + ep * SP) / 0.01 + 1e-9) * 0.01
        if oz < 0.01: oz = 0.01
        if oz * (d + ep * SP) > L + g + 1e-9: break
        need = min(T, 300.0 - g); tpd = (need + oz * ep * SP) / oz
        xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
        g += oz * pos * (xp - ep) - oz * ep * SP; n += 1; j = kx + 1
    return g, n


def report(label, T, R, L, start_h, end_h):
    nd = len(A.days)
    rows = [(di, *x) for di in range(nd) if (x := day(di, T, R, 0.005, L, start_h, end_h)) is not None]
    a_ = np.array(rows); di = a_[:, 0].astype(int); g = a_[:, 1]; n = a_[:, 2]
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
    ends = []
    for s in range(0, nd - 30, 30):
        if A.dec[s:s + 30].any(): continue
        E = 200.0
        for d_ in range(s, s + 30):
            Le = min(L, E - 3.0)
            if Le < 3: break
            x = day(d_, T, R, 0.005, Le, start_h, end_h)
            if x is not None: E += x[0]
        ends.append(E)
    e = np.array(ends)
    print(f'{label} | islem +{T:.0f} risk {R:.0f} gunluk -{L:.0f} | {n[~c].mean():4.1f} islem/gun | ort {g[a].mean():+5.2f} / {g[b].mean():+5.2f} $ | '
          f'arti gun %{100 * (g[~c] > 0).mean():.0f} | -L gun %{100 * (g[~c] <= -L + 1).mean():.1f} | Ara {g[c].sum():+.0f} $ | '
          f'200 $ 30 gun: medyan {np.median(e):.0f} $, biten {int((e < 6).sum())}/{len(e)}', flush=True)


if __name__ == '__main__':
    btc_10.set_days(True)
    print('--- 1) baslama saati, gun sonu TR 23:45 ---')
    for start_h in (5, 9, 13):
        for T, R, L in ((3., 10., 50.), (5., 10., 50.), (10., 10., 50.), (5., 5., 30.), (5., 10., 30.)):
            report(f'basla TR {start_h + 3:02d}:00', T, R, L, start_h, 20.75)
    print('--- 2) TR 08:00 basla; gun sonu TR 23:45 / 24 saat (surum 35) ---')
    for end_h in (20.75, 28.9):
        for T, R, L in ((5., 5., 30.), (10., 10., 50.)):
            report('TR 23:45' if end_h < 24 else '24 saat ', T, R, L, 5, end_h)
