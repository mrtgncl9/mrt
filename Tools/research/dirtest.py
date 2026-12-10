"""Cift yon mu tek yon mu? Bot 4 (M15 Donchian + H1 EMA) ve bot 5 (surekli M1) icin yon modlari.
Sonuclar 0.01 lot sabit ($) ve R cinsinden. Hedge = alis ve satis stratejisi AYNI ANDA (ayri pozisyonlar)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mtfsearch as S
from engine import run
PER = [('2022-24', '2022-01-01', '2024-07-01'), ('2024-25', '2024-07-01', '2025-09-01'), ('2025-26', '2025-09-01', '2026-12-01')]
YRS = [(str(y), f'{y}-01-01', f'{y+1}-01-01') for y in range(2022, 2027)]

def usd_trades(tr, stopd, idx):
    e = tr[:, 0].astype(int); x = tr[:, 1].astype(int)
    return pd.DataFrame({'t': idx[e], 'x': x, 'usd': tr[:, 3] * stopd[e - 1] * 0.01, 'R': tr[:, 3]})

def summ(df, a, b):
    d = df[(df.t >= a) & (df.t < b)].sort_values('x')
    if len(d) == 0: return '   -   '
    g = d.usd[d.usd > 0].sum(); l = -d.usd[d.usd < 0].sum(); eq = d.usd.cumsum().values
    dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq)
    return f'{d.usd.sum():+7.0f}$ PF{g/l if l else 99:5.2f} dd{dd:4.0f}$ n{len(d):5d}'

def report(title, modes, idx, stopd, runner):
    print(f'\n===== {title}')
    res = {}
    for name, parts in modes.items():
        res[name] = pd.concat([usd_trades(runner(sg), stopd, idx) for sg in parts], ignore_index=True)
    print(f"{'mod':28s} | " + ' | '.join(f'{p:^33s}' for p, _, _ in PER))
    for name, df in res.items():
        print(f'{name:28s} | ' + ' | '.join(summ(df, a, b) for _, a, b in PER))
    print(f"{'yillar ($, 0.01 lot)':28s} | " + '  '.join(f'{y:>7s}' for y, _, _ in YRS))
    for name, df in res.items():
        print(f'{name:28s} | ' + '  '.join(f'{df[(df.t >= a) & (df.t < b)].usd.sum():+7.0f}' for _, a, b in YRS))

if __name__ == '__main__':
    for COST in [0.00013, 0.0003]:
        # ---------- BOT 4
        df, o, h, l, c, A, T = S.build('15min'); idx = df.index
        hh = np.roll(pd.Series(h).rolling(40).max().values, 1); ll = np.roll(pd.Series(l).rolling(40).min().values, 1)
        base = np.where(c > hh, 1, np.where(c < ll, -1, 0)); f = S.filt(base, T['h1ema'])
        stopd = np.nan_to_num(3.0 * A); Z = np.zeros(len(c), np.int64)
        r4 = lambda sg: run(o, h, l, c, np.nan_to_num(sg).astype(np.int64), Z, stopd, 6.0, A, 0.0, 0, COST, S.HOLD_DAY * 15 / 1440)
        report(f'BOT 4 (M15 Donchian40, stop3 iz6) maliyet %{COST*100:.3f}', {
            'cift yon + trend (SURUM 4)': [f],
            'sadece ALIS + trend': [np.where(f == 1, 1, 0)],
            'sadece SATIS + trend': [np.where(f == -1, -1, 0)],
            'cift yon, trend filtresiz': [base],
            'sadece ALIS, filtresiz': [np.where(base == 1, 1, 0)],
            'HEDGE: alis+satis ayni anda': [np.where(base == 1, 1, 0), np.where(base == -1, -1, 0)],
        }, idx, stopd, r4)
    # ---------- BOT 5
    import m1search as M
    o, h, l, c, idx, A = M.o, M.h, M.l, M.c, M.idx, M.A
    tr1 = np.where(M.TR['h1ema'] > 0, 1, -1).astype(np.int64); tr1[:5000] = 0
    one = np.ones(len(c), np.int64); one[:5000] = 0
    stopd = 2.0 * A; Z = np.zeros(len(c), np.int64)
    for COST in [0.0001, 0.00013, 0.0002]:
        r5 = lambda sg: run(o, h, l, c, np.asarray(sg, np.int64), Z, stopd, 3.0, A, 0.0, 0, COST, M.HOLD_BAR)
        report(f'BOT 5 (surekli M1, stop2 iz3) maliyet %{COST*100:.3f}', {
            'cift yon, H1 trend (SURUM 5)': [tr1],
            'sadece ALIS (H1 yukariyken)': [np.where(tr1 == 1, 1, 0)],
            'sadece SATIS (H1 asagiyken)': [np.where(tr1 == -1, -1, 0)],
            'hep ALIS (videodaki gibi)': [one],
            'HEDGE: hep alis + hep satis': [one, -one],
        }, idx, stopd, r5)
