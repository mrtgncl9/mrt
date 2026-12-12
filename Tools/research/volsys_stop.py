"""VolatilitySystem R15 k2 + ek birim, FELAKET STOPU eklenmis surum testi (orijinalde stop yok).
Her birim icin stop = giris -/+ m * ATR(14, M15; sinyal mumunun ATR'si). Stop olunca yeni sinyale kadar bekle.
SECIM (onceden): 2022-2024 her yil stres maliyette pozitif olanlardan 2022-24 toplam stres kar / en buyuk dusus orani en iyi m.
Sonra 2025, 2026 ve 1-10 Aralik 2026."""
import os, sys
import numpy as np, pandas as pd, talib as ta
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_strat as G, volsys as V

@njit(cache=True)
def flip_stop(o, h, l, c, atr, el, es, add, m, cost, swapbar, px, lot):
    n = len(c); pl = np.zeros(n); eq = np.zeros(n); ntr = 0
    pos = 0; p1 = 0.0; s1 = 0.0; n2 = False; p2 = 0.0; s2 = 0.0; bal = 0.0; u1 = False
    for i in range(2, n):
        s = 1 if el[i - 1] else (-1 if es[i - 1] else 0)
        a = atr[i - 2]
        if s != 0 and pos == -s:
            if u1:
                bal += lot * px * (pos * (o[i] / p1 - 1) - cost); ntr += 1
            if n2:
                bal += lot * px * (pos * (o[i] / p2 - 1) - cost); ntr += 1
            pos = 0; n2 = False; u1 = False
        if s != 0 and pos == 0:
            pos = s; p1 = o[i]; s1 = p1 - s * m * a; u1 = True
        elif s != 0 and pos == s and add and not n2:
            prev = el[i - 2] if s == 1 else es[i - 2]
            if not prev:
                n2 = True; p2 = o[i]; s2 = p2 - s * m * a
                if not u1:   # ilk birim stop olmussa yeni sinyal ilk birim gibi
                    u1 = True; p1 = p2; s1 = s2; n2 = False
        if pos != 0 and m > 0:
            if u1 and ((pos == 1 and l[i] <= s1) or (pos == -1 and h[i] >= s1)):
                xp = min(o[i], s1) if pos == 1 else max(o[i], s1)
                bal += lot * px * (pos * (xp / p1 - 1) - cost); ntr += 1; u1 = False
            if n2 and ((pos == 1 and l[i] <= s2) or (pos == -1 and h[i] >= s2)):
                xp = min(o[i], s2) if pos == 1 else max(o[i], s2)
                bal += lot * px * (pos * (xp / p2 - 1) - cost); ntr += 1; n2 = False
            if not u1 and not n2:
                pos = 0
        k = (1 if u1 else 0) + (1 if n2 else 0)
        bal -= k * lot * px * swapbar
        e = bal
        if u1: e += lot * px * pos * (c[i] / p1 - 1)
        if n2: e += lot * px * pos * (c[i] / p2 - 1)
        eq[i] = e
    return eq, ntr

def run(d1, m, cost, add=True):
    r, el, es = V.signals(d1, 15, 2.0)
    atr = ta.ATR(r.h.values, r.l.values, r.c.values, 14)
    atr = np.nan_to_num(atr, nan=1e12)
    eq, ntr = flip_stop(r.o.values, r.h.values, r.l.values, r.c.values, atr, el, es, add, m, cost, 0.0003 / 96, G.PX, 0.01)
    return pd.Series(eq, index=r.index), ntr

if __name__ == '__main__':
    d1 = G.load()
    rows = []
    for m in (0, 2, 3, 4, 5, 6, 8, 10, 15):
        out = {'m': m}
        for cost, tag in ((0.000136, ''), (0.0003, '_s')):
            eq, ntr = run(d1, m, cost)
            e = eq[eq.index < '2026-12-01']
            for y in range(2022, 2027):
                ey = e[e.index.year == y]; out[f'{y}{tag}'] = ey.iloc[-1] - ey.iloc[0]
            tr = e[e.index < '2025-01-01']; out['dd24' + tag] = (tr.cummax() - tr).max()
            out['dd' + tag] = (e.cummax() - e).max()
            dec = eq[(eq.index >= '2026-12-01') & (eq.index < '2026-12-11')]; out['dec' + tag] = dec.iloc[-1] - dec.iloc[0]
            out['decmin' + tag] = (dec - dec.iloc[0]).min()
            if tag == '': out['ntr'] = ntr
        rows.append(out)
        print(f"m={m:2d} | " + ' '.join(f"{out[str(y)]:+6.0f}" for y in range(2022, 2027)) +
              f" | stres " + ' '.join(f"{out[str(y) + '_s']:+6.0f}" for y in range(2022, 2027)) +
              f" | dd22-24 {out['dd24_s']:5.0f} dd {out['dd']:5.0f} | Aralik {out['dec']:+5.0f} (en dusuk {out['decmin']:+5.0f})", flush=True)
    df = pd.DataFrame(rows)
    ok = df[(df['2022_s'] > 0) & (df['2023_s'] > 0) & (df['2024_s'] > 0)].copy()
    ok['oran'] = (ok['2022_s'] + ok['2023_s'] + ok['2024_s']) / ok['dd24_s']
    print(ok[['m', 'oran']].to_string())
    b = ok.sort_values('oran').iloc[-1]; print('SECILEN m =', b['m'])
