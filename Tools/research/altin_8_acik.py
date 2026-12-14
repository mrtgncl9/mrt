"""Istek (14 Aralik 2026): "0.03 lot ayni anda 8 islem acacak, kar hedefi ona gore 20 dolar olmali".
altin_10_acik.py ile ayni simulasyon (XAUUSD 1 dk, hafta ici 05:00-20:45 UTC, spread %0.01), farki:
en fazla 8 acik pozisyon, her pozisyon TP +20 $ net (0.03 lotta ~6.7 $ fiyat). Stop = TP x m.
Gun (gerceklesen + acik) -L $ ya da +300 $ olunca hepsi kapanir.
Mikro sinyaller: son 5 / 15 dk yonu ve tersi, 1 dk EMA20/50, 5 dk + H1 trend, H1 trend, rastgele.
SECIM 2022-24 ortalama gun; TEST 2025-26; gorulmemis 1-10 Aralik 2026.
  python3 -I altin_8_acik.py            -> tum ayarlar (altin_8_acik.csv)
  python3 -I altin_8_acik.py secilen ad stop L"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10_acik as Q
Q.TP_USD = 20.0
NMAX = 8


def sigs():
    S = Q.signals(np.random.default_rng(5))
    c = A.M.c
    S['ters15'] = -S['mom15']
    return S


if __name__ == '__main__' and len(sys.argv) == 1:
    S = sigs(); rows = []
    print(f'{"sinyal":>9} {"stop":>4} {"L":>4} | islem/gun | 2022-24 / 2025-26 ort gun | arti gun | -L gun | +300 gun | 1-10 Ara', flush=True)
    for name in ('mom5', 'ters5', 'mom15', 'ters15', 'ema', 'mom_h1', 'h1', 'rastgele'):
        for slm in (0.5, 1.0, 2.0):
            for L in (60.0, 100.0, 150.0):
                s = Q.summary(Q.run(S[name], slm, L, nmax=NMAX), L); s.update(sinyal=name, stop=slm, L=L); rows.append(s)
                print(f'{name:>9} {slm:4.1f} {L:4.0f} | {s["islem"]:9.1f} | {s["ort_a"]:+7.2f} / {s["ort_b"]:+7.2f} $ | %{100 * s["arti"]:4.1f} | '
                      f'%{100 * s["zarar_L"]:4.1f} | %{100 * s["hedef"]:4.1f} | {s["aralik"]:+6.0f} $', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_8_acik.csv'), index=False, float_format='%.4f')
    real = df[df.sinyal != 'rastgele']
    print(f'\n2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(6).to_string(index=False))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    name, slm, L = sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
    S = sigs()
    R = Q.run(S[name], slm, L, nmax=NMAX); di = R[:, 0].astype(int); g = R[:, 1]; n = R[:, 2]; c = A.dec[di]
    print(f'SECILEN {name} stop x{slm} L {L:.0f} (0.03 lot, en fazla {NMAX}, TP +{Q.TP_USD:.0f} $)')
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~c
        print(f'  {y}: ort gun {g[m].mean():+7.2f} $ | islem/gun {n[m].mean():5.1f} | arti gun %{100 * (g[m] > 0).mean():4.1f} | '
              f'-L gun %{100 * (g[m] <= -L + 0.5).mean():4.1f} | +300 gun %{100 * (g[m] >= 299).mean():4.1f}')
    q = np.percentile(g[~c], [5, 25, 50, 75, 95])
    print('  gun dagilimi %5/25/50/75/95: ' + ' / '.join(f'{x:+.0f}' for x in q) + f' | en kotu {g[~c].min():+.0f} $')
    for sp in (0.00006, 0.0002):
        s = Q.summary(Q.run(S[name], slm, L, sp=sp, nmax=NMAX), L)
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
