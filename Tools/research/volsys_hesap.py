"""Surum 20 (VolatilitySystem R15 k2 + ek birim + 2 ATR stop) hesap simulasyonu, EA ile ayni mantik.
M15 kapanisinda degisim > 2*ATR(14)[onceki mum] -> LONG, < -2*ATR -> SHORT; ters sinyalde hepsi kapanir, ters acilir;
ayni yonde YENI sinyal (onceki mumda sinyal yok) -> en fazla 1 ek birim; her birimin stopu giris -/+ 2*ATR.
Varlik her M15 mumunda en kotu fiyatla olculur (stop varsa en kotu = stop fiyati, bosluk varsa acilis); <= 0 -> bitti.
Lot: sabit ya da otomatik (her 'per' $ bakiye icin 0.01)."""
import os, sys
import numpy as np, pandas as pd, talib as ta
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_strat as G, volsys as V

M = 2.0; COST = 0.000136; SWAPBAR = 0.0003 / 96

@njit(cache=True)
def acct(o, h, l, c, atr, el, es, add, m, i0, i1, bal0, lot0, per, cost, swapbar, px, eq_out, day_reset, bal_reset):
    bal = bal0; pos = 0; u1 = False; n2 = False; p1 = 0.0; s1 = 0.0; p2 = 0.0; s2 = 0.0; q1 = 0.0; q2 = 0.0
    low = bal0; ntr = 0; dead = -1
    for i in range(i0, i1):
        if day_reset[i] and bal_reset > 0:
            # gunluk mod: her sabah bakiye bal_reset'e getirilir (fazlasi cekilir, eksigi eklenir; acik pozisyon kalir),
            # hesap bittiyse pozisyonlar zaten kapali, yeni gun bal_reset ile baslar
            bal = bal_reset
            if dead >= 0:
                dead = -1; pos = 0; u1 = False; n2 = False
        if dead >= 0:
            eq_out[i] = 0.0; continue
        s = 1 if el[i - 1] else (-1 if es[i - 1] else 0)
        a = atr[i - 2]
        if s != 0 and pos == -s:
            if u1:
                bal += q1 * px * (pos * (o[i] / p1 - 1) - cost); ntr += 1
            if n2:
                bal += q2 * px * (pos * (o[i] / p2 - 1) - cost); ntr += 1
            pos = 0; u1 = False; n2 = False
        if s != 0 and pos == 0:
            q1 = lot0 if per <= 0 else max(0.01, 0.01 * np.floor(bal / per))
            pos = s; p1 = o[i]; s1 = p1 - s * m * a; u1 = True
        elif s != 0 and pos == s and add and not (el[i - 2] if s == 1 else es[i - 2]):
            q = lot0 if per <= 0 else max(0.01, 0.01 * np.floor(bal / per))
            if not u1:
                u1 = True; q1 = q; p1 = o[i]; s1 = p1 - s * m * a
            elif not n2:
                n2 = True; q2 = q; p2 = o[i]; s2 = p2 - s * m * a
        w1 = 0.0; w2 = 0.0
        if pos != 0:
            wp = l[i] if pos == 1 else h[i]
            if u1:
                hit = (pos == 1 and l[i] <= s1) or (pos == -1 and h[i] >= s1)
                if hit and m > 0:
                    xp = min(o[i], s1) if pos == 1 else max(o[i], s1)
                    bal += q1 * px * (pos * (xp / p1 - 1) - cost); ntr += 1; u1 = False
                else:
                    w1 = q1 * px * pos * (wp / p1 - 1)
            if n2:
                hit = (pos == 1 and l[i] <= s2) or (pos == -1 and h[i] >= s2)
                if hit and m > 0:
                    xp = min(o[i], s2) if pos == 1 else max(o[i], s2)
                    bal += q2 * px * (pos * (xp / p2 - 1) - cost); ntr += 1; n2 = False
                else:
                    w2 = q2 * px * pos * (wp / p2 - 1)
            if not u1 and not n2:
                pos = 0
            bal -= ((q1 if u1 else 0.0) + (q2 if n2 else 0.0)) * px * swapbar
        ew = bal + w1 + w2
        ec = bal
        if u1: ec += q1 * px * pos * (c[i] / p1 - 1)
        if n2: ec += q2 * px * pos * (c[i] / p2 - 1)
        eq_out[i] = ec
        if ew < low: low = ew
        if ew <= 0:
            dead = i; eq_out[i] = 0.0; bal = 0.0; pos = 0; u1 = False; n2 = False
            if bal_reset <= 0:
                for j in range(i, i1): eq_out[j] = 0.0
                return 0.0, low, ntr, i
    if pos != 0:
        if u1: bal += q1 * px * (pos * (c[i1 - 1] / p1 - 1) - cost); ntr += 1
        if n2: bal += q2 * px * (pos * (c[i1 - 1] / p2 - 1) - cost); ntr += 1
    return bal, low, ntr, dead

