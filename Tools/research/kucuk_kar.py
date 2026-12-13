"""Istek (13 Aralik 2026): "Tek islemden de o kari alamayiz ... kucuk karla devam edecegiz".
BTC, gun icinde tekrar eden kucuk kar: ilk giris surum 33 ile ayni (sabah M15 sinyali ya da sunucu 08:00'de H1 trend),
sonra her islem kapaninca hemen yeni islem. Yon: 'sabit' = sabahki yon butun gun; 'trend' = her giriste H1 EMA50 trendi.
Islem basina: hedef T $ net (spread dahil), risk R $ (stop %p uzakta, lot buna gore; en az 0.01, 0.01 adim).
Gun: +300 $ olunca ya da -L $ olunca durur; en gec 20:45 sunucu (TR 23:45). 200 $ hesap, spread %0.0136, hafta sonu dahil.
SECIM 2022-24 ortalama gun; TEST 2025-26; gorulmemis 1-10 Aralik 2026."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
import yon_testi as Y
from altin_kisa import walk2

SP = 0.000136; DAY_T = 300.0


def day(di, T, R, p, L, mode):
    j, pos0 = Y.s32_entry(di)
    if j is None: return None
    jend = A.D1[di]; g = 0.0; n = 0
    while j < jend - 1 and -L < g < DAY_T:
        if mode == 'sabit': pos = pos0
        else:
            kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = int(A.tr15[kk]) or pos0
        ep = A.o1[j]; d = p * ep
        r = min(R, L + g)                                  # gunluk zarar siniri asilmasin
        oz = np.floor(r / (d + ep * SP) / 0.01 + 1e-9) * 0.01
        if oz < 0.01: break
        need = min(T, DAY_T - g)
        tpd = (need + oz * ep * SP) / oz
        xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
        g += oz * pos * (xp - ep) - oz * ep * SP; n += 1
        j = kx + 1
    return g, n


def run(T, R, p, L, mode):
    out = []
    for di in range(len(A.days)):
        if A.D1[di] - A.D0[di] < 60: continue
        x = day(di, T, R, p, L, mode)
        if x is not None: out.append((di, *x))
    return np.array(out)


if __name__ == '__main__' and len(sys.argv) == 1:
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    rows = []
    print(f'{"mod":>5} {"T":>3} {"R":>3} {"stop%":>5} {"L":>4} | islem/gun | 2022-24: ort / +300% / -L% | 2025-26: ort / +300% / -L% | 1-10 Ara', flush=True)
    for mode in ('sabit', 'trend'):
        for T in (10.0, 20.0, 30.0, 50.0):
            for k in (1, 2, 3):
                for p in (0.001, 0.002, 0.003, 0.005):
                    for L in (50.0, 100.0):
                        Rr = run(T, k * T, p, L, mode)
                        di = Rr[:, 0].astype(int); g = Rr[:, 1]; n = Rr[:, 2]
                        a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
                        row = (mode, T, k * T, p, L, n[~c].mean(), g[a].mean(), (g[a] >= DAY_T - 1).mean(), (g[a] <= -L + 1).mean(),
                               g[b].mean(), (g[b] >= DAY_T - 1).mean(), (g[b] <= -L + 1).mean(), g[c].sum())
                        rows.append(row)
                        print(f'{mode:>5} {T:3.0f} {k * T:3.0f} {p * 100:5.2f} {L:4.0f} | {row[5]:9.1f} | {row[6]:+6.1f} $ / %{100 * row[7]:4.1f} / %{100 * row[8]:4.1f} | '
                              f'{row[9]:+6.1f} $ / %{100 * row[10]:4.1f} / %{100 * row[11]:4.1f} | {row[12]:+5.0f} $', flush=True)
    df = pd.DataFrame(rows, columns=['mod', 'T', 'R', 'stop', 'L', 'islem', 'ort_a', 'h_a', 'z_a', 'ort_b', 'h_b', 'z_b', 'aralik'])
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kucuk_kar.csv'), index=False, float_format='%.4f')
    print(f'\npozitif (2022-24): {(df.ort_a > 0).sum()}/{len(df)} | pozitif (iki donem): {((df.ort_a > 0) & (df.ort_b > 0)).sum()}')
    best = df.sort_values('ort_a', ascending=False).head(5)
    print('SECIM (2022-24 en iyi 5):'); print(best.to_string(index=False))

# Iki donemde de arti 3 ayar arasinda: 2022-24'un en iyisi (T 30, R 30, L 100) ve 200 $ hesapta en az biten (T 10, R 10, L 50 = surum 34)
# yillar, Aralik gun gun, 30 gun para cekmeden hesap (200 $ / 140 $)
def secilen(T, R, p, L, mode):
    print(f'--- {mode} T {T:.0f} R {R:.0f} stop %{p * 100:.2f} L {L:.0f} ---')
    Rr = run(T, R, p, L, mode); di = Rr[:, 0].astype(int); g = Rr[:, 1]; n = Rr[:, 2]
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~A.dec[di]
        print(f'{y}: ort gun {g[m].mean():+6.2f} $, arti gun %{100 * (g[m] > 0).mean():4.1f}, -L gun %{100 * (g[m] <= -L + 1).mean():4.1f}, '
              f'+300 gun %{100 * (g[m] >= DAY_T - 1).mean():4.1f}, islem/gun {n[m].mean():4.1f}', flush=True)
    c = A.dec[di]
    print('1-10 Aralik 2026:', ' '.join(f'{A.days[d].day}:{x:+.0f}' for d, x in zip(di[c], g[c])), f'| toplam {g[c].sum():+.0f} $')
    nd = len(A.days)
    for E0 in (200.0, 140.0):
        ends = []
        for s in range(0, nd - 30, 30):
            if A.dec[s:s + 30].any(): continue
            E = E0
            for d_ in range(s, s + 30):
                if A.D1[d_] - A.D0[d_] < 60: continue
                Le = min(L, E - 3.0)
                if Le < R / 3: break
                x = day(d_, T, R, p, Le, mode)
                if x is not None: E += x[0]
            ends.append(E)
        e = np.array(ends)
        print(f'{E0:.0f} $ ile 30 gun (para cekme yok, {len(e)} baslangic): son medyan {np.median(e):.0f} $, ortalama {e.mean():.0f} $, '
              f'baslangicin ustunde {int((e > E0).sum())}, hesap bitti {int((e < R / 3 + 3).sum())}', flush=True)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    secilen(30.0, 30.0, 0.005, 100.0, 'trend')
    secilen(10.0, 10.0, 0.005, 50.0, 'trend')
