"""hedef_cesur.py devam: tek atis (tum kasa) sinyal girisi; stop komsulari, 'sinyal yoksa N saat sonra trend yonunde gir'
(karma), yillara gore +400 orani. 200 $ ve ayrica 124.82 $ baslangic (hedef yine +400)."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import hedef_cesur as H
def one(di, p, wait_h, start=200.0, target=400.0):
    E = start; goal = start + target
    j, jend = H.d1[di], H.d1[di + 1]; i15, i15end = H.d15[di], H.d15[di + 1]
    k = i15
    while k < i15end - 1 and H.sigA[k] == 0 and H.sigB[k] == 0: k += 1
    tsig = H.idx15[k + 1] if k < i15end - 1 else None
    tlim = H.t1[j] + int(wait_h * 3600e9) if wait_h is not None else None
    if tsig is not None and (tlim is None or tsig <= tlim):
        pos = H.sigA[k] if H.sigA[k] != 0 else H.sigB[k]; j = np.searchsorted(H.t1, tsig)
    elif tlim is not None:
        j = np.searchsorted(H.t1, tlim); k15 = max(0, np.searchsorted(H.idx15, H.t1[j], 'right') - 2); pos = H.reg15[k15] or 1
    else: return E, 0
    if j >= jend: return E, 0
    ep = H.o1[j]; d = p * ep; lot = E / (d + ep * H.SPREAD); tpd = (goal - E + lot * ep * H.SPREAD) / lot
    xp, res, kx = H.walk(H.o1, H.h1, H.l1, H.c1, j, jend, pos, ep - pos * d, ep + pos * tpd)
    return max(0.0, E + lot * pos * (xp - ep) - lot * ep * H.SPREAD), res
yrs = pd.DatetimeIndex(H.days[:-1].astype('datetime64[ns]')).year.values
if __name__ == '__main__':
    for start in [200.0, 124.82]:
        print(f'\nBASLANGIC {start} $, hedef +400 $ (teori en fazla %{100*start/(start+400):.0f})')
        print(f'{"stop %":>6} {"bekle":>7} | {"+400":>6} | {"giden":>6} | {"arada":>6} | yillar +400 % (2022..2026)')
        for p in [0.004, 0.005, 0.006, 0.0075]:
            for wh in [None, 6, 3, 0]:
                r = [one(di, p, wh, start) for di in range(len(H.d1) - 1)]
                E = np.array([x[0] for x in r]); goal = start + 400
                w = E >= goal - 1e-6; b = E <= 1.0
                yy = ' '.join(f'{100*w[yrs == y].mean():4.0f}' for y in range(2022, 2027))
                print(f'{100*p:6.2f} {"sinyal" if wh is None else f"{wh}s/trend":>7} | {100*w.mean():5.1f}% | {100*b.mean():5.1f}% | {100*(1-w.mean()-b.mean()):5.1f}% | {yy}')
