"""Surum 18 EA kopyasi (v18_kopya.run_ea) baska bir sembolde: BTC1M ortam degiskeni sembolun 15m (ya da 1m) dosyasi.
Parametreler AYNEN (sembole gore ayar yok). Masrafsiz (COST=0) calisir, her kapanan islem kaydedilir; masraf sonra
islem basina eklenir. Sonuc 1000 $ notional (pozisyon buyuklugu) basina $. Cikti: JSON (yil -> brut, islem sayisi)."""
import os, sys, io, json, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import v18_kopya as K
K.COST = 0.0
NOT = 1000.0 / (0.01 * K.PX)          # 0.01 lot (47 000 olcekli) -> 1000 $ notional carpani
log = []
MO = int(os.environ.get('MAXOPEN', '99'))      # ayni anda en fazla pozisyon (99 = limitsiz)
K.run_ea('2022-03-01', '2026-12-11', MO, 0.0, 0.01, 1e9, log=log)
t = pd.to_datetime([x[0] for x in log]); v = np.array([x[1] for x in log]) * NOT
s = pd.Series(v, index=t).sort_index()
out = {}
for y in range(2022, 2027):
    m = (s.index >= f'{y}-01-01') & (s.index < f'{y + 1}-01-01') & (s.index < '2026-12-01')
    out[str(y)] = [float(s[m].sum()), int(m.sum())]
m = s.index >= '2026-12-01'; out['dec'] = [float(s[m].sum()), int(m.sum())]
eq = s[s.index < '2026-12-01'].cumsum(); out['gun'] = int((pd.Timestamp('2026-12-01') - pd.Timestamp('2022-03-01')).days)
out['daily'] = {str(k.date()): float(x) for k, x in s.resample('D').sum().items()}
out['trades'] = [[str(k), float(x)] for k, x in s.items()]   # her kapanan islem (masrafsiz brut)
print('JSON' + json.dumps(out))
