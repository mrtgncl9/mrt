"""Istek (12 Aralik 2026): "Her islemde kar cok beklemesin". Altin (XAUUSD 1 dk), gunde COK islem: pozisyon yoksa hemen
girer, kucuk kar al (TP fiyatta $), stop (SL fiyatta $), en fazla M dakika bekler (sonra piyasadan kapatir). Gun 05:00 UTC
(TR 08:00) baslar, 20:45 UTC biter; gunluk kar +200 $ olunca ya da 200 $ (kasa - 3 $) gidince o gun durur.
Yon: H1 EMA50 trendi, son M1 mumunun yonu (momentum) ya da rastgele (kontrol).
Islem basi kazanc W $ (lot = W / (100 x TP)). Plan: her sabah 200 $. Spread %0.01 ve %0.02.
SECIM (onceden): 2022-2024'te spread %0.01'de ortalama gunu en yuksek ayar; 2025-2026 ve 1-10 Aralik test."""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
o1, h1, l1, c1, t1 = A.o1, A.h1, A.l1, A.c1, A.t1
# dakika basina yon: son kapanmis H1 trendi; son kapanmis M1 mumunun yonu
H = A.H; th = pd.Series(A.trend_h.values, index=H.index + pd.Timedelta(hours=1))
dir_tr = th.reindex(A.M.index, method='ffill').fillna(0).values.astype(np.int64)
mom = np.sign(c1 - o1); dir_mo = np.roll(mom, 1).astype(np.int64); dir_mo[dir_mo == 0] = 1
rng = np.random.default_rng(1); dir_rn = rng.choice(np.array([-1, 1]), len(o1)).astype(np.int64)

@njit(cache=True)
def day(o, h, l, dirs, j0, jend, tp, sl, oz, spread, hold, target, maxloss):
    pnl = 0.0; n = 0; j = j0
    while j < jend - 1:
        pos = dirs[j]
        if pos == 0: pos = 1
        ep = o[j]; stp = ep - pos * sl; ttp = ep + pos * tp
        xp = 0.0; k = j; done = False
        while k < jend:
            if hold > 0 and k - j >= hold: xp = o[k]; done = True; break
            if pos == 1:
                if o[k] <= stp: xp = o[k]; done = True; break
                if l[k] <= stp: xp = stp; done = True; break
                if o[k] >= ttp: xp = o[k]; done = True; break
                if h[k] >= ttp: xp = ttp; done = True; break
            else:
                if o[k] >= stp: xp = o[k]; done = True; break
                if h[k] >= stp: xp = stp; done = True; break
                if o[k] <= ttp: xp = o[k]; done = True; break
                if l[k] <= ttp: xp = ttp; done = True; break
            k += 1
        if not done: xp = o[jend - 1]; k = jend - 1
        pnl += oz * pos * (xp - ep) - oz * ep * spread; n += 1
        if pnl >= target or pnl <= -maxloss: break
        j = k + 1
    if pnl < -200.0: pnl = -200.0
    return pnl, n

def run(dirs, tp, slx, W, hold, sp, target=200.0):
    oz = W / tp; out = np.zeros(len(A.days)); nn = np.zeros(len(A.days)); ok = np.zeros(len(A.days), bool)
    for di in range(len(A.days)):
        j0, jend = A.D0[di], A.D1[di]
        if jend - j0 < 60: continue
        out[di], nn[di] = day(o1, h1, l1, dirs, j0, jend, tp, tp * slx, oz, sp, hold, target, 197.0); ok[di] = True
    return out, nn, ok

if __name__ == '__main__':
    sel = (A.yrs <= 2024); tst = (A.yrs >= 2025) & ~A.dec
    res = []
    for dname, dirs in (('trend', dir_tr), ('momentum', dir_mo), ('rastgele', dir_rn)):
        for tp in (1.0, 2.0, 3.0):
            for slx in (1.0, 2.0):
                for W in (50.0, 100.0):
                    for hold in (15, 30, 0):
                        pnl, nn, ok = run(dirs, tp, slx, W, hold, 0.0001)
                        a, b, c = ok & sel, ok & tst, ok & A.dec
                        res.append(dict(yon=dname, tp=tp, sl=tp * slx, W=W, hold=hold, lot=W / tp / 100,
                                        win_a=(pnl[a] >= 199).mean(), lose_a=(pnl[a] <= -190).mean(), avg_a=pnl[a].mean(),
                                        win_b=(pnl[b] >= 199).mean(), avg_b=pnl[b].mean(), dec=pnl[c].sum(), decw=int((pnl[c] >= 199).sum()),
                                        n=nn[ok & ~A.dec].mean()))
    R = pd.DataFrame(res)
    R.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_hizli_sonuc.csv'), index=False)
    pd.set_option('display.width', 250)
    print('En iyi 12 (2022-24 ortalama gun, spread %0.01):')
    print(R.sort_values('avg_a', ascending=False).head(12).round(3).to_string(index=False))
    print('\nYon ozetleri (ortalama gun 2022-24, tum ayarlar):', R.groupby('yon').avg_a.mean().round(1).to_dict())
    print('Ayarlarin kaci 2022-24 arti:', int((R.avg_a > 0).sum()), '/', len(R))
    b = R[R.yon != 'rastgele'].sort_values('avg_a', ascending=False).iloc[0]
    print('\nSECILEN:', b.to_dict())
    for sp in (0.00005, 0.0001, 0.0002):
        dirs = dir_tr if b.yon == 'trend' else dir_mo
        pnl, nn, ok = run(dirs, b.tp, b.sl / b.tp, b.W, int(b.hold), sp)
        x = pnl[ok & ~A.dec]; yy = ' '.join(f'{100 * (pnl[ok & (A.yrs == y) & ~A.dec] >= 199).mean():.0f}' for y in range(2022, 2027))
        print(f'  spread %{sp * 100:.3f}: +200 gun %{100 * (x >= 199).mean():.1f}, 200$ giden %{100 * (x <= -190).mean():.1f}, ort gun {x.mean():+.1f} $, '
              f'gunde {nn[ok & ~A.dec].mean():.1f} islem | yillar +200 %: {yy} | 1-10 Ara {pnl[ok & A.dec].sum():+.0f} $ ({int((pnl[ok & A.dec] >= 199).sum())}/{int((ok & A.dec).sum())})')
