"""Istek (14 Aralik 2026): "0.03 lotla gidecek, actigi 10 islemin TOPLAM kari 20 dolara ulasinca kapanacak".
SEPET: her islem 0.03 lot (3 ons), en fazla 10 islem; acik islemlerin toplam kar/zarari (spread dahil) +20 $ olunca HEPSI kapanir,
sonra yeni sepet. Sepet zarari -S $ olunca da hepsi kapanir (S = 20 / 40 / 60 / 100; 0 = sepet stopu yok, sadece gunluk zarar).
Iki acilis sekli:
  hepsi    : sepet bosken sinyal yonunde 10 islemi birden acar (0.30 lot)
  kademeli : her yeni 1 dk mumda sinyal varsa 1 islem ekler (en fazla 10)
Gun: kapanan + acik -L $ (60 / 150) ya da +300 $ olunca hepsi kapanir, o gun biter; 05:00-20:45 UTC, hafta ici.
XAUUSD 1 dk 2022-01 .. 2026-12-10, spread %0.01 (10 x 0.03 lotta ~11 $ / sepet).
Sepet kari fiyatla dogrusal: mum icinde en dusuk / en yuksek fiyat uclarda; once stop (kotumser), sonra hedef.
SECIM 2022-24 ortalama gun; TEST 2025-26; gorulmemis 1-10 Aralik 2026.
  python3 -I altin_sepet.py                     -> tum ayarlar (altin_sepet.csv)
  python3 -I altin_sepet.py secilen mod sinyal S L"""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10_acik as Q

SP = 0.0001; OZ = 3.0; NMAX = 10; BTP = 20.0; DAY_T = 300.0


@njit(cache=True)
def sim_day(o, h, l, c, sig, j0, j1, oz, nmax, mode, btp, bsl, sp, L, target):
    ent = np.zeros(nmax); dr = np.zeros(nmax, np.int64); n = 0
    real = 0.0; nb = 0; nw = 0; ntr = 0
    for k in range(j0, j1):
        D = 0; S = 0.0; cost = 0.0
        for i in range(n):
            D += dr[i]; S += dr[i] * ent[i]; cost += oz * ent[i] * sp
        if n > 0:
            po = oz * (D * o[k] - S) - cost
            ph = oz * (D * h[k] - S) - cost; pl = oz * (D * l[k] - S) - cost
            pmin = min(ph, pl); pmax = max(ph, pl)
            res = 0
            if bsl > 0 and po <= -bsl: real += po; res = -1
            elif po >= btp: real += po; res = 1
            elif bsl > 0 and pmin <= -bsl: real -= bsl; res = -1
            elif pmax >= btp: real += btp; res = 1
            if res != 0:
                nb += 1; n = 0; D = 0; S = 0.0; cost = 0.0
                if res == 1: nw += 1
        fl = oz * (D * c[k] - S) - cost if n > 0 else 0.0
        if real + fl <= -L or real + fl >= target or k == j1 - 1:
            real += fl
            break
        if sig[k] != 0 and k + 1 < j1:
            e = o[k + 1]
            if mode == 0:
                if n == 0:
                    for i in range(nmax):
                        ent[i] = e; dr[i] = sig[k]
                    n = nmax; ntr += nmax
            elif n < nmax:
                ent[n] = e; dr[n] = sig[k]; n += 1; ntr += 1
    return real, nb, nw, ntr


def run(sig, mode, bsl, L, sp=SP):
    out = []
    for di in range(len(A.days)):
        j0, j1 = A.D0[di], A.D1[di]
        if j1 - j0 < 60: continue
        g, nb, nw, nt = sim_day(A.o1, A.h1, A.l1, A.c1, sig, j0, j1, OZ, NMAX, mode, BTP, bsl, sp, L, DAY_T)
        out.append((di, g, nb, nw, nt))
    return np.array(out)


def summary(R, L):
    di = R[:, 0].astype(int); g = R[:, 1]; nb = R[:, 2]; nw = R[:, 3]
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
    return dict(sepet=nb[~c].mean(), sepet_kazan=nw[~c].sum() / max(nb[~c].sum(), 1), ort_a=g[a].mean(), ort_b=g[b].mean(),
                arti=(g[~c] > 0).mean(), zarar_L=(g[~c] <= -L + 0.5).mean(), hedef=(g[~c] >= DAY_T - 1).mean(), aralik=g[c].sum())


def sigs():
    S = Q.signals(np.random.default_rng(5)); S['ters15'] = -S['mom15']
    return S


MODES = {'hepsi': 0, 'kademeli': 1}

if __name__ == '__main__' and len(sys.argv) == 1:
    S = sigs(); rows = []
    print(f'{"mod":>8} {"sinyal":>8} {"sepetS":>6} {"L":>4} | sepet/gun | sepet kazanan | 2022-24 / 2025-26 ort gun | arti gun | -L gun | 1-10 Ara', flush=True)
    for mname, mode in MODES.items():
        for name in ('ema', 'mom15', 'ters15', 'mom5', 'ters5', 'h1', 'mom_h1', 'rastgele'):
            for bsl in (20.0, 40.0, 60.0, 100.0, 0.0):
                for L in (60.0, 150.0):
                    if bsl >= L: continue
                    s = summary(run(S[name], mode, bsl, L), L); s.update(mod=mname, sinyal=name, sepet_stop=bsl, L=L); rows.append(s)
                    print(f'{mname:>8} {name:>8} {bsl:6.0f} {L:4.0f} | {s["sepet"]:9.1f} | %{100 * s["sepet_kazan"]:5.1f} | {s["ort_a"]:+7.2f} / {s["ort_b"]:+7.2f} $ | '
                          f'%{100 * s["arti"]:4.1f} | %{100 * s["zarar_L"]:4.1f} | {s["aralik"]:+6.0f} $', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_sepet.csv'), index=False, float_format='%.4f')
    real = df[df.sinyal != 'rastgele']
    print(f'\n2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(8).to_string(index=False))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    mname, name, bsl, L = sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
    S = sigs(); R = run(S[name], MODES[mname], bsl, L)
    di = R[:, 0].astype(int); g = R[:, 1]; nb = R[:, 2]; nw = R[:, 3]; c = A.dec[di]
    print(f'SECILEN {mname} {name} sepet stop {bsl:.0f} gun -{L:.0f} (0.03 lot x en fazla {NMAX}, sepet +{BTP:.0f} $)')
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~c
        print(f'  {y}: ort gun {g[m].mean():+7.2f} $ | sepet/gun {nb[m].mean():5.1f} (kazanan %{100 * nw[m].sum() / max(nb[m].sum(), 1):4.1f}) | '
              f'arti gun %{100 * (g[m] > 0).mean():4.1f} | -L gun %{100 * (g[m] <= -L + 0.5).mean():4.1f}')
    q = np.percentile(g[~c], [5, 25, 50, 75, 95])
    print('  gun dagilimi %5/25/50/75/95: ' + ' / '.join(f'{x:+.0f}' for x in q) + f' | en kotu {g[~c].min():+.0f} $')
    for sp in (0.00006, 0.0002):
        s = summary(run(S[name], MODES[mname], bsl, L, sp=sp), L)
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
