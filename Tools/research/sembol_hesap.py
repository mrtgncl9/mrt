"""Surum 18 kurallari (EA kopyasi) secilen sembolde 200 $ hesapla: bakiyeye gore pozisyon buyuklugu (notx x bakiye),
ayni anda en fazla pozisyon (0 = oto: <500$ 2, <1000$ 3, ustu 9) ve risk siniri. 57 ay basi baslangic (2022-03 .. 2026-11),
para eklenmez; bitti = varlik 0 ya da son bakiye < 20 $. Kullanim: BTC1M=<sembol 15m pkl> python3 sembol_hesap.py <masraf>"""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import v18_kopya as K
K.COST = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0005
END = '2026-12-01'
months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
print(f'masraf %{K.COST * 100:.4f}')
for mo in (0, 9):
    for cap in (0.05, 0.0):
        for notx in (0.5, 1.0, 2.0, 3.0, 5.0):
            R = [K.run_ea(m, END, mo, cap, 0.01, 200.0, notx=notx) for m in months]
            fin = np.array([x['bal'] for x in R]); dead = sum(x['dead'] or x['bal'] < 20 for x in R)
            days = [(pd.Timestamp(END) - pd.Timestamp(m)).days for m in months]
            print(f'limit {mo} risk %{cap * 100:.0f} buyukluk {notx}x bakiye: biten {dead}/57, son medyan {np.median(fin):7.0f} $ '
                  f'(25-75%: {np.percentile(fin, 25):.0f}-{np.percentile(fin, 75):.0f}), 200 alti {(fin < 200).sum()}, '
                  f'{np.mean([x["n"] / d for x, d in zip(R, days)]):.1f} islem/gun', flush=True)
