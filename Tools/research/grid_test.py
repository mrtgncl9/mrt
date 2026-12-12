"""GridMaster Pro (github.com/sajidmahamud835/grid-master-pro-mt5-ea, MIT) fikrinin testi.
Orijinal kodda iATR MQL4 gibi kullanilmis (MQL5'te tutamac doner, deger degil) ve emirler piyasa emri olarak
aninda aciliyor: yazildigi haliyle calismaz. Burada NIYET edilen klasik izgara test edildi:
adim g = m * ATR(14, M15); her iki yonde 5 seviye (MaxOrders 5); fiyat seviyeye inince BUY (TP +g, SL -5g),
cikinca SELL (TP -g, SL +5g); kapanan seviye yeniden kurulur; tum pozisyonlar kapaninca izgara yeni fiyata tasinir."""
import os, sys
import numpy as np, pandas as pd, talib as ta
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_strat as G

@njit(cache=True)
def grid(o, h, l, c, g15, step_mult, nlev, slmult, cost):
    n = len(c); res = np.zeros(n); cnt = 0
    anchor = c[0]; g = g15[0] * step_mult
    st = np.zeros(2 * nlev, np.int64)        # 0 bos, 1 acik
    ep = np.zeros(2 * nlev)
    for i in range(1, n):
        if g <= 0 or np.isnan(g):
            g = g15[i] * step_mult; anchor = c[i]; continue
        for j in range(nlev):
            # buy seviyesi j
            lv = anchor - (j + 1) * g
            if st[j] == 0 and l[i] <= lv <= h[i]:
                st[j] = 1; ep[j] = lv
            elif st[j] == 1:
                if l[i] <= ep[j] - slmult * g:
                    res[i] += -slmult * g / ep[j] - cost; st[j] = 0; cnt += 1
                elif h[i] >= ep[j] + g:
                    res[i] += g / ep[j] - cost; st[j] = 0; cnt += 1
            lv = anchor + (j + 1) * g; q = nlev + j
            if st[q] == 0 and l[i] <= lv <= h[i]:
                st[q] = 1; ep[q] = lv
            elif st[q] == 1:
                if h[i] >= ep[q] + slmult * g:
                    res[i] += -slmult * g / ep[q] - cost; st[q] = 0; cnt += 1
                elif l[i] <= ep[q] - g:
                    res[i] += g / ep[q] - cost; st[q] = 0; cnt += 1
        if st.sum() == 0 and abs(c[i] - anchor) > g:
            anchor = c[i]; g = g15[i] * step_mult
    return res, cnt

if __name__ == '__main__':
    d1 = G.load(); d1 = d1[d1.index < '2026-12-01']; nd = (d1.index[-1] - d1.index[0]).days
    m15 = G.rs(d1, 15); atr = pd.Series(ta.ATR(m15.h.values, m15.l.values, m15.c.values, 14), index=m15.index)
    atr.index = atr.index + pd.Timedelta(minutes=15)       # kapanmis mumun ATR'si
    a1 = atr.reindex(d1.index, method='ffill').values
    for m in (0.5, 1.0, 1.5, 3.0):
        for cost in (0.000136, 0.0003):
            r, cnt = grid(d1.o.values, d1.h.values, d1.l.values, d1.c.values, a1, m, 5, 5.0, cost)
            p = pd.Series(r * G.LOT * G.PX, index=d1.index)
            print(f'adim {m} ATR maliyet {cost}: {cnt / nd:5.1f} islem/gun | ' +
                  ' '.join(f'{p[p.index.year == y].sum():+7.0f}' for y in range(2022, 2027)) + f' | top {p.sum():+8.0f}', flush=True)
