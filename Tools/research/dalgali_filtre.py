"""Sikayet (13 Aralik 2026, ekran: surum 35 SELL 47 799 stop oldu ~48 034, sonra tepede BUY 48 067, eksi): "Bot onceki gibi gidiyor".
Yatay (dalgali) piyasada trend takibi iki yonde de yakalanir. Surum 35 ayari (islem +5 $ / risk 5 $, stop %0.5, gunluk -30 $, 24 saat)
uzerine filtre:
 - 'guclu_atr k': sadece |H1 kapanis - EMA50| / ATR14(H1) > k iken H1 trend yonunde gir, degilse 15 dk bekle.
 - 'guclu_bb k' : sadece |H1 kapanis - SMA50| / STD50 > k iken (Bollinger disi/kenari) gir.
 - 'rejim k'    : |z| > k ise trend yonunde, |z| < k ise ORTAYA DONUS (z'nin tersi) yonunde gir (yatayda ters islem).
SECIM 2022-24, TEST 2025-26. BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil, spread %0.0136, 200 $ hesap."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import walk2

SP = 0.000136


def h1_maps():
    c = A.M.c; H = c.resample('1h').agg(['max', 'min', 'last']).dropna(); hc = H['last']
    tr = pd.concat([H['max'] - H['min'], (H['max'] - hc.shift()).abs(), (H['min'] - hc.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    za = (hc - hc.ewm(span=50, adjust=False).mean()) / atr
    zb = (hc - hc.rolling(50).mean()) / hc.rolling(50).std()
    out = {}
    for k, s in (('za', za), ('zb', zb)):
        s2 = pd.Series(s.values, index=s.index + pd.Timedelta(hours=1))      # kapanmis H1
        out[k] = s2.reindex(pd.DatetimeIndex(A.t1[::1].astype('datetime64[ns]')[::15]), method='ffill').values
    return out


Z = None


def zat(name, j):
    return Z[name][min(j // 15, len(Z[name]) - 1)]


def day(di, mode, k, T=5.0, R=5.0, L=30.0, p=0.005, end_h=28.9):
    j = np.searchsorted(A.t1, (A.days[di] + pd.Timedelta(hours=5)).value)
    jend = np.searchsorted(A.t1, (A.days[di] + pd.Timedelta(hours=end_h)).value); g = 0.0; n = 0
    if jend - j < 60: return None
    while j < jend - 1 and -L < g < 300.0:
        za = zat('za', j); zb = zat('zb', j)
        if mode == 'taban': z = za; pos = int(np.sign(z)) or 1
        elif mode == 'guclu_atr':
            if not abs(za) > k: j += 15; continue
            pos = int(np.sign(za))
        elif mode == 'guclu_bb':
            if not abs(zb) > k: j += 15; continue
            pos = int(np.sign(zb))
        else:                                                    # rejim
            if np.isnan(zb): j += 15; continue
            pos = int(np.sign(zb)) if abs(zb) > k else -int(np.sign(zb))
            pos = pos or 1
        ep = A.o1[j]; d = p * ep; r = min(R, L + g)
        oz = np.floor(r / (d + ep * SP) / 0.01 + 1e-9) * 0.01
        if oz < 0.01: oz = 0.01
        if oz * (d + ep * SP) > L + g + 1e-9: break
        need = min(T, 300.0 - g); tpd = (need + oz * ep * SP) / oz
        xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
        g += oz * pos * (xp - ep) - oz * ep * SP; n += 1; j = kx + 1
    return g, n


if __name__ == '__main__':
    btc_10.set_days(True)
    Z = h1_maps()
    nd = len(A.days)
    print(f'{"filtre":>10} {"k":>4} | islem/gun | ort gun 2022-24 / 2025-26 | arti gun % | -30 gun % | 1-10 Ara', flush=True)
    for mode, ks in (('taban', (0,)), ('guclu_atr', (0.5, 1.0, 1.5, 2.0, 3.0)), ('guclu_bb', (1.0, 1.5, 2.0, 2.5)), ('rejim', (1.0, 1.5, 2.0, 2.5))):
        for k in ks:
            R = np.array([(di, *x) for di in range(nd) if (x := day(di, mode, k)) is not None])
            di = R[:, 0].astype(int); g = R[:, 1]; n = R[:, 2]
            a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
            print(f'{mode:>10} {k:4.1f} | {n[~c].mean():9.1f} | {g[a].mean():+6.2f} / {g[b].mean():+6.2f} $ | %{100 * (g[~c] > 0).mean():4.1f} | '
                  f'%{100 * (g[~c] <= -29).mean():4.1f} | {g[c].sum():+5.0f} $', flush=True)
