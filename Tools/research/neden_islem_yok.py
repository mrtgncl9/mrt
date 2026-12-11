"""Surum 10 neden islem acmiyor? Son 31 gun (1 sn Binance -> M15): ATR(M15,14) $, en kucuk lot (0.01) riski
A = 3 x ATR x 0.01, B = 2 x ATR x 0.01; 124.82 $ ve 200 $ bakiyede %4 sinirini asiyor mu? Ayrica sinyal sayisi."""
import sys, glob, zipfile, io
import numpy as np, pandas as pd
files = sorted(glob.glob(sys.argv[1])); parts = []
for f in files:
    with zipfile.ZipFile(f) as z: raw = z.read(z.namelist()[0])
    parts.append(pd.read_csv(io.BytesIO(raw), header=None, usecols=[0, 1, 2, 3, 4]))
X = pd.concat(parts); t = X[0].values
t = pd.to_datetime(t, unit='us' if t.max() > 1e14 else 'ms')
df = pd.DataFrame({'o': X[1].values, 'h': X[2].values, 'l': X[3].values, 'c': X[4].values}, index=t)
m = df.resample('15min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
pc = m.c.shift(1); tr = np.maximum(m.h - m.l, np.maximum((m.h - pc).abs(), (m.l - pc).abs()))
m['atr'] = tr.rolling(14).mean()                                 # MT5 iATR = basit ortalama
m['rA'] = 3 * m.atr * 0.01; m['rB'] = 2 * m.atr * 0.01
d = m.resample('D').agg({'c': 'last', 'atr': 'median', 'rA': 'median', 'rB': 'median'})
print('gun        fiyat   ATR(M15)  min lot riski A / B  ($)')
for i, r in d.tail(12).iterrows():
    print(f'{i.date()}  {r.c:7.0f}  {r.atr:7.0f}   {r.rA:5.2f} / {r.rB:5.2f}')
last = m.tail(4 * 24 * 3)                                         # son 3 gun
for bal in [124.82, 200.0]:
    cap = 0.04 * bal
    print(f'\nbakiye {bal} $ (%4 = {cap:.2f} $), son 3 gun: A atlanan mum %{100*(last.rA > cap).mean():.0f}, B atlanan mum %{100*(last.rB > cap).mean():.0f}')
    for c8 in [0.08]:
        print(f'   sinir %8 olsa ({c8*bal:.2f} $): A atlanan %{100*(last.rA > c8*bal).mean():.0f}, B atlanan %{100*(last.rB > c8*bal).mean():.0f}')
# sinyal sayisi (son 10 gun): H1 EMA50 yonu + M15 Donchian 40 kirilimi; M15 3 sigma (30 gun yerine eldeki veri)
h1 = df.c.resample('1h').last().dropna(); ema = h1.ewm(span=50, adjust=False).mean()
side = np.sign(h1 - ema).shift(1).reindex(m.index, method='ffill')      # kapanmis H1
hi = m.h.rolling(40).max().shift(1); lo = m.l.rolling(40).min().shift(1)
A = ((m.c > hi) & (side > 0)) | ((m.c < lo) & (side < 0))
r = np.log(m.c / m.c.shift(1)); sd = r.rolling(min(len(r) - 1, 30 * 96), min_periods=500).std()
B = r.abs() > 3 * sd
z = pd.DataFrame({'A': A, 'B': B}).loc[m.index[-10 * 96]:]
print(f'\nson 10 gun sinyal (mum): A {int(z.A.sum())}, B {int(z.B.sum())} -> gunde ~{(z.A.sum() + z.B.sum()) / 10:.1f}')
