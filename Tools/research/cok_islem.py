"""Istek (12 Aralik 2026): "bol islemli kazanan bot, kazanana kadar test et".
Temel: surum 14 kurallari (A+B+C+D) + H1 bant rejimi filtresi (yukari.py: her yil 2022-2026 artida, gunde 3.4 islem).
Soru: rejim icinde EK KOLLAR (M15 ve M5) islem sayisini kazanc bozulmadan artirir mi?
SECIM KURALI (onceden): bir kol, %0.0136 VE %0.03 spreadde 2022, 2023, 2024 yillarinin HER BIRINDE artidaysa eklenir.
2025 ve 2026 sadece TEST olarak gosterilir. 0.01 lot $ (o gunun fiyatiyla)."""
import os, sys, io, contextlib, functools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yukari as Y
U, S, C = Y.U, Y.S, Y.C
from engine import run

YRS = list(range(2022, 2027)); SEL = [2022, 2023, 2024]
ND = (U.idx[-1] - U.idx[0]).days

def yearly_m15(d):
    t = U.idx[d.ei.values]; usd = d.ret.values * d.ep.values * 0.01
    return {y: usd[(t >= pd.Timestamp(f'{y}-01-01')) & (t < pd.Timestamp(f'{y+1}-01-01'))].sum() for y in YRS}, len(d) / ND

M5 = S.build('5min'); df5, o5, h5, l5, c5, A5, T5 = M5; i5 = df5.index
def legs_m5(sig, ex, stopk, trail, maxb, cost):
    tr = run(o5, h5, l5, c5, np.nan_to_num(sig).astype(np.int64), np.nan_to_num(ex).astype(np.int64),
             np.nan_to_num(stopk * A5), trail, A5, 0.0, maxb, cost, 0.0003 * 5 / 1440)
    e = tr[:, 0].astype(int); t = i5[e]; usd = tr[:, 4] * o5[e] * 0.01
    return {y: usd[(t >= pd.Timestamp(f'{y}-01-01')) & (t < pd.Timestamp(f'{y+1}-01-01'))].sum() for y in YRS}, len(tr) / ND, \
        pd.DataFrame({'t': t, 'usd': usd})

c, h, l = U.c, U.h, U.l
REG = C.T['h1bb']; REG5 = T5['h1bb']
def f(base, reg): return np.nan_to_num(np.where((base == 1) & (reg > 0), 1, np.where((base == -1) & (reg < 0), -1, 0))).astype(np.int64)

def cand_m15(cost):
    out = []
    for n, k in [(50, 2.0), (50, 2.5), (30, 2.0), (20, 1.5), (20, 2.5), (100, 2.0)]:
        m = pd.Series(c).rolling(n).mean().values; s = pd.Series(c).rolling(n).std(ddof=0).values
        base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
        ex = (np.where(c < m, 1, 0) + np.where(c > m, -1, 0)).astype(np.int64)
        out.append((f'M15 bant({n},{k})', U.trades(f(base, REG), ex, 1.5, 0.0, 0, 'X', cost)))
    for N, ks, tr in [(10, 2.0, 3.0), (20, 2.0, 3.0), (20, 3.0, 6.0)]:
        hh = np.roll(pd.Series(h).rolling(N).max().values, 1); ll = np.roll(pd.Series(l).rolling(N).min().values, 1)
        base = np.where(c > hh, 1, np.where(c < ll, -1, 0))
        out.append((f'M15 donchian({N}) stop{ks} iz{tr}', U.trades(f(base, REG), U.Z, ks, tr, 0, 'X', cost)))
    for k in [2.0, 2.5]:
        s_ = U.sigB(k)
        out.append((f'M15 hizli hareket B{k} (rejimli)', U.trades(f(s_, REG), U.Z, 2.0, 0.0, 4, 'X', cost)))
    r3 = S.rsi(c, 3)
    for lo in [10, 20]:
        base = np.where(r3 < lo, 1, np.where(r3 > 100 - lo, -1, 0))
        ex = (np.where(r3 > 60, 1, 0) + np.where(r3 < 40, -1, 0)).astype(np.int64)
        out.append((f'M15 geri cekilme RSI3<{lo}', U.trades(f(base, REG), ex, 2.0, 0.0, 8, 'X', cost)))
    ef, es = S.ema(c, 9), S.ema(c, 21)
    up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1)); dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
    out.append(('M15 EMA 9/21 kesisim', U.trades(f(np.where(up, 1, np.where(dn, -1, 0)), REG),
                                                 (np.where(dn, 1, 0) + np.where(up, -1, 0)).astype(np.int64), 2.0, 0.0, 0, 'X', cost)))
    return out

