"""VolatilitySystem (freqtrade-strategies/futures/VolatilitySystem.py, GPL-3.0; kaynak fikir tradingview 3hhs0XbR)
daha cok islem icin farkli mum boylarinda. Kural: R dakikalik mum kapanisinda degisim (close - onceki close)
> k * ATR(14) ise LONG, < -k * ATR ise SHORT; ters sinyalde ters cevir (her zaman piyasada).
Orijinal: R=180, k=2. Ek secenek: ayni yonde yeni sinyal gelirse 2. birim ekle (orijinaldeki adjust_trade_position).
SECIM KURALI (onceden): 2022, 2023, 2024 her yil stres maliyette (0.0003) pozitif olanlardan en cok islem yapan.
Sonra 2025-2026 ve 1-10 Aralik 2026 (hic bakilmamis) raporlanir."""
import os, sys
import numpy as np, pandas as pd, talib as ta
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_strat as G

@njit(cache=True)
def flip(c, el, es, add):
    n = len(c); E = np.empty(2 * n, np.int64); X = np.empty(2 * n, np.int64); D = np.empty(2 * n, np.int64)
    k = 0; pos = 0; e1 = 0; e2 = -1
    for i in range(1, n):
        s = 1 if el[i - 1] else (-1 if es[i - 1] else 0)
        if s == 0: continue
        if pos == -s:
            E[k] = e1; X[k] = i; D[k] = pos; k += 1
            if e2 >= 0:
                E[k] = e2; X[k] = i; D[k] = pos; k += 1
            pos = 0; e2 = -1
        if pos == 0:
            pos = s; e1 = i
        elif pos == s and add and e2 < 0 and not (el[i - 2] if s == 1 else es[i - 2]):
            e2 = i
    return E[:k], X[:k], D[:k]

def signals(d1, R, k):
    r = G.rs(d1, R)
    o, h, l, c, v = G.A(r)
    atr = ta.ATR(h, l, c, 14) * k; cc = np.diff(c, prepend=np.nan)
    el = np.nan_to_num(cc > np.roll(atr, 1)).astype(np.bool_); es = np.nan_to_num(-cc > np.roll(atr, 1)).astype(np.bool_)
    return r, el, es

def trades(d1, R, k, add=False):
    r, el, es = signals(d1, R, k)
    E, X, D = flip(r.o.values, el, es, add)
    o = r.o.values
    T = pd.DataFrame({'t0': r.index[E], 't1': r.index[X], 'dir': D, 'ret': D * (o[X] / o[E] - 1)})
    T['days'] = (T.t1 - T.t0).dt.total_seconds() / 86400
    return T

if __name__ == '__main__':
    d1 = G.load(); d1 = d1[d1.index < '2026-12-01']; nd = (d1.index[-1] - d1.index[0]).days
    rows = []
    for R in (15, 30, 60, 120, 180, 240):
        for k in (1.0, 1.5, 2.0, 2.5, 3.0):
            for add in (False, True):
                T = trades(d1, R, k, add)
                r = G.report(f'R{R} k{k} {"ek" if add else "  "}', T, nd); r.update(R=R, k=k, add=add); rows.append(r)
                print(f"{r['ad']:16s} {r['gun_islem']:5.2f}/gun kaz%{r['kazan%']:5.1f} +ay {r['+ay']:>6s} | " +
                      ' '.join(f"{r[str(y)]:+6.0f}" for y in range(2022, 2027)) + f" | stres " +
                      ' '.join(f"{r[str(y) + '_s']:+6.0f}" for y in range(2022, 2027)), flush=True)
    df = pd.DataFrame(rows)
    ok = df[(df['2022_s'] > 0) & (df['2023_s'] > 0) & (df['2024_s'] > 0)]
    print('\n2022-24 her yil stres pozitif:', len(ok))
    if len(ok):
        b = ok.sort_values('gun_islem').iloc[-1]
        print('SECILEN:', b['ad'], f"{b['gun_islem']:.2f}/gun", '2025:', round(b['2025']), '2026:', round(b['2026']),
              '| stres 2025:', round(b['2025_s']), '2026:', round(b['2026_s']))
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'volsys_sonuc.csv'), index=False)
