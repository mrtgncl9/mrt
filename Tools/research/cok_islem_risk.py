"""cok_islem_hesap.py devami: 200 $ hesapta 9 kol ayni anda acilinca (0.01 lot bile) hesap cogu zaman batiyor.
Risk yonetimi: (1) ayni anda en fazla N pozisyon, (2) 0.01 lotun stop riski bakiyenin %cap'ini asarsa o islem atlanir,
(3) lot = bakiye / B (her B $ icin 0.01 lot, en az 0.01). YOL BAZLI hesap (her M15 mumunda acik pozisyonlarin en kotu fiyati).
57 ay basi baslangic, 200 $ gercek hesap, 2026-12-01'e kadar."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cok_islem_hesap as CH
U = CH.U
idx, l, h, c = U.idx, U.l, U.h, U.c; PX = U.PX; COST = U.COST; HB = U.HB

def sim2(d, start, end, max_open=99, cap=0.0, per=0.0, minlot=0.01, bal0=200.0):
    i0, i1 = np.searchsorted(idx, pd.Timestamp(start)), np.searchsorted(idx, pd.Timestamp(end))
    T = d[(d.ei >= i0) & (d.ei < i1)]
    ei, xi, pos, ep, xp, sf = (T[k].values for k in ['ei', 'xi', 'pos', 'ep', 'xp', 'sf'])
    starts = {}
    for j in range(len(ei)): starts.setdefault(int(ei[j]), []).append(j)
    bal = bal0; peak = bal0; mdd = 0.0; openp = []; ntr = 0
    def pl(j, lot, px, i): return lot * PX * (pos[j] * (px / ep[j] - 1) - COST - HB * (i - ei[j] + 1))
    sidx = np.array(sorted(starts))
    i = i0
    while i < i1:
        for j in starts.get(i, []):
            if len(openp) >= max_open: continue
            lot = max(minlot, 0.01 * np.floor(bal / per)) if per > 0 else minlot   # her per $ icin 0.01 lot
            if cap > 0 and lot * sf[j] * PX > cap * bal: continue
            openp.append((j, lot)); ntr += 1
        if not openp:
            k = np.searchsorted(sidx, i + 1)                    # acik pozisyon yok: sonraki girise atla
            i = max(i + 1, min(sidx[k] if k < len(sidx) else i1, i1)); continue
        worst = min(bal + sum(pl(j, lot, xp[j] if i == xi[j] else px, i) for j, lot in openp) for px in (l[i], h[i]))
        if worst <= 0:
            return dict(bal=0.0, dead=True, mdd=1.0, n=ntr)
        keep = []
        for j, lot in openp:
            if i == xi[j]: bal += pl(j, lot, xp[j], i)
            else: keep.append((j, lot))
        openp = keep
        peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak)
        i += 1
    return dict(bal=bal, dead=False, mdd=mdd, n=ntr)

if __name__ == '__main__':
    D = CH.build(U.COST)
    months = [str(x.date()) for x in pd.date_range('2022-03-01', '2026-11-01', freq='MS')]
    print('200 $ GERCEK HESAP, 57 baslangic -> 2026-12-01. Sutunlar: batan | son bakiye medyan (25%-75%) | max dusus medyan | 1 ay sonra medyan, <200 | islem/gun')
    for mo, cap, per in [(99, 0, 0), (3, 0, 0), (2, 0, 0), (1, 0, 0), (3, 0.05, 0), (2, 0.05, 0), (2, 0.03, 0), (1, 0.05, 0),
                         (2, 0.05, 1000), (3, 0.05, 1000), (2, 0.05, 2000), (2, 0.03, 1000)]:
        R = [sim2(D, m, '2026-12-01', mo, cap, per) for m in months]
        R1 = [sim2(D, m, str((pd.Timestamp(m) + pd.offsets.MonthBegin(1)).date()), mo, cap, per) for m in months]
        fin = np.array([x['bal'] for x in R]); m1 = np.array([x['bal'] for x in R1])
        days = np.array([(pd.Timestamp('2026-12-01') - pd.Timestamp(m)).days for m in months])
        tpd = np.mean([x['n'] / dd for x, dd in zip(R, days) if not x['dead']]) if any(not x['dead'] for x in R) else 0
        print(f'  max_acik={mo:2d} cap=%{cap*100:.0f} lot=bakiye/{per or "-"}: batan {sum(x["dead"] for x in R):2d}/57 | '
              f'son {np.median(fin):7.0f}$ ({np.percentile(fin,25):.0f}-{np.percentile(fin,75):.0f}) | '
              f'dusus %{100*np.median([x["mdd"] for x in R]):.0f} | 1 ay: {np.median(m1):.0f}$, <200: {(m1<200).sum()}/57 | {tpd:.1f}/gun', flush=True)
