"""Istek: "Isleme daha da artir, Ultra olsun, lot en az 0.2".
1) Daha sik kural setleri (0.01 lot $, gunde islem): A trend + B hizli hareket (esik K) + C bant (n, k) [+ C2 ikinci bant].
2) 200 $ hesapta lot = max(0.2, %1 risk lotu), YOL BAZLI: her M15 mumunda acik pozisyonlarin en kotu fiyati
   (mum dibi/tepesi) ile varlik; varlik 0'a inerse hesap biter (stop out).
   a) GERCEK hesap: para eklenmez/cekilmez, her ay basindan baslangic, sonuna kadar ya da batana kadar.
   b) Her sabah 05:00 UTC (08:00 TR) bakiye 200 $'a getirilir (fazlasi cekilir, eksigi / batinca 200 $ eklenir).
Fiyat hareketleri 47 000 $ BTC'ye olceklenir (1 lot = 1 BTC), spread %0.0136, gunluk swap %0.03."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo as C
import mtfsearch as S
o, h, l, c, A, idx = C.o, C.h, C.l, C.c, C.A, C.idx
run = C.run; COST = 0.000136; HB = C.HOLD * 15 / 1440; Z = C.Z; PX = 47000.0
pc = np.roll(c, 1); pc[0] = c[0]; r = np.log(c / pc); sd = pd.Series(r).rolling(30 * 96).std().values

def sigB(k):
    s = np.nan_to_num(np.where(r > k * sd, 1, np.where(r < -k * sd, -1, 0))).astype(np.int64); s[:31 * 96] = 0; return s
def band(n, k):
    m = pd.Series(c).rolling(n).mean().values; s = pd.Series(c).rolling(n).std(ddof=0).values
    base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
    sig = np.nan_to_num(S.filt(base, C.T['h1ema'])).astype(np.int64)
    ex = (np.where(c < m, 1, 0) + np.where(c > m, -1, 0)).astype(np.int64)
    return sig, ex

def trades(sig, ex, stopk, trail, maxb, leg, cost=COST):
    t = run(o, h, l, c, sig, ex, np.nan_to_num(stopk * A), trail, A, 0.0, maxb, cost, HB)
    ei = t[:, 0].astype(int); xi = t[:, 1].astype(int); pos = t[:, 2].astype(int); ep = o[ei]
    xp = ep + pos * ep * (t[:, 4] + cost + HB * (xi - ei + 1))
    sf = stopk * A[ei - 1] / ep                                  # stop mesafesi, fiyatin orani
    return pd.DataFrame({'ei': ei, 'xi': xi, 'pos': pos, 'ep': ep, 'xp': xp, 'sf': sf, 'ret': t[:, 4], 'leg': leg})

def rules(bk, ck, cn=50, c2=None, cost=COST):
    d = [trades(C.SIG_A, Z, 3.0, 6.0, 0, 'A', cost), trades(sigB(bk), Z, 2.0, 0.0, 4, 'B', cost)]
    if ck: s, e = band(cn, ck); d.append(trades(s, e, 1.5, 0.0, 0, 'C', cost))
    if c2: s, e = band(*c2); d.append(trades(s, e, 1.5, 0.0, 0, 'C2', cost))
    return pd.concat(d).sort_values('ei').reset_index(drop=True)

def per001(d):
    """0.01 lot $ (47 000 $ olcekli degil, o gunun fiyatiyla), donemler + yillar."""
    t = idx[d.ei.values]; usd = d.ret.values * d.ep.values * 0.01
    out = []
    for _, a, b in C.P:
        m = (t >= pd.Timestamp(a)) & (t < pd.Timestamp(b)); out.append(usd[m].sum())
    yrs = [usd[(t >= pd.Timestamp(f'{y}-01-01')) & (t < pd.Timestamp(f'{y+1}-01-01'))].sum() for y in range(2022, 2027)]
    return out, yrs

morning = (idx.hour == 5) & (idx.minute == 0)
MORN = np.flatnonzero(morning)

def sim(d, start, end, minlot=0.2, risk=0.01, reset=False):
    """Yol bazli hesap. reset=False: gercek hesap, batinca biter. reset=True: her sabah 200 $."""
    i0, i1 = np.searchsorted(idx, pd.Timestamp(start)), np.searchsorted(idx, pd.Timestamp(end))
    T = d[(d.ei >= i0) & (d.ei < i1)]
    ei, xi, pos, ep, xp, sf = (T[k].values for k in ['ei', 'xi', 'pos', 'ep', 'xp', 'sf'])
    starts = {}
    for j in range(len(ei)): starts.setdefault(int(ei[j]), []).append(j)
    sidx = np.array(sorted(starts))
    bal = 200.0; peak = 200.0; mdd = 0.0; openp = []        # (j, lot)
    dep = 200.0; wd = 0.0; days = 1; blown = win = big = 0; dead = False; ntr = 0; cum = []; streak = mstreak = 0
    def pl(j, lot, px, i):
        return lot * PX * (pos[j] * (px / ep[j] - 1) - COST - HB * (i - ei[j] + 1))
    i = i0
    while i < i1:
        if reset and morning[i] and i > i0:
            if dead: dep += 200.0; streak += 1; mstreak = max(mstreak, streak)
            else:
                streak = 0
                if bal > 200: wd += bal - 200; win += 1; big += bal - 200 >= 400
                else: dep += 200 - bal
            days += 1; bal = 200.0; dead = False; cum.append((idx[i], wd - dep + 200.0))
        if dead:
            k = np.searchsorted(MORN, i + 1)
            if not reset or k >= len(MORN): break
            i = MORN[k]; continue
        for j in starts.get(i, []):
            lot = max(minlot, round(bal * risk / (sf[j] * PX), 2)); openp.append((j, lot)); ntr += 1
        if not openp:
            k = np.searchsorted(sidx, i + 1)
            nxt = sidx[k] if k < len(sidx) else i1
            if reset:
                km = np.searchsorted(MORN, i + 1)
                if km < len(MORN): nxt = min(nxt, MORN[km])
            i = max(i + 1, min(nxt, i1)); continue
        worst = min(bal + sum(pl(j, lot, xp[j] if i == xi[j] else px, i) for j, lot in openp) for px in (l[i], h[i]))
        if worst <= 0:
            bal = 0.0; openp = []; dead = True; blown += 1
            if not reset: return dict(bal=0.0, dead_at=idx[i], mdd=1.0, n=ntr)
            i += 1; continue
        keep = []
        for j, lot in openp:
            if i == xi[j]: bal += pl(j, lot, xp[j], i)
            else: keep.append((j, lot))
        openp = keep
        peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak)
        i += 1
    if reset:
        net = wd - dep + (0.0 if dead else bal)
        cs = pd.Series([v for _, v in cum], index=[t for t, _ in cum])
        yrs = [cs[cs.index < pd.Timestamp(f'{y+1}-01-01')].iloc[-1] - (cs[cs.index < pd.Timestamp(f'{y}-01-01')].iloc[-1] if (cs.index < pd.Timestamp(f'{y}-01-01')).any() else 0.0)
               for y in range(2022, 2027)]
        mon = cs.resample('MS').last().diff().fillna(cs.resample('MS').last().iloc[0])
        return dict(days=days, wd=wd, dep=dep, net=net, blown=blown, win=win, big=big, worst=cs.min(),
                    ddmax=(cs.cummax() - cs).max(), streak=mstreak, yrs=yrs, mpos=(mon > 0).sum(), mn=len(mon))
    return dict(bal=bal + sum(pl(j, lot, c[min(i1 - 1, xi[j])], i1 - 1) for j, lot in openp), dead_at=None, mdd=mdd, n=ntr)

if __name__ == '__main__':
    ndays = (idx[-1] - idx[0]).days
    sets = [('surum 13: B3 + C(50,3)', 3.0, 3.0, 50, None), ('B2.5 + C(50,2.5)', 2.5, 2.5, 50, None),
            ('B2.5 + C(50,2.0)', 2.5, 2.0, 50, None), ('B2.0 + C(50,2.0)', 2.0, 2.0, 50, None),
            ('B3 + C(50,3) + C2(20,2.0)', 3.0, 3.0, 50, (20, 2.0)), ('B3 + C(20,2.0)', 3.0, 2.0, 20, None),
            ('B2.0 + C(50,2.0) + C2(20,2.0)', 2.0, 2.0, 50, (20, 2.0))]
    print('1) KURAL SETLERI, 0.01 lot $ (A trend her setde var), donemler 2022-24 / 2024-25 / 2025-26')
    D = {}
    for name, bk, ck, cn, c2 in sets:
        for cost in [COST, 0.0003]:
            d = rules(bk, ck, cn, c2, cost); p, y = per001(d)
            if cost == COST: D[name] = d
            print(f'  {name:32s} sp%{cost*100:.4f} gunde {len(d)/ndays:4.1f} | ' + ' / '.join(f'{v:+5.0f}' for v in p) +
                  ' | yillar ' + ' '.join(f'{v:+5.0f}' for v in y))
    months = [str(t.date()) for t in pd.date_range('2022-02-01', '2026-11-01', freq='MS')]
    print('\n2a) 200 $ GERCEK HESAP, lot = max(L, %1 risk lotu), her ay basi baslangic (', len(months), 'baslangic ), 2026-12-01\'e kadar')
    print(f'  {"kural seti":32s} {"L":>5} | batan | batis suresi medyan / en kisa | batmayanlarin son bakiyesi medyan (min-max)')
    for name in [s[0] for s in sets]:
        for L in [0.01, 0.05, 0.10, 0.20]:
            R = [sim(D[name], m, '2026-12-01', L) for m in months]
            dead = [(x['dead_at'] - pd.Timestamp(m)).total_seconds() / 86400 for x, m in zip(R, months) if x['dead_at'] is not None]
            alive = [x['bal'] for x in R if x['dead_at'] is None]
            ds = f'{np.median(dead):6.1f} / {min(dead):5.1f} gun' if dead else '     - /     -    '
            al = f'{np.median(alive):8.0f} $ ({min(alive):.0f}-{max(alive):.0f})' if alive else '-'
            print(f'  {name:32s} {L:5.2f} | {len(dead):2d}/{len(R)} | {ds} | {al}')
    print('\n2b) HER SABAH 200 $ (2022-02-01 .. 2026-12-01), lot = max(L, %1 risk lotu)')
    print(f'  {"kural seti":32s} {"L":>5} | gun  | 200$ biten gun | karli gun | +400$ gun | cekilen   | eklenen   | NET')
    for name in [s[0] for s in sets]:
        for L in [0.01, 0.10, 0.20]:
            x = sim(D[name], '2022-02-01', '2026-12-01', L, reset=True)
            print(f'  {name:32s} {L:5.2f} | {x["days"]} | {100*x["blown"]/x["days"]:13.0f}% | {100*x["win"]/x["days"]:8.0f}% | '
                  f'{100*x["big"]/x["days"]:8.1f}% | {x["wd"]:8.0f}$ | {x["dep"]:8.0f}$ | {x["net"]:+8.0f}$')

    print('\n2c) HER SABAH 200 $, lot 0.20: ayrinti')
    for name in ['surum 13: B3 + C(50,3)', 'B3 + C(50,3) + C2(20,2.0)']:
        x = sim(D[name], '2022-02-01', '2026-12-01', 0.20, reset=True)
        print(f'  {name:32s} NET {x["net"]:+.0f}$ | en kotu an {x["worst"]:+.0f}$ | zirveden en buyuk dusus {x["ddmax"]:.0f}$ | '
              f'ust uste batan gun {x["streak"]} | arti ay {x["mpos"]}/{x["mn"]} | yillar ' + ' '.join(f'{v:+.0f}' for v in x['yrs']))
