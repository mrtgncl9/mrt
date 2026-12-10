"""'Zararla kapatma yok, hep karla kapat' botu: alis ve satis ayri, stop yok, sadece TP.
Mod A: her yonde 1 pozisyon; TP olunca ayni yonde yenisi acilir.
Mod B (grid): ayrica fiyat ters yone 'adim' kadar gidince ayni yonde yeni pozisyon eklenir (videodaki gibi coklu).
0.01 lot, BTC 1 lot = 1 BTC. Maliyet = spread (fiyatin %'si) her girista + gunluk %0.03 swap (acik her pozisyon). Hesap varligi 0'a inerse BATTI."""
import os, sys, numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load

@njit(cache=True)
def sim(h, l, c, tp, step, maxpos, cost, bal0, lot, hold=0.0003 / 1440):
    n = len(c); MAXP = 200
    bp = np.zeros(MAXP); nb = 0; sp = np.zeros(MAXP); ns = 0
    bal = bal0; closed = 0; minEq = bal0; dead = -1; eqs = np.zeros(n); maxOpen = 0
    bp[0] = c[0]; nb = 1; sp[0] = c[0]; ns = 1; bal -= 2 * cost * c[0] * lot
    for i in range(1, n):
        # TP'ler
        k = 0
        while k < nb:
            if h[i] >= bp[k] + tp:
                bal += tp * lot; closed += 1; bp[k] = bp[nb - 1]; nb -= 1
            else:
                k += 1
        k = 0
        while k < ns:
            if l[i] <= sp[k] - tp:
                bal += tp * lot; closed += 1; sp[k] = sp[ns - 1]; ns -= 1
            else:
                k += 1
        # yeni / ek pozisyonlar
        if nb == 0:
            bp[0] = c[i]; nb = 1; bal -= cost * c[i] * lot
        elif step > 0 and nb < maxpos:
            lo = bp[0]
            for k in range(nb):
                lo = min(lo, bp[k])
            if l[i] <= lo - step:
                bp[nb] = lo - step; nb += 1; bal -= cost * (lo - step) * lot
        if ns == 0:
            sp[0] = c[i]; ns = 1; bal -= cost * c[i] * lot
        elif step > 0 and ns < maxpos:
            hi = sp[0]
            for k in range(ns):
                hi = max(hi, sp[k])
            if h[i] >= hi + step:
                sp[ns] = hi + step; ns += 1; bal -= cost * (hi + step) * lot
        bal -= hold * c[i] * lot * (nb + ns)          # swap: acik her pozisyon her dakika
        fl = 0.0
        for k in range(nb): fl += (c[i] - bp[k]) * lot
        for k in range(ns): fl += (sp[k] - c[i]) * lot
        eq = bal + fl; eqs[i] = eq
        if nb + ns > maxOpen: maxOpen = nb + ns
        if eq < minEq: minEq = eq
        if eq <= 0.0:
            dead = i; break
    return bal, eq, minEq, closed, dead, maxOpen, eqs

if __name__ == '__main__':
    df = load('1min'); COST = 0.00013
    for start in ['2025-09-01', '2026-01-01', '2026-06-01']:
        d = df[df.index >= start]; h, l, c = d.h.values, d.l.values, d.c.values; idx = d.index
        print(f'\n=== baslangic {start}, 124.82 $, 0.01 lot, spread %0.013 (son: 2026-11-30)')
        for mode, step, maxpos in [('A tek alis+tek satis', 0.0, 1), ('B grid adim 300$', 300.0, 50), ('B grid adim 1000$', 1000.0, 50)]:
            for tp in [100.0, 300.0, 1000.0]:
                bal, eq, minEq, closed, dead, mo, eqs = sim(h, l, c, tp, step, maxpos, COST, 124.82, 0.01)
                end = idx[dead].strftime('%Y-%m-%d') if dead >= 0 else '-'
                days = (idx[dead] - idx[0]).days if dead >= 0 else (idx[-1] - idx[0]).days
                print(f'  {mode:22s} TP {tp:5.0f}$ ({tp*0.01:4.1f}$/islem): karli kapanan {closed:5d} islem (%100 kazanma) | '
                      f'bakiye {bal:8.0f}$  VARLIK {eq:8.0f}$  en dusuk varlik {minEq:7.0f}$  max acik {mo:3d}  '
                      + (f'BATTI {end} ({days}. gun)' if dead >= 0 else 'batmadi'))