def cand_m5(cost):
    out = []
    for n, k in [(50, 3.0), (50, 2.5), (20, 2.0)]:
        m = pd.Series(c5).rolling(n).mean().values; s = pd.Series(c5).rolling(n).std(ddof=0).values
        base = np.where(c5 > m + k * s, 1, np.where(c5 < m - k * s, -1, 0))
        ex = np.where(c5 < m, 1, 0) + np.where(c5 > m, -1, 0)
        out.append((f'M5 bant({n},{k})', legs_m5(f(base, REG5), ex, 1.5, 0.0, 0, cost)))
    for N in [20, 40]:
        hh = np.roll(pd.Series(h5).rolling(N).max().values, 1); ll = np.roll(pd.Series(l5).rolling(N).min().values, 1)
        base = np.where(c5 > hh, 1, np.where(c5 < ll, -1, 0))
        out.append((f'M5 donchian({N}) stop3 iz6', legs_m5(f(base, REG5), np.zeros(len(c5)), 3.0, 6.0, 0, cost)))
    return out

if __name__ == '__main__':
    print('0.01 lot $ yillik: 2022 2023 2024 | 2025 2026 (TEST) | gunde islem')
    base = {}
    for cost in [U.COST, 0.0003]:
        d = Y.rules('h1bb', True, cost); y, tpd = yearly_m15(d); base[cost] = d
        print(f'TEMEL surum14+rejim sp%{cost*100:.4f}: ' + ' '.join(f'{y[k]:+5.0f}' for k in SEL) + ' | ' +
              ' '.join(f'{y[k]:+5.0f}' for k in [2025, 2026]) + f' | {tpd:.1f}')
    res = {}
    for cost in [U.COST, 0.0003]:
        for name, d in cand_m15(cost):
            y, tpd = yearly_m15(d); res.setdefault(name, {})[cost] = (y, tpd, d)
        for name, (y, tpd, dd) in cand_m5(cost):
            res.setdefault(name, {})[cost] = (y, tpd, dd)
    print('\nEK KOLLAR (rejim yonunde):')
    chosen = []
    for name, v in res.items():
        ok = all(v[cst][0][yy] > 0 for cst in [U.COST, 0.0003] for yy in SEL)
        if ok: chosen.append(name)
        for cst in [U.COST, 0.0003]:
            y, tpd, _ = v[cst]
            print(f'  {name:32s} sp%{cst*100:.4f}: ' + ' '.join(f'{y[k]:+5.0f}' for k in SEL) + ' | ' +
                  ' '.join(f'{y[k]:+5.0f}' for k in [2025, 2026]) + f' | {tpd:4.1f}' + ('  SECILDI' if ok and cst == U.COST else ''))
    print('\nSECILEN KOLLAR (2022-2024 her yil, iki spreadde artida):', chosen)
    for cst in [U.COST, 0.0003]:
        tot = {yy: 0.0 for yy in YRS}; ntpd = len(base[cst]) / ND
        y0, _ = yearly_m15(base[cst])
        for yy in YRS: tot[yy] += y0[yy]
        for nm in chosen:
            y, tpd, _ = res[nm][cst]; ntpd += tpd
            for yy in YRS: tot[yy] += y[yy]
        print(f'TEMEL + SECILENLER sp%{cst*100:.4f}: ' + ' '.join(f'{tot[k]:+5.0f}' for k in SEL) + ' | ' +
              ' '.join(f'{tot[k]:+5.0f}' for k in [2025, 2026]) + f' | gunde {ntpd:.1f} islem')
