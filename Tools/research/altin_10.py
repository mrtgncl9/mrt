"""Istek (12 Aralik 2026): "Gunde tek islemle 200-400 alamayiz, en kotu 10 islemde anca aliriz kucuk karla".
Altin (XAUUSD 1 dk): gunde cok islem, her islem kucuk kar. Islem basi net kar T (20 / 40 $, spread dahil),
islem basi risk R = k x T (k = 1 / 2 / 3; stopta en fazla R $ gider), stop fiyatin %p'si; lot = R / stop.
Gun icinde +200 $ (T=40 icin ayrica +400) olana, -200 $ gidene ya da islem sayisi siniri dolana kadar
yeni islem; 05:00-20:45 UTC. Giris: ilk islem surum 23 gibi (sinyal, 3 saat yoksa H1 trend); sonrakiler
'hemen' (kapaninca H1 trend yonunde) ya da 'sinyal' (siradaki sinyal, 3 saatte yoksa trend) ya da
'rastgele' (kontrol). Her sabah 200 $. SECIM (onceden): 2022-2024, spread %0.01, ortalama gun."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
from altin_kisa import walk2
from altin_50 import next_entry, TRD
o1, t1 = A.o1, A.t1
MINQ = 1.0                                      # en kucuk pozisyon: altinda 0.01 lot = 1 ons

def day(di, T, R, p, sp, mode, cap, target=200.0, loss=197.0, rng=None):
    j, jend = A.D0[di], A.D1[di]
    if jend - j < 60: return None
    g = 0.0; n = 0; w = 0
    while j < jend - 1 and n < cap and g < target - 1e-6 and g > -loss + 1e-6:
        base = {'rastgele': 'sinyal', 'rastgele_h': 'hemen', 'hemen0': 'hemen', 'rastgele_0': 'hemen'}.get(mode, mode)
        x = next_entry(j, jend, base, n == 0 and not mode.endswith('0'))   # ...0: ilk islem de hemen
        j, pos = x
        if mode.startswith('rastgele'): pos = 1 if rng.random() < 0.5 else -1
        if j >= jend - 1: break
        ep = o1[j]; d = p * ep
        risk = min(R, loss + g); need = min(T, target - g)
        oz = max(MINQ, risk / (d + ep * sp)); tpd = (need + oz * ep * sp) / oz
        xp, res, kx = A_walk(j, jend, pos, ep - pos * d, ep + pos * tpd)
        pl = oz * pos * (xp - ep) - oz * ep * sp
        g += pl; n += 1; w += pl > 0
        if res == 0: break
        j = kx + 1
    return max(-200.0, g), n, w

def A_walk(j, jend, pos, sl, tp):
    return walk2(A.o1, A.h1, A.l1, j, jend, pos, sl, tp)

def run(T, k, p, sp, mode, cap, target=200.0, seed=1):
    rng = np.random.default_rng(seed)
    R = [(di, *x) for di in range(len(A.days)) if (x := day(di, T, k * T, p, sp, mode, cap, target, rng=rng)) is not None]
    di = np.array([r[0] for r in R]); g = np.array([r[1] for r in R]); n = np.array([r[2] for r in R]); w = np.array([r[3] for r in R])
    sel = (A.yrs <= 2024)[di]; tst = ((A.yrs >= 2025) & ~A.dec)[di]; dc = A.dec[di]
    hi = target - 1
    return dict(spread=sp, giris=mode, T=T, risk=k * T, stop=p * 100, cap=cap, hedef=target,
                win_a=100 * (g[sel] >= hi).mean(), lose_a=100 * (g[sel] <= -190).mean(), ort_a=g[sel].mean(),
                win_b=100 * (g[tst] >= hi).mean(), lose_b=100 * (g[tst] <= -190).mean(), ort_b=g[tst].mean(),
                dec=g[dc].sum(), decw=int((g[dc] >= hi).sum()), islem=n[~dc].mean(),
                isabet=100 * w[~dc].sum() / max(1, n[~dc].sum()), net=g[~dc].sum())

def show(r):
    print(f"{r['spread'] * 100:.2f} {r['giris']:8s} T {r['T']:2.0f} R {r['risk']:3.0f} stop %{r['stop']:.2f} cap {r['cap']:2d} H{r['hedef']:.0f} | "
          f"22-24 +H %{r['win_a']:4.1f} -200 %{r['lose_a']:4.1f} ort {r['ort_a']:+6.1f} | 25-26 +H %{r['win_b']:4.1f} ort {r['ort_b']:+6.1f} | "
          f"Ara {r['dec']:+5.0f} ({r['decw']}/8) | {r['islem']:4.1f} islem %{r['isabet']:4.1f} kazanc | net {r['net']:+8,.0f}", flush=True)

if __name__ == '__main__' and not os.environ.get('EK'):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_10_sonuc.csv')
    rows = []
    for sp in (0.0001, 0.0002):
        for mode in ('hemen', 'sinyal'):
            for T in (20.0, 40.0):
                for k in (1, 2, 3):
                    for p in (0.0005, 0.001, 0.002):
                        rows.append(run(T, k, p, sp, mode, 20)); show(rows[-1])
        pd.DataFrame(rows).to_csv(out, index=False)
    df = pd.DataFrame(rows)
    b = df[df.spread == 0.0001].sort_values('ort_a', ascending=False).iloc[0]
    print('SECILEN', dict(b))
    for mode in ('rastgele',):
        show(run(b['T'], int(b.risk / b['T']), b.stop / 100, 0.0001, mode, 20))
    for cap in (10,):
        show(run(b['T'], int(b.risk / b['T']), b.stop / 100, 0.0001, b.giris, cap))
    if b['T'] == 40.0:
        show(run(40.0, int(b.risk / 40), b.stop / 100, 0.0001, b.giris, 20, target=400.0))
    pd.DataFrame(rows).to_csv(out, index=False)

# Gunde ~10+ islem isteyen icin: 'hemen' girisli ayarlardan 2022-2024 ortalamasi en iyi olan (+ T=40 secenegi)
if __name__ == '__main__' and os.environ.get('EK'):
    for T, k in ((20.0, 1), (40.0, 1)):
        for mode, cap, tg in (('hemen', 20, 200.0), ('rastgele_h', 20, 200.0), ('hemen', 10, 200.0), ('hemen', 20, 400.0)):
            show(run(T, k, 0.002, 0.0001, mode, cap, tg))