class Sys:
    def __init__(self, d1, m=M):
        self.r, self.el, self.es = V.signals(d1, 15, 2.0)
        r = self.r
        self.atr = np.nan_to_num(ta.ATR(r.h.values, r.l.values, r.c.values, 14), nan=1e12)
        self.m = m
        self.morn = np.asarray((r.index.hour == 5) & (r.index.minute == 0))
    def run(self, start, end, bal0=200.0, lot=0.01, per=0.0, bal_reset=0.0):
        r = self.r; idx = r.index
        i0 = max(2, np.searchsorted(idx, pd.Timestamp(start))); i1 = np.searchsorted(idx, pd.Timestamp(end))
        eq = np.full(len(idx), np.nan)
        b, lo, nt, de = acct(r.o.values, r.h.values, r.l.values, r.c.values, self.atr, self.el, self.es, True, self.m,
                             i0, i1, bal0, lot, per, COST, SWAPBAR, G.PX, eq, self.morn, bal_reset)
        return b, lo, nt, de, pd.Series(eq[i0:i1], index=idx[i0:i1])

if __name__ == '__main__':
    S = Sys(G.load())
    END = '2026-12-01'
    b, lo, nt, de, eq = S.run('2022-01-05', END, 1e6, 0.01)
    nd = (eq.index[-1] - eq.index[0]).days; dd = (eq.cummax() - eq).max()
    print(f'0.01 lot 2022-2026: net {b - 1e6:+.0f} $, islem {nt} ({nt / nd:.2f}/gun), en buyuk dusus {dd:.0f} $, en dusuk {lo - 1e6:+.0f} $')
    de_ = eq.resample('D').last().diff().dropna()
    print(f'gunluk ort {de_.mean():+.2f} $, pozitif gun %{100 * (de_ > 0).mean():.0f}, en kotu gun {de_.min():.0f} $, en iyi gun {de_.max():.0f} $')
    m_ = eq.resample('ME').last().diff().dropna(); print(f'pozitif ay {(m_ > 0).sum()}/{len(m_)}')
    d0 = eq.resample('D').first(); dmx = eq.resample('D').max(); dmn = eq.resample('D').min()
    for L in (0.05, 0.10, 0.20, 0.30, 0.50, 1.0):
        sc = L / 0.01
        print(f'  lot {L:4.2f}: gun icinde +200 goren gun %{((dmx - d0) * sc >= 200).mean() * 100:4.1f} | -200 goren %{((dmn - d0) * sc <= -200).mean() * 100:4.1f}'
              f' | ort gun {de_.mean() * sc:+6.1f} $ | en buyuk dusus {dd * sc:7.0f} $')
    print(f'  ortalama 200 $/gun icin lot: {0.01 * 200 / de_.mean():.2f} -> en buyuk dusus {dd * 200 / de_.mean():.0f} $')
    starts = pd.date_range('2022-01-01', '2026-09-01', freq='MS') + pd.Timedelta(days=4)
    for lot, per in ((0.01, 0), (0.02, 0), (0.0, 300), (0.0, 500), (0.0, 1000)):
        res = []
        for s in starts:
            b, lo, nt, de, e = S.run(s, END, 200.0, lot if per == 0 else 0.01, per)
            res.append((b, de >= 0, nt / max(1, (pd.Timestamp(END) - s).days)))
        a = np.array([x[0] for x in res]); w = sum(x[1] for x in res)
        lbl = f'sabit {lot} lot' if per == 0 else f'oto her {per}$ icin 0.01'
        print(f'200$ hesap, {lbl:22s}: bitti {w}/{len(res)}, son medyan {np.median(a):.0f} $ (25-75%: {np.percentile(a, 25):.0f}-{np.percentile(a, 75):.0f}), 200 alti {(a < 200).sum()}, {np.mean([x[2] for x in res]):.2f} islem/gun')
    for bal0, lot in ((200, 0.01), (500, 0.01), (1000, 0.01)):
        res = [S.run(s, END, bal0, lot)[0] for s in starts]
        a = np.array(res); print(f'{bal0}$ hesap sabit {lot}: bitti {(a <= 0).sum()}/{len(a)}, medyan {np.median(a):.0f}')
    for bal0, lot in ((200, 0.01), (200, 0.02), (1000, 0.02)):
        b, lo, nt, de, e = S.run('2026-12-01', '2026-12-11', bal0, lot)
        print(f'1-10 Aralik 2026 {bal0}$ / {lot} lot: son {b:.0f} $, en dusuk varlik {lo:.0f} $, islem {nt}')
