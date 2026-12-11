"""Istek: 200 $ kasa, her sabah (08:00 TR = 05:00 UTC) bakiye 200 $'a getirilir: fazlasi cekilir, eksigi eklenir.
Hedef: gunde +500 $. Surum 7 (A trend + B hizli hareket) islemleri, sabit lot.
GERCEKCI: her M15 mumunda acik pozisyonlarin en kotu fiyati (mum dibi/tepesi) ile VARLIK hesaplanir;
varlik 0'a inerse hesap sifirlanir (stop out), pozisyonlar kapanir, ertesi sabah 200 $ eklenir.
Fiyat hareketleri 47 000 $ BTC'ye olceklenir, spread %0.0136 + gunluk swap %0.03. Donem: 2025-09-01 .. 2026-11-30."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo as C
o, h, l, c, A, idx = C.o, C.h, C.l, C.c, C.A, C.idx
COST = 0.000136; HB = C.HOLD * 15 / 1440; Z = C.Z
def trades(sig, stopk, trail, maxb):
    t = C.run(o, h, l, c, sig, Z, np.nan_to_num(stopk * A), trail, A, 0.0, maxb, COST, HB)
    ei = t[:, 0].astype(int); ex = t[:, 1].astype(int); pos = t[:, 2].astype(int); ep = o[ei]
    xp = ep + pos * ep * (t[:, 4] + COST + HB * (ex - ei + 1))
    return [(a, b, p, e, x) for a, b, p, e, x in zip(ei, ex, pos, ep, xp)]
T_ALL = sorted(trades(C.SIG_A, 3.0, 6.0, 0) + trades(C.SIG_B, 2.0, 0.0, 4))
morning = (idx.hour == 5) & (idx.minute == 0)

def sim(L, start, end, target=0.0, goal=500.0):
    """target > 0: varlik 200 + target'a ulasinca (mum kapanisinda) hepsi kapanir, ertesi sabaha kadar islem yok."""
    i0, i1 = np.searchsorted(idx, pd.Timestamp(start)), np.searchsorted(idx, pd.Timestamp(end))
    starts = {}
    for t in T_ALL:
        if i0 <= t[0] < i1: starts.setdefault(t[0], []).append(t)
    k = L * 47000.0                    # L lot = L BTC; 47 000 $ fiyatta pozisyon degeri, k x getiri = $
    bal = 0.0; dep = wd = 0.0; blown = big = days = 0; openp = []; dead = True; done = False
    cum = []; streak = mstreak = 0
    def pl(t, px, i):
        a, b, p, e, x = t
        return k * (p * (px / e - 1) - COST - HB * (i - a + 1))
    for i in range(i0, i1):
        if morning[i]:
            if days: cum.append(wd - dep + (0 if dead else bal))
            days += 1
            if dead:
                dep += 200; bal = 200.0; dead = False; streak += 1; mstreak = max(mstreak, streak)
            else:
                streak = 0
                if bal > 200: x = bal - 200; wd += x; big += x >= goal - 1e-6
                else: dep += 200 - bal
                bal = 200.0
            done = False
        if dead: continue
        if not done:
            for t in starts.get(i, []): openp.append(t)
        if not openp: continue
        worst = min(bal + sum(pl(t, t[4] if i == t[1] else px, i) for t in openp) for px in (l[i], h[i]))
        if worst <= 0:                                        # mum ici stop out
            bal = 0.0; openp = []; dead = True; blown += 1; continue
        if target > 0 and bal + sum(pl(t, t[4] if i == t[1] else c[i], i) for t in openp) >= 200 + target:
            bal += sum(pl(t, t[4] if i == t[1] else c[i], i) for t in openp); openp = []; done = True; continue
        keep = []
        for t in openp:
            if i == t[1]: bal += pl(t, t[4], i)
            else: keep.append(t)
        openp = keep
    net = wd - dep + (0 if dead else bal)
    return dict(days=days, wd=wd, dep=dep, net=net, big=big, blown=blown, worst=min(cum) if cum else 0, streak=mstreak)

if __name__ == '__main__':
 for target in [0.0, 500.0]:
     print('\n' + ('HEDEF YOK (kazanan kosar)' if target == 0 else 'HEDEF +500 $: ulasinca kapat, o gun dur'))
     for name, st, en in C.P:
         print(f'  {name}  (gun, islem/gun: {len([t for t in T_ALL if np.searchsorted(idx, pd.Timestamp(st)) <= t[0] < np.searchsorted(idx, pd.Timestamp(en))]) / ((pd.Timestamp(en) - pd.Timestamp(st)).days):.1f})')
         print(f'  {"lot":>5} | {"cekilen":>8} | {"eklenen":>8} | {"NET":>8} | {"+500$ gun":>9} | {"200$ biten gun":>14} | {"en kotu an":>10} | ust uste batis')
         for L in [0.01, 0.05, 0.10, 0.20, 0.40, 0.80, 1.50]:
             r = sim(L, st, en, target)
             print(f'  {L:5.2f} | {r["wd"]:7.0f}$ | {r["dep"]:7.0f}$ | {r["net"]:+7.0f}$ | {100*r["big"]/r["days"]:8.1f}% | {100*r["blown"]/r["days"]:13.0f}% | {r["worst"]:+9.0f}$ | {r["streak"]} gun')
