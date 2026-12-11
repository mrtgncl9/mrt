"""Istek: gunluk +400 $ hedefine (200 $ kasa) ulasma ihtimalini en yukari cikar.
Teori: adil oyunda 200 -> 600 olma sansi en fazla %33 (her strateji). Maliyetli oyunda en iyisi 'cesur oyun':
tek islemde tum kasayi riske at, TP = kalan hedef (R:R 2:1). Az islem = az spread.
Test: 1 dakikalik veri, her gun 05:00 UTC (TR 08:00) 200 $; giris turleri x stop mesafesi (fiyatin %'si).
SL'de tum kasa gider (spread dahil), TP'de +400 $ (spread dahil). Gun sonunda acik ise kapat (arada kalan).
Ayrica 'gunde birden fazla deneme' (yarim kasa risk, TP yine kalan hedef) karsilastirmasi."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo as C
from engine import load
SPREAD = 0.000136
M = load('1min'); o1, h1, l1, c1 = (M[k].values for k in 'ohlc'); t1 = M.index.values.astype('datetime64[ns]').astype('int64')
idx15 = C.idx.values.astype('datetime64[ns]').astype('int64')
# H1 EMA50 yonu (kapanmis H1) her M15 bari icin: C.SIG_A filtresinde kullanilan seri
reg15 = np.sign(np.nan_to_num(C.T['h1ema'])).astype(np.int64)
# gun baslangiclari (05:00 UTC)
days = pd.date_range('2022-02-01 05:00', '2026-11-30 05:00', freq='D').values.astype('datetime64[ns]').astype('int64')
d1 = np.searchsorted(t1, days)                       # 1m indeks
d15 = np.searchsorted(idx15, days)                   # M15 indeks
sigA = C.SIG_A; sigB = C.SIG_B

@njit(cache=True)
def walk(o, h, l, c, j, jend, pos, sl, tp):
    """1m barlarda: once SL, sonra TP. Donus: (cikis fiyati, sonuc: -1 SL, +1 TP, 0 gun bitti)"""
    for k in range(j, jend):
        if pos == 1:
            if o[k] <= sl: return o[k], -1, k
            if l[k] <= sl: return sl, -1, k
            if o[k] >= tp: return o[k], 1, k
            if h[k] >= tp: return tp, 1, k
        else:
            if o[k] >= sl: return o[k], -1, k
            if h[k] >= sl: return sl, -1, k
            if o[k] <= tp: return o[k], 1, k
            if l[k] <= tp: return tp, 1, k
    return o[jend], 0, jend

def day_run(di, mode, p, frac, rng):
    E, goal = 200.0, 600.0
    j, jend = d1[di], d1[di + 1] if di + 1 < len(d1) else len(o1) - 1
    i15, i15end = d15[di], d15[di + 1] if di + 1 < len(d15) else len(idx15) - 1
    tries = 0
    while E > 1.0 and E < goal - 1e-6 and j < jend:
        # giris yonu ve zamani
        if mode == 'trend_hemen':
            k15 = max(0, np.searchsorted(idx15, t1[j], 'right') - 2); pos = reg15[k15] or 1
        elif mode == 'rastgele':
            pos = 1 if rng.random() < 0.5 else -1
        else:                                         # 'sinyal': surum 7 A veya B sinyali (sonraki M15 acilisi)
            k = np.searchsorted(idx15, t1[j], 'left')
            k = max(k, i15)
            while k < i15end - 1 and sigA[k] == 0 and sigB[k] == 0: k += 1
            if k >= i15end - 1: break
            pos = sigA[k] if sigA[k] != 0 else sigB[k]
            j = np.searchsorted(t1, idx15[k + 1])
            if j >= jend: break
        ep = o1[j]; risk = E * frac                   # bu denemede riske atilan $
        d = p * ep
        lot = risk / (d + ep * SPREAD)                # BTC; SL'de kayip = risk (spread dahil)
        need = goal - E
        tpd = (need + lot * ep * SPREAD) / lot        # TP'de kar = kalan hedef (spread dahil)
        sl = ep - pos * d; tp = ep + pos * tpd
        xp, res, kx = walk(o1, h1, l1, c1, j, jend, pos, sl, tp)
        pnl = lot * pos * (xp - ep) - lot * ep * SPREAD
        E = max(0.0, E + pnl); tries += 1
        if res == 0: break                            # gun bitti
        j = kx + 1                                    # cikistan sonraki dakikadan devam
    return E, tries

def evaluate(mode, p, frac, ndays=None, seed=0):
    rng = np.random.default_rng(seed); out = []
    for di in range(len(d1) - 1 if ndays is None else ndays):
        out.append(day_run(di, mode, p, frac, rng))
    E = np.array([x[0] for x in out]); n = np.array([x[1] for x in out])
    return (E >= 600 - 1e-6).mean(), (E <= 1.0).mean(), E.mean() - 200, n.mean()

if __name__ == '__main__':
    print(f'{len(d1) - 1} gun (2022-02 .. 2026-11)')
    print(f'{"giris":>12} {"stop %":>6} {"risk":>6} | {"+400 gun":>8} | {"200 giden":>9} | {"ort. gun":>8} | islem/gun')
    for mode in ['sinyal', 'trend_hemen', 'rastgele']:
        for p in [0.0025, 0.005, 0.01]:
            for frac in [1.0, 0.5]:
                w, b, m, n = evaluate(mode, p, frac)
                print(f'{mode:>12} {100*p:6.2f} {frac:6.1f} | {100*w:7.1f}% | {100*b:8.1f}% | {m:+8.1f}$ | {n:.2f}')
