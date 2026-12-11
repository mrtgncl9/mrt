"""Arastirma fikirleri testi (maliyet %0.0136 = 47k'da 6.4 $ spread, gunluk %0.03 swap).
A) Gun ici momentum (Shen, Urquhart, Wang 2022): ilk 30 dk getirisi -> son 30 dk yonu.
B) 1-4 saatlik geri donus (De Nicola 2021): buyuk H1 hareketinden sonra ters yone (ve karsilastirma icin ayni yone).
C) Seans filtresi: M1 'hizli hareket' girisi sadece volatil saatlerde (UTC)."""
import os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import load, run, stats
COST = 0.000136; HOLD = 0.0003
P = [('2022-24', '2022-01-01', '2024-07-01'), ('2024-25', '2024-07-01', '2025-09-01'), ('2025-26', '2025-09-01', '2026-12-01')]
pd.set_option('display.width', 220)

M1 = load('1min')
# ---------- A) gun ici momentum
print('A) GUN ICI MOMENTUM (gunde 1 islem, 30 dk tutma)')
c = M1.c
for name, o1, o2, l1, l2 in [('UTC gunu: 00:00-00:30 -> 23:30-24:00', '00:00', '00:30', '23:30', '23:59'),
                             ('UTC gunu: 00:00-23:30 -> 23:30-24:00', '00:00', '23:30', '23:30', '23:59'),
                             ('ABD seansi: 13:30-14:00 -> 19:30-20:00', '13:30', '14:00', '19:30', '20:00'),
                             ('ABD seansi: 13:30-19:30 -> 19:30-20:00', '13:30', '19:30', '19:30', '20:00')]:
    def at(t): return c[c.index.strftime('%H:%M') == t]
    a1, a2, b1, b2 = at(o1), at(o2), at(l1), at(l2)
    d = pd.DataFrame({'a1': a1.groupby(a1.index.date).first(), 'a2': a2.groupby(a2.index.date).first(),
                      'b1': b1.groupby(b1.index.date).first(), 'b2': b2.groupby(b2.index.date).first()}).dropna()
    sig = np.sign(d.a2 / d.a1 - 1); ret = sig * (d.b2 / d.b1 - 1) - COST
    d.index = pd.to_datetime(d.index)
    out = []
    for p, s, e in P:
        r = ret[(d.index >= s) & (d.index < e)]
        g = r[r > 0].sum(); b_ = -r[r < 0].sum()
        out.append(f'{p}: PF {g/b_:.2f} ort {r.mean()*1e4:+.1f}bp n{len(r)}')
    print(f'   {name:40s} | ' + ' | '.join(out))

# ---------- B) H1 geri donus / devam
print('\nB) H1 BUYUK HAREKET SONRASI (H1 barlari, stop 3xATR H1)')
H = load('1h'); o, h, l, cc = (H[k].values for k in 'ohlc')
pc = np.roll(cc, 1); pc[0] = cc[0]
tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc))); A = pd.Series(tr).rolling(14).mean().values
r1 = np.log(cc / pc); sd = pd.Series(r1).rolling(24 * 30).std().values
rows = []
for k, hold, mode in itertools.product([1.5, 2.0, 3.0], [1, 2, 4], ['TERS (geri donus)', 'AYNI (momentum)']):
    base = np.where(r1 > k * sd, 1, np.where(r1 < -k * sd, -1, 0))
    sig = (-base if mode.startswith('TERS') else base)
    sig = np.nan_to_num(sig).astype(np.int64); sig[:800] = 0
    t = run(o, h, l, cc, sig, np.zeros(len(cc), np.int64), np.nan_to_num(3 * A), 0.0, A, 0.0, hold, COST, HOLD / 24)
    r = dict(mod=mode, k=k, saat=hold, gunde=round(len(t) / 1795, 2))
    for p, s, e in P:
        st = stats(t, H.index, s, e); r[p] = st['pf']
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))

# ---------- C) seans filtresi ile M1 hizli hareket
print('\nC) M1 HIZLI HAREKET (son 5 dk >= m x ATR -> o yone), sadece secili UTC saatlerinde')
o, h, l, c1 = (M1[k].values for k in 'ohlc'); idx = M1.index
pc = np.roll(c1, 1); pc[0] = c1[0]
A1 = np.nan_to_num(pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).rolling(14).mean().values)
c5 = np.roll(c1, 5); c5[:5] = c1[:5]; mv = c1 - c5; hr = idx.hour.values; mi = idx.minute.values
rows = []
for sess, mask in [('ABD acilis 13:30-15:00', ((hr == 13) & (mi >= 30)) | (hr == 14)),
                   ('Avrupa acilis 07-09', (hr >= 7) & (hr < 9)), ('Asya acilis 00-02', hr < 2),
                   ('tum gun', np.ones(len(c1), bool))]:
    for m, sl, tpr, maxb, side in itertools.product([2.0, 3.0], [1.0, 2.0], [1.0, 2.0], [15, 60], ['AYNI', 'TERS']):
        base = np.where(mv >= m * A1, 1, np.where(mv <= -m * A1, -1, 0)) * (1 if side == 'AYNI' else -1)
        sig = np.where(mask, base, 0).astype(np.int64); sig[:2000] = 0
        t = run(o, h, l, c1, sig, np.zeros(len(c1), np.int64), sl * A1, 0.0, A1, tpr, maxb, COST, HOLD / 1440)
        r = dict(seans=sess, yon=side, m=m, sl=sl, tpr=tpr, maxb=maxb, gunde=round(len(t) / 1795, 1))
        for p, s, e in P:
            r[p] = stats(t, idx, s, e)['pf']
        rows.append(r)
R = pd.DataFrame(rows)
print(f'   {len(R)} ayar; ilk donemde PF>1: {(R["2022-24"] > 1).sum()}, uc donemde PF>1: {((R["2022-24"] > 1) & (R["2024-25"] > 1) & (R["2025-26"] > 1)).sum()}')
print(R.sort_values('2022-24', ascending=False).head(10).to_string(index=False))
