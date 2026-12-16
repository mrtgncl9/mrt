"""SURUM 74: "KAYBEDIYOR, BU KAZANANI YAP" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Video botu (surum 72-73: sepet bakiyeyi ikiye katla / sifirla) her ayarda kaybetti. Testte arti kalan tek kural surum 70: gunun ilk
Williams kirilimi (gun acilisi +- 0.25 x dunku aralik) yonunde gunde tek islem, stop 0.5 x dunku aralik (0.01 lotta bakiyenin %33'unu
asarsa o kadara kisalir), hedef 2 x stop, NY 16:55 kapanir. Surum 74 bu kurali videodaki gibi cok emirli sepetle acar (toplam lot ayni).
Soru: para cekmeden katlanirsa (videodaki gibi) 200 $ ne olur? Risk (islem basina bakiyenin %'si) 5 / 10 / 25 / 50.
Bot surekli acik: kirilim aninda girer (gece de). Lot = bakiye x risk / (stop x 100), en az 0.01, 1:2000 teminat siniri. Panel spread.
  BTC1M=<duzeltilmis pkl> python3 -I altin_74_kazanan.py   -> altin_74_kazanan.txt"""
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


def path(j):
    return (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])


def first_cross(a, b, up, dw):
    j = a
    while j < b and sm[j] <= LAST_S:
        pts = path(j)
        for q in range(4):
            if pts[q] > up: return j, q, 1
            if pts[q] < dw: return j, q, -1
        j += 1
    return -1, -1, 0


def trade_path(j0, q0, b):
    P_, F_ = [], []
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return np.array(P_), np.array(F_, bool), o[j]
        pts = path(j)
        for q in range(q0 + 1 if j == j0 else 0, 4):
            P_.append(pts[q]); F_.append(q == 0)
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return np.array(P_), np.array(F_, bool), c[j]
        j += 1
    return np.array(P_), np.array(F_, bool), c[b - 1]


def result(Pp, Ff, Xe, e, dd, s, m, cost):
    fav = (Pp - e) * dd
    TPL = m * s + cost; SLL = s - cost
    ht = fav >= TPL; hs = fav <= -SLL
    it = np.argmax(ht) if ht.any() else 10**9
    is_ = np.argmax(hs) if hs.any() else 10**9
    if it == 10**9 and is_ == 10**9: return (Xe - e) * dd - cost, 0
    if it < is_: return (fav[it] if Ff[it] else TPL) - cost, 1
    return (fav[is_] if Ff[is_] else -SLL) - cost, -1


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
info = []                                                  # gun bilgisi
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, qx, d = first_cross(a, b, up, dw)
    info.append((pd.Timestamp(t[a]), a, b, R, up, dw, jx, qx, d, int(np.sign(c[pb - 1] - o[pa])) or 1))
GUN = pd.DatetimeIndex([x[0] for x in info]); ND = len(info)
PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'), ('E video donemi', '2026-01-26', '2026-03-14'))
TR_ = []
for k, (g, a, b, R, up, dw, jx, qx, d, ddun) in enumerate(info):
    if jx < 0: TR_.append(None); continue
    e = o[jx] if qx == 0 else (up if d > 0 else dw)
    Pp, Ff, Xe = trade_path(jx, qx, b)
    TR_.append((e, d, R, Pp, Ff, Xe))

out = []
def yaz(x=''):
    print(x); out.append(x)

def hesap(i0, i1, risk, cap=0.33, spf=P.SP, B0=200.0):
    B = B0; mx = B0; dd = 0.0; ntr = 0; nw = 0; lots = []
    for k in range(i0, i1):
        tr = TR_[k]
        if tr is None: continue
        e, d, R, Pp, Ff, Xe = tr
        s = min(0.5 * R, cap * B)                          # 0.01 lotta 1 $ fiyat = 1 $
        if s <= e * spf: continue
        L = np.floor(B * risk / (100.0 * s) / 0.01 + 1e-9) * 0.01
        if L < 0.01: L = 0.01
        Lm = np.floor(0.9 * B * 2000.0 / (100.0 * e) / 0.01 + 1e-9) * 0.01
        if L > Lm: L = Lm
        if L < 0.01: break
        r, _ = result(Pp, Ff, Xe, e, d, s, 2.0, e * spf)
        pnl = max(r * 100.0 * L, -B)
        B += pnl; ntr += 1; nw += pnl > 0; lots.append(L)
        mx = max(mx, B); dd = max(dd, 1 - B / mx)
        if B < 20: break
    return B, dd, ntr, nw, (np.median(lots) if lots else 0.0)

yaz(__doc__.split('\n')[0]); yaz(f'{ND} islem gunu.'); yaz('')
yaz('1) Donem basinda 200 $, para cekmeden katla: donem sonu bakiye / en derin dusus % / islem / kazanan % / ortanca lot')
for sname, spf in (('panel 0.20 $', P.SP), ('zor 0.37 $', P.SP2)):
    yaz(f'  spread {sname}:')
    for risk in (0.05, 0.10, 0.25, 0.50):
        line = f'   risk %{risk*100:3.0f}:'
        for pn, a0, b0 in PER:
            idx = np.nonzero((GUN >= a0) & (GUN < b0))[0]
            B, dd, ntr, nw, ml = hesap(idx[0], idx[-1] + 1, risk, spf=spf)
            line += f' | {pn[:6]} {B:8.0f} $ dusus %{dd*100:3.0f} {ntr:3d} isl kaz %{nw/max(1,ntr)*100:3.0f} lot {ml:.2f}'
        yaz(line)
yaz('')
yaz('2) Her ayin 1. islem gununde 200 $ ile basla, ay sonuna kadar katla (risk %25, panel): ay sonu bakiye dagilimi')
ay = pd.Series(np.arange(ND), index=GUN)
for pn, a0, b0 in PER[:3]:
    ends = []
    for m, grp in ay[(ay.index >= a0) & (ay.index < b0)].groupby(ay[(ay.index >= a0) & (ay.index < b0)].index.to_period('M')):
        B, dd, ntr, nw, ml = hesap(grp.iloc[0], grp.iloc[-1] + 1, 0.25)
        ends.append(B)
    e = np.array(ends)
    yaz(f'  {pn:10s}: {len(e)} ay | ortanca {np.median(e):6.0f} $ | 200 ustu ay %{(e > 200).mean()*100:3.0f} | 400+ %{(e >= 400).mean()*100:3.0f} | 100 alti %{(e < 100).mean()*100:3.0f} | en iyi {e.max():6.0f} en kotu {e.min():5.0f}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_74_kazanan.txt'), 'w').write('\n'.join(out) + '\n')
