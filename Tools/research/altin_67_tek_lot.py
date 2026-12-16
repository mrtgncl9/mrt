"""SURUM 67: "GEREKIRSE TEK ISLEM 1 LOT GIRERIZ" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Istek: surum 66'nin kazanci dusuk; gunde tek islem, 1 lot. 200 $ hesapta 1 lot = 100 ons: fiyat 2 $ oynarsa 200 $.
Kural: surum 66'nin yonu (gun acilisi +- 0.25 x dunku aralik, ilk gecilen yon; bot gec takilirsa ve kirilim olmussa hemen o yonde).
Islem: L lot; kar NET +200 $ olunca kapanir (hedef), zarar NET -180 $ olunca kapanir (200 $ hesabin %90'i: stop-out'tan once), ikisi de
olmazsa NY 16:55 / seans sonu. Spread her islemde bir kez: panel (fiyat x 0.0054% = 3 700 $'da 0.20 $) ve zor (%0.01 = 0.37 $).
1 lotta spread maliyeti 20-37 $: hedef icin fiyat 2.2-2.4 $ lehe, stop icin 1.4-1.6 $ aleyhe gitmeli.
Rastgele yon: ayni giriste iki yonun ortalamasi. Gunluk akis: her islem gunu TR 10:00'da (NY 02:00) 200 $ ile takil, o gun tek islem.
Donemler: A 2022-24, B 2025, C 1 Oca - 10 Ara 2026, D son 30 gun (10 Kas - 10 Ara 2026).
  BTC1M=<duzeltilmis pkl> python3 -I altin_67_tek_lot.py   -> altin_67_tek_lot.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = (nym - 1020) % 1440
tmin = t.values.astype('datetime64[m]').astype(np.int64)
K = 0.25
EXIT_S = (1015 - 1020) % 1440
LAST_S = (990 - 1020) % 1440
TP_USD, SL_USD = 200.0, 180.0
LOTS = (1.0, 0.5, 0.3, 0.2, 0.1, 0.05)
T_ATT = (2 * 60 - 1020) % 1440                        # NY 02:00 = TR 10:00 kis


def path(j):
    return (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])


def race(j0, q0, d, e, tp, sl, b):
    """giris j0 mumunun q0 noktasinda; tp / sl fiyat; donus (cikis fiyati, cikis indeksi, neden)."""
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return o[j], j, 'saat'
        pts = path(j)
        for q in range(q0 + 1 if j == j0 else 0, 4):
            p = pts[q]
            if (d > 0 and p >= tp) or (d < 0 and p <= tp): return (p if q == 0 else tp), j, 'hedef'
            if (d > 0 and p <= sl) or (d < 0 and p >= sl): return (p if q == 0 else sl), j, 'stop'
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return c[j], j, 'seans'
        j += 1
    return c[b - 1], b - 1, 'gun'


def first_cross(a, b, up, dw, j0):
    j = j0
    while j < b and sm[j] <= LAST_S:
        pts = path(j)
        for q in range(4):
            if pts[q] > up: return j, q, 1
            if pts[q] < dw: return j, q, -1
        j += 1
    return -1, -1, 0


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
rows = []
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, qx, d = first_cross(a, b, up, dw, a)
    if d == 0: continue
    jT = a + int(np.searchsorted(sm[a:b], T_ATT))
    for mode in ('surekli', 'TR10'):
        if mode == 'TR10' and jx < jT:                  # gec takilma: hemen, ilk kirilim yonunde
            if jT >= b or sm[jT] > LAST_S: continue
            j0, q0, e = jT, 0, o[jT]
        else:
            j0, q0 = jx, qx
            e = (o[jx] if qx == 0 else (up if d > 0 else dw))
        for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
            cost = e * spf
            for L in LOTS:
                res = []
                for dd in (d, -d):
                    tp = e + dd * (TP_USD / (100 * L) + cost)
                    sl = e - dd * (SL_USD / (100 * L) - cost)
                    x, jo, why = race(j0, q0, dd, e, tp, sl, b)
                    pnl = ((x - e) * dd - cost) * 100 * L
                    res.append((pnl, why, int(tmin[jo] - tmin[j0])))
                rows.append((t[a], mode, sname, L, res[0][0], res[0][1], res[0][2], res[1][0], res[1][1]))

X = pd.DataFrame(rows, columns=['gun', 'mod', 'spread', 'lot', 'kar', 'neden', 'dk', 'ters_kar', 'ters_neden'])
X['rast'] = (X.kar + X.ters_kar) / 2
X['rast200'] = ((X.kar >= 199).astype(float) + (X.ters_kar >= 199).astype(float)) / 2
PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'))
out = []
def yaz(s=''):
    print(s); out.append(s)

yaz(__doc__.split('\n')[0]); yaz('')
for mode, mtxt in (('TR10', 'GUNLUK AKIS: her gun TR 10:00\'da 200 $ ile takil (kirilim olduysa hemen, olmadiysa kirilimda), o gun tek islem'),
                   ('surekli', 'SUREKLI ACIK: gunun ilk kiriliminda tek islem (seviyeler TR 01:00 kis)')):
    for sname in ('panel', 'zor'):
        yaz(f'{mtxt}; spread {sname}:')
        yaz('  lot  | donem         | +200 gun | -180 gun | arada kapanan | gunde $  | rastgele yon gunde $ / +200 gun | sonuca ortanca dk')
        for L in LOTS:
            for pn, a0, b0 in PER:
                g = X[(X['mod'] == mode) & (X.spread == sname) & (X.lot == L) & (X.gun >= a0) & (X.gun < b0)]
                if len(g) == 0: continue
                yaz(f'  {L:4.2f} | {pn:13s} | %{(g.kar >= 199).mean()*100:5.1f}   | %{(g.kar <= -179).mean()*100:5.1f}   | %{((g.kar > -179) & (g.kar < 199)).mean()*100:5.1f}        '
                    f'| {g.kar.mean():+7.2f} | {g.rast.mean():+7.2f} / %{g.rast200.mean()*100:4.1f}               | {g.dk.median():5.0f}')
        yaz('')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_67_tek_lot.txt'), 'w').write('\n'.join(out) + '\n')
