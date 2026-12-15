"""15 Aralik 2026: kullanici "gene ayni sonuc" (surum 63 testerda yine Ocak sonrasi islem yok). Her yil 1 Ocak 200 $ ile:
sabit 5 x 0.01 (1:200 %9) / teminat 1:200 %90 / teminat 1:2000 %90; risk bitince durur (r0) ya da ertesi gun kasadan (r1).
Iki spread (fiyatin %0.0054 ve %0.01). Cikti altin_63_rapor.txt sonunda.
  BTC1M=<altin 1 dk pkl> python3 -I altin_63_yillik.py <bu klasor>"""
import sys, os
sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
import altin_63_rapor as R
A = R.A; T = R.T; M = A.M; cs = M.c
dd = cs.diff(); up = dd.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-dd.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
rsi = (100 - 100 / (1 + up / dn)).values
ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); s61 = np.where(ext == st, ext, 0).astype(np.int64)
days = pd.DatetimeIndex(A.days)
cfg = [('5x0.01 sabit (1:200 %9)', 200., .09), ('teminat 1:200 %90', 200., .9), ('teminat 1:2000 %90', 2000., .9)]
for sp in (0.000054, 0.0001):
  print('spread', sp)
  for yr in (2022, 2023, 2024, 2025, 2026):
    di = np.flatnonzero((days.year == yr) & T.valid)
    if yr == 2022: di = di[di >= np.flatnonzero(T.valid)[0]]
    out = []
    for nm, lev, use in cfg:
        for rs in (0, 1):
            b, nout, nb, db, lb, kout = R.run20(R.o, R.h, R.l, R.c, s61, T.win, T.dstart, A.D0[di[0]], A.D1[di[-1]], 5, sp, 300.0, lev, use, 500.0, 200.0, rs)
            out.append(f'{nm} r{rs}: {b:7.0f} ({nout} rb, {nb} sp)')
    print(yr, ' | '.join(out))
