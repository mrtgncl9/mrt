"""Surum 18 EA mantiginin satir satir Python kopyasi (BTC_18_Rejim_Kollar.mq5): her M15 kapanisinda kollar sirayla,
gercek pozisyon / SANAL pozisyon (limit ya da risk yuzunden acilmayan), en fazla InpMaxOpen, %InpMaxRiskPct risk siniri.
Amac: EA'nin yaptigi sey test edilen seyle (cok_islem_risk.sim2) ayni mi? Ayrica EA'nin 700 H1 mumluk pencereli rejim
hesabi tum gecmisle hesaplanan rejimle ayni mi?"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cok_islem as K
U, S, C = K.U, K.S, K.C
o, h, l, c, A, idx = U.o, U.h, U.l, U.c, U.A, U.idx
REG = C.T['h1bb']; PX = U.PX; COST = U.COST; HB = U.HB
n = len(c)

def roll_max(x, k): return np.roll(pd.Series(x).rolling(k).max().values, 1)
def roll_min(x, k): return np.roll(pd.Series(x).rolling(k).min().values, 1)

# kol tanimlari (EA DefineLegs ile ayni sira)
LEGS = [('A', 'don', 40, 0, 3.0, 6.0), ('B', 'burst', 0, 0, 2.0, 0.0), ('C', 'band', 50, 3.0, 1.5, 0.0),
        ('D', 'band', 20, 2.0, 1.5, 0.0), ('E', 'don', 20, 0, 3.0, 6.0), ('F', 'band', 50, 2.5, 1.5, 0.0),
        ('G', 'band', 30, 2.0, 1.5, 0.0), ('H', 'band', 100, 2.0, 1.5, 0.0), ('I', 'ema', 9, 21, 2.0, 0.0)]
SIG, EXL, EXS = [], [], []          # sinyal, long cikis, short cikis (mum kapanisinda)
for code, t, p1, p2, sl, tr in LEGS:
    z = np.zeros(n, bool)
    if t == 'don':
        hh, ll = roll_max(h, p1), roll_min(l, p1)
        s = np.where((c > hh) & (REG > 0), 1, np.where((c < ll) & (REG < 0), -1, 0)); xl, xs = z, z
    elif t == 'burst':
        s = U.sigB(3.0); xl, xs = z, z
    elif t == 'band':
        m = pd.Series(c).rolling(p1).mean().values; sd = pd.Series(c).rolling(p1).std(ddof=0).values
        s = np.where((c > m + p2 * sd) & (REG > 0), 1, np.where((c < m - p2 * sd) & (REG < 0), -1, 0))
        xl, xs = c < m, c > m
    else:
        ef, es = S.ema(c, p1), S.ema(c, p2)
        up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1)); dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
        s = np.where(up & (REG > 0), 1, np.where(dn & (REG < 0), -1, 0)); xl, xs = dn, up
    SIG.append(np.nan_to_num(s).astype(int)); EXL.append(np.asarray(xl)); EXS.append(np.asarray(xs))

def run_ea(start, end, max_open=3, cap=0.05, lot=0.01, bal0=200.0, log=None, reset=False, target=0.0, dayclose=False, notx=0.0):
    """log: liste verilirse her kapanan islem (zaman, $) eklenir. reset=True: her sabah 05:00 UTC (08:00 TR) bakiye
    bal0'a getirilir (fazlasi cekilir, eksigi eklenir); hesap biterse pozisyonlar kapanir, ertesi sabah bal0 ile devam.
    target > 0: gun icinde varlik gun basi bakiyesi + target olunca hepsi kapanir, ertesi 08:00 TR'ye kadar islem yok.
    dayclose: her 08:00 TR'de acik pozisyonlar kapanir (gunluk hesap temiz baslar).
    notx > 0: her yeni pozisyonun buyuklugu (notional) = notx x o anki bakiye (lot sabit degil; EA surum 21 gibi)."""
    i0, i1 = np.searchsorted(idx, pd.Timestamp(start)), np.searchsorted(idx, pd.Timestamp(end))
    L = len(LEGS)
    rp = [None] * L      # gercek: [dir, ep, sl, best, e(giris mumu)]
    vp = [None] * L      # sanal:  [dir, sl, best, e]
    bal = bal0; peak = bal0; mdd = 0.0; ntr = 0; low = bal0; low_t = None
    dead = False; dep = bal0; wd = 0.0; days = []          # reset modu: gunluk sonuc (bal0'a gore)
    day0 = bal0; paused = False; nhit = 0; nday = 1
    def book(t, v):
        if log is not None: log.append((t, v))
    def pl(d, ep, xp, bars, L): return L * PX * (d * (xp / ep - 1) - COST - HB * bars)
    for j in range(i0, min(i1, n - 1)):
        morning = j > i0 and idx[j].hour == 5 and idx[j].minute == 0
        if morning and dayclose and not dead:
            for k in range(L):
                q = rp[k]
                if q is not None:
                    v_ = pl(q[0], q[1], o[j], j - q[4], q[5]); bal += v_; book(idx[j], v_); rp[k] = None
            vp = [None] * L
        if reset and morning:
            if dead: days.append(-bal0); dep += bal0
            else:
                days.append(bal - bal0)
                if bal > bal0: wd += bal - bal0
                else: dep += bal0 - bal
            bal = bal0; dead = False
        if morning: day0 = bal; paused = False; nday += 1
        if dead or paused: continue
        # 1) mum icinde gercek stoplar
        for k in range(L):
            q = rp[k]
            if q is None: continue
            d, ep, sl, best, e = q[:5]
            if (d > 0 and l[j] <= sl) or (d < 0 and h[j] >= sl):
                xp = (o[j] if (d > 0 and o[j] <= sl) or (d < 0 and o[j] >= sl) else sl)
                v_ = pl(d, ep, xp, j - e + 1, q[5]); bal += v_; book(idx[j], v_); rp[k] = None
        # 2) hesap batti mi (mumun en kotu fiyati)
        if any(q is not None for q in rp):
            worst = min(bal + sum(pl(q[0], q[1], px, j - q[4] + 1, q[5]) for q in rp if q is not None) for px in (l[j], h[j]))
            if worst <= 0:
                if not reset: return dict(bal=0.0, dead=True, mdd=1.0, n=ntr, low=0.0, low_t=idx[j], nhit=nhit, nday=nday)
                book(idx[j], -bal); dead = True; bal = 0.0; rp = [None] * L; vp = [None] * L
                continue
        if target > 0:
            op_ = [q for q in rp if q is not None]
            best = max(bal + sum(pl(q[0], q[1], px, j - q[4] + 1, q[5]) for q in op_) for px in (l[j], h[j])) if op_ else bal
            if best >= day0 + target:
                if op_: book(idx[j], day0 + target - bal); bal = day0 + target
                rp = [None] * L; vp = [None] * L; paused = True; nhit += 1
                continue
        # 3) mum kapanisi: kollar sirayla (EA ProcessLeg)
        for k, (code, t, p1, p2, slk, trk) in enumerate(LEGS):
            sig = SIG[k][j]
            def leg_exit(d, e):
                if sig == -d: return True
                if t in ('band', 'ema'): return bool(EXL[k][j]) if d > 0 else bool(EXS[k][j])
                if t == 'burst': return (j + 1) - e >= 4
                return False
            q = rp[k]
            if q is not None:
                d, ep, sl, best, e = q[:5]
                if leg_exit(d, e):
                    v_ = pl(d, ep, o[j + 1], j + 1 - e, q[5]); bal += v_; book(idx[j + 1], v_); rp[k] = None
                    continue
                if trk > 0:
                    if d > 0: best = max(best, c[j]); sl = max(sl, best - trk * A[j])
                    else:     best = min(best, c[j]); sl = min(sl, best + trk * A[j])
                    rp[k] = [d, ep, sl, best, e, q[5]]
                continue
            v = vp[k]
            if v is not None:
                d, vsl, vb, e = v
                if (d > 0 and l[j] <= vsl) or (d < 0 and h[j] >= vsl):
                    vp[k] = None
                else:
                    if trk > 0:
                        if d > 0: vb = max(vb, c[j]); vsl = max(vsl, vb - trk * A[j])
                        else:     vb = min(vb, c[j]); vsl = min(vsl, vb + trk * A[j])
                        vp[k] = [d, vsl, vb, e]
                    if leg_exit(d, e): vp[k] = None
                    continue
            if sig == 0 or A[j] <= 0: continue
            ep = o[j + 1]; sl = ep - sig * slk * A[j]
            nopen = sum(q is not None for q in rp)
            mx = max_open if max_open > 0 else (2 if bal < 500 else (3 if bal < 1000 else 9))   # 0 = otomatik (EA InpMaxOpen=0)
            Le = notx * bal / PX if notx > 0 else lot
            risk = Le * PX * slk * A[j] / ep
            if nopen >= mx or (cap > 0 and risk > cap * bal):
                vp[k] = [sig, sl, ep, j + 1]
                continue
            rp[k] = [sig, ep, sl, ep, j + 1, Le]; ntr += 1
        peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak)
        if bal < low: low = bal; low_t = idx[j]
    if reset:
        return dict(days=np.array(days), dep=dep, wd=wd, net=wd - dep + (0.0 if dead else bal), n=ntr)
    return dict(bal=bal, dead=False, mdd=mdd, n=ntr, low=low, low_t=low_t, nhit=nhit, nday=nday)

if __name__ == '__main__':
    import time; t0 = time.time()
    H = S.M1.resample('1h').agg({'c': 'last'}).dropna().c.values
    full = S.bb_regime(H)
    rng = np.random.default_rng(3); pts = rng.choice(np.arange(800, len(H)), 300, replace=False)
    mism = 0
    for p in pts:
        seg = H[p - 700:p + 1]; reg = 0
        for i in range(49, len(seg)):
            w = seg[i - 49:i + 1]; m = w.mean(); sd = w.std()
            if reg == 1 and seg[i] < m: reg = 0
            elif reg == -1 and seg[i] > m: reg = 0
            if reg == 0:
                if seg[i] > m + 2.5 * sd: reg = 1
                elif seg[i] < m - 2.5 * sd: reg = -1
        mism += (reg != full[p])
    print(f'Rejim: EA 700 mumluk pencere vs tum gecmis, 300 rastgele H1 mumu: farkli {mism}', flush=True)

    r = run_ea('2022-03-01', '2026-12-01', 99, 0.0, 0.01, 1e9)
    print(f'EA kopyasi, limitsiz, 0.01 lot (47 000 $ olcekli): toplam {r["bal"]-1e9:+.0f}$, islem {r["n"]} ({r["n"]/(pd.Timestamp("2026-12-01")-pd.Timestamp("2022-03-01")).days:.1f}/gun)', flush=True)
    months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
    for mo, cap in [(0, 0.05), (3, 0.05), (2, 0.05)]:
        R = [run_ea(m, '2026-12-01', mo, cap) for m in months]
        fin = np.array([x['bal'] for x in R]); days = [(pd.Timestamp('2026-12-01') - pd.Timestamp(m)).days for m in months]
        R1 = [run_ea(m, str((pd.Timestamp(m) + pd.offsets.MonthBegin(1)).date()), mo, cap) for m in months]
        m1 = np.array([x['bal'] for x in R1])
        print(f'EA kopyasi 200$ max_acik={mo} cap=%{cap*100:.0f}: batan {sum(x["dead"] for x in R)}/57 | son {np.median(fin):.0f}$ '
              f'({np.percentile(fin,25):.0f}-{np.percentile(fin,75):.0f}) | dusus medyan %{100*np.median([x["mdd"] for x in R]):.0f} en kotu %{100*max(x["mdd"] for x in R):.0f} | '
              f'1 ay {np.median(m1):.0f}$ <200 {(m1<200).sum()}/57 | {np.mean([x["n"]/d for x, d in zip(R, days)]):.1f}/gun | {time.time()-t0:.0f}s', flush=True)
        lows = np.array([x['low'] for x in R])
        print(f'   en dusuk bakiye: <100$ {(lows<100).sum()}/57, <50$ {(lows<50).sum()}/57, <20$ {(lows<20).sum()}/57 | 200$ altina hic inmeyen {(lows>=200).sum()}/57 | '
              f'son bakiye <200$ {(fin<200).sum()}/57', flush=True)
        bad = sorted([(x['low'], m, str(x['low_t'])[:10], x['bal']) for x, m in zip(R, months)])[:6]
        print('   en kotu 6:', ' | '.join(f'{m[:7]} basla, dip {lo:.0f}$ ({t}), son {b:.0f}$' for lo, m, t, b in bad), flush=True)
