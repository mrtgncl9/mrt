"""BTC ve ETH, v18 ve v20 kurallari: gunluk net $ (1000 $ notional) serileri ve birlikte calistirma (portfoy).
Masraf: BTC %0.0136 (Exness'te gorulen), ETH %0.05 (bilinmiyor, varsayim). 2022-03-01 .. 2026-11-30.
Olcut: ortalama 200 $/gun icin gereken sermaye = 200 x en buyuk dusus / ortalama gunluk kar."""
import os, sys, json, subprocess
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import semboller as SB
D = SB.D; HERE = SB.HERE
COST = {'BTCUSDT': 0.000136, 'ETHUSDT': 0.0005}
ser = {}
for s, c in COST.items():
    d = pd.read_pickle(f'{D}/{s}.pkl')
    eq, ntr = SB.v20(d, c)
    dl = eq[eq.index >= '2022-03-01'].resample('D').last().diff().dropna()
    ser[f'v20 {s[:3]}'] = dl
    p = subprocess.run([sys.executable, os.path.join(HERE, 'v18_sembol.py')], env=dict(os.environ, BTC1M=f'{D}/{s}.pkl'), capture_output=True, text=True)
    J = json.loads([l for l in p.stdout.split('\n') if l.startswith('JSON')][0][4:])
    daily = pd.Series(J['daily']); daily.index = pd.to_datetime(daily.index)
    for y in range(2022, 2027):
        m = daily.index.year == y
        if m.sum(): daily[m] -= J[str(y)][1] / m.sum() * c * 1000.0
    ser[f'v18 {s[:3]}'] = daily
df = pd.DataFrame(ser).fillna(0.0)
dec = df[df.index >= '2026-12-01'].sum()
df = df[(df.index >= '2022-03-01') & (df.index < '2026-12-01')]
print('Gunluk korelasyon:\n', df.corr().round(2).to_string())
def show(name, x, n_notional):
    eq = x.cumsum(); dd = (eq.cummax() - eq).max(); avg = x.mean()
    yrs = ' '.join(f'{x[x.index.year == y].sum():+6.0f}' for y in range(2022, 2027))
    print(f'{name:28s} notional {n_notional:4.0f} $ | {yrs} | ort gun {avg:+6.2f} dusus {dd:6.0f} | 200$/gun icin {200 * dd / avg / 1000 if avg > 0 else np.inf:6.0f} bin $ | arti gun %{100 * (x > 0).mean():.0f}')
print()
for k in df: show(k, df[k], 1000)
combos = {'v20 BTC + v20 ETH': ['v20 BTC', 'v20 ETH'], 'v18 BTC + v18 ETH': ['v18 BTC', 'v18 ETH'],
          'v18 BTC + v20 BTC': ['v18 BTC', 'v20 BTC'], 'v20 BTC + v18 ETH': ['v20 BTC', 'v18 ETH'],
          'hepsi (4)': list(df.columns)}
for nm, ks in combos.items(): show(nm, df[ks].sum(axis=1), 1000 * len(ks))
print('\n1-10 Aralik 2026:', dec.round(0).to_dict())
