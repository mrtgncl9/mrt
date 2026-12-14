"""Istek (14 Aralik 2026): "0.03 lot ayni anda 8 tane islem acmiyor" -> 8 islem AYNI ANDA (birden) acilsin.
Sepet: sepet bosken sinyal yonunde 8 x 0.03 lot (24 ons) birden acilir; acik islemlerin TOPLAM kari (spread dahil) +20 $
olunca hepsi kapanir, sonraki 1 dk mumda yeni sepet. 8 x 0.03 lotta spread ~8.8 $ -> +20 $ net icin ~1.2 $ lehte hareket.
Gun: kapanan + acik -L $ (60 / 100 / 150) ya da +300 $ olunca hepsi kapanir; 05:00-20:45 UTC (TR 08:00-23:45), hafta ici.
Yon yontemleri altin_yon.py ile ayni. SECIM 2022-24; TEST 2025-26; gorulmemis 1-10 Aralik 2026. Spread %0.01.
  python3 -I altin_8_birden.py                 -> hepsi (altin_8_birden.csv)
  python3 -I altin_8_birden.py secilen yon L"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_yon as Y

N8 = 8; MODE_HEPSI = 0


def run(sig, L, sp=Y.SP, nmax=N8):
    out = []
    for di in range(len(A.days)):
        j0, j1 = A.D0[di], A.D1[di]
        if j1 - j0 < 60: continue
        g, nb, nw, nt, nf = Y.sim_day(Y.o, Y.h, Y.l, Y.c, sig, j0, j1, Y.OZ, nmax, MODE_HEPSI, Y.BTP, 0, sp, L, Y.DAY_T)
        out.append((di, g, nb, nw, nt, nf))
    return np.array(out)


def race8(sig, L):
    r = Y.race(Y.o, Y.h, Y.l, sig, Y.IDX, Y.BTP / (Y.OZ * N8), L / (Y.OZ * N8), Y.SP, 600)
    f = lambda m: (r[m & (r >= 0)] == 1).mean() if (m & (r >= 0)).any() else np.nan
    return f(Y.PA), f(Y.PB)


if __name__ == '__main__' and len(sys.argv) == 1:
    S = Y.signals(); rows = []
    print('8 x 0.03 lot BIRDEN, sepet toplam +20 $ kapat. Yon yarisi: once +20 $ mi once -L mi (basabas L/(L+20))', flush=True)
    print(f'{"yon":>13} {"L":>4} | yaris 22-24 / 25-26 | sepet/gun | 2022-24 / 2025-26 $/gun | arti gun | -L gun | +300 | 1-10 Ara', flush=True)
    for name, sig in S.items():
        for L in (60.0, 100.0, 150.0):
            ra, rb = race8(sig, L)
            s = Y.summary(run(sig, L), L); s.update(yon=name, L=L, yaris_a=ra, yaris_b=rb); rows.append(s)
            print(f'{name:>13} {L:4.0f} | %{100 * ra:4.1f} / %{100 * rb:4.1f} | {s["sepet"]:9.1f} | {s["ort_a"]:+7.2f} / {s["ort_b"]:+7.2f} | '
                  f'%{100 * s["arti"]:4.1f} | %{100 * s["zarar_L"]:4.1f} | %{100 * s["hedef"]:4.1f} | {s["aralik"]:+6.0f} $', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_8_birden.csv'), index=False, float_format='%.4f')
    real = df[~df.yon.isin(['rastgele', 'hep_al'])]
    print(f'\n2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(8)[['yon', 'L', 'sepet', 'ort_a', 'ort_b', 'arti', 'zarar_L', 'hedef', 'aralik', 'yaris_a', 'yaris_b']].to_string(index=False))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    name, L = sys.argv[2], float(sys.argv[3])
    S = Y.signals(); R = run(S[name], L)
    di = R[:, 0].astype(int); g = R[:, 1]; nb = R[:, 2]; c = A.dec[di]
    print(f'SECILEN 8 x 0.03 lot birden, yon {name}, sepet +20 $, gun -{L:.0f} / +300 $')
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~c
        print(f'  {y}: ort gun {g[m].mean():+7.2f} $ | sepet/gun {nb[m].mean():5.1f} | arti gun %{100 * (g[m] > 0).mean():4.1f} | '
              f'-L gun %{100 * (g[m] <= -L + 0.5).mean():4.1f} | +300 gun %{100 * (g[m] >= 299).mean():4.1f}')
    q = np.percentile(g[~c], [5, 25, 50, 75, 95])
    print('  gun dagilimi %5/25/50/75/95: ' + ' / '.join(f'{x:+.0f}' for x in q) + f' | en kotu {g[~c].min():+.0f} $')
    for sp in (0.00006, 0.0002):
        s = Y.summary(run(S[name], L, sp=sp), L)
        print(f'  spread %{100 * sp:.3f}: {s["ort_a"]:+.2f} / {s["ort_b"]:+.2f} $/gun')
    print('  1-10 Aralik 2026: ' + ', '.join(f'{A.days[d].strftime("%d")} {x:+.0f}' for d, x in zip(di[c], g[c])) + f' | toplam {g[c].sum():+.0f} $')
    gg = g[~c]
    for E0 in (200.0, 500.0, 1000.0):
        fin = []; dead = 0
        for s0 in range(0, len(gg) - 22, 11):
            E = E0
            for x in gg[s0:s0 + 22]:
                E += x
                if E < L + 20: dead += 1; break
            fin.append(E)
        print(f'  22 islem gunu para cekmeden {E0:.0f} $: medyan {np.median(fin):.0f} $, {dead}/{len(fin)} baslangicta kasa gunluk zarari karsilayamaz')
