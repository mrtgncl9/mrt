"""Kullanici plani (12 Aralik 2026): "Sabah calistiracagim, hedef olunca kari cekecegim, 200 kalacak, ertesi gun yine".
= her sabah 200 $ ile baslar; kazanc gunu kar cekilir, kayip gunu 200 $ yeniden yatirilir. Surum 22 ayari (sinyal, stop %0.15).
Hedef +400 (bakiye 600) ve +200 (bakiye 400) icin: cekilen, yatirilan, net; aylarin kaci arti."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
for target in (400.0, 200.0):
    for sp in (0.00005, 0.0001, 0.0002):
        rows = []
        for di in range(len(A.days)):
            x = A.one(di, 'sinyal', 0.0015, sp, E=200.0, target=target)
            if x is not None: rows.append((A.days[di], x[0]))
        s = pd.Series([r[1] for r in rows], index=[r[0] for r in rows])
        test = s[s.index < '2026-12-01']; dec = s[s.index >= '2026-12-01']
        win = (test >= target - 1).mean(); lose = (test <= -190).mean()
        wd = test[test > 0].sum(); dep = -test[test < 0].sum()
        mon = test.resample('ME').sum()
        print(f'hedef +{target:.0f} spread %{sp * 100:.3f}: kazanc gunu %{100 * win:.0f}, 200 $ giden gun %{100 * lose:.0f} | '
              f'{len(test)} gunde cekilen {wd:,.0f} $, yeniden yatirilan {dep:,.0f} $, net {wd - dep:+,.0f} $ ({(wd - dep) / len(test):+.1f} $/gun) | '
              f'arti ay {int((mon > 0).sum())}/{len(mon)}, en kotu ay {mon.min():+,.0f} $, en iyi ay {mon.max():+,.0f} $ | 1-10 Ara {dec.sum():+.0f} $ '
              f'({int((dec > 0).sum())}/{len(dec)} gun kazanc)', flush=True)
        if sp == 0.0001:
            L = (test <= -190).astype(int).values; run = mx = 0
            for v in L: run = run + 1 if v else 0; mx = max(mx, run)
            eq = test.cumsum(); dd = (eq.cummax() - eq).max()
            print(f'   en uzun ust uste kayip {mx} gun ({mx * 200} $ yatirma), cebinizden en fazla eksi (zirveden) {dd:,.0f} $', flush=True)
