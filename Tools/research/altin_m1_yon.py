"""Istek (14 Aralik 2026): "M1'de calisiliyor yani bize dakikalik analizle yurumeli".
Yon SADECE 1 dk mumlardan (M1) bulunur; surum 42 sepeti: sepet bosken 8 x 0.03 lot AYNI ANDA, 8 islemin toplam kari +20 $
olunca hepsi kapanir; gun -60 / +300 $; 05:00-20:45 UTC (TR 08:00-23:45), hafta ici, spread %0.01.
M1 yon yontemleri (hepsi mum KAPANISINDA bilinenle, giris sonraki mumun acilisi):
  son5 / son15 / son30 / son60 : son N dakikanin yonu
  ema20_50 / ema50_200         : M1 EMA kesisimi yonu
  ema100_fiyat                 : fiyat M1 EMA100'un ustunde al, altinda sat
  egim30 / egim60              : son 30 / 60 dakikanin dogrusal egimi (regresyon)
  supertrend                   : M1 Supertrend (ATR 10, x3)
  kirilim20                    : son 20 dakikanin en yuksegini kiran kapanis al, en dusugunu kiran sat (son kirilim)
  kanal60                      : son 60 dakikanin araliginin ustu yarisinda al, alt yarisinda sat
  uyum_5_60                    : son 5 dk ve son 60 dk ayni yondeyse
  uyum4                        : son 5, 15, 30, 60 dk hepsi ayni yondeyse
  trend_geri                   : M1 EMA100 trendinde, son 3 dk geri cekilmisse trend yonunde
  oylama_k                     : 8 M1 gosterge (son 5/15/30/60, EMA20/50, EMA50/200, egim30, supertrend) oy farki >= k
  rastgele                     : kontrol
SECIM 2022-24; TEST 2025-26; gorulmemis 1-10 Aralik 2026.
  python3 -I altin_m1_yon.py                 -> hepsi (altin_m1_yon.csv)
  python3 -I altin_m1_yon.py secilen yon"""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_yon as Y
import altin_8_birden as E

L_DAY = 60.0
c_s = A.M.c; o, h, l, c = A.o1, A.h1, A.l1, A.c1


def sgn(x):
    return np.nan_to_num(np.sign(x)).astype(np.int64)


@njit(cache=True)
def supertrend(h, l, c, n, m):
    N = len(c); out = np.zeros(N, np.int64)
    atr = 0.0; up = 0.0; dn = 0.0; d = 1
    for k in range(N):
        tr = h[k] - l[k]
        if k > 0: tr = max(tr, abs(h[k] - c[k - 1]), abs(l[k] - c[k - 1]))
        atr = tr if k == 0 else atr + (tr - atr) / n
        mid = 0.5 * (h[k] + l[k]); bu = mid + m * atr; bl = mid - m * atr
        if k == 0: up = bu; dn = bl
        else:
            up = bu if (bu < up or c[k - 1] > up) else up
            dn = bl if (bl > dn or c[k - 1] < dn) else dn
        if d == 1 and c[k] < dn: d = -1
        elif d == -1 and c[k] > up: d = 1
        out[k] = d if k >= n else 0
    return out


@njit(cache=True)
def breakout(h, l, c, n):
    N = len(c); out = np.zeros(N, np.int64); st = 0
    for k in range(n, N):
        hh = h[k - n]; ll = l[k - n]
        for j in range(k - n + 1, k):
            if h[j] > hh: hh = h[j]
            if l[j] < ll: ll = l[j]
        if c[k] > hh: st = 1
        elif c[k] < ll: st = -1
        out[k] = st
    return out


def slope(n):
    w = np.arange(n) - (n - 1) / 2.0
    s = np.convolve(c, w[::-1], mode='full')[:len(c)]      # s[k] = sum_i w_i * c[k-n+1+i]
    s[:n - 1] = 0.0
    return sgn(s)


def signals():
    S = {}
    for k in (5, 15, 30, 60):
        S[f'son{k}'] = sgn(c_s - c_s.shift(k))
    e = {k: c_s.ewm(span=k, adjust=False).mean() for k in (20, 50, 100, 200)}
    S['ema20_50'] = sgn(e[20] - e[50]); S['ema50_200'] = sgn(e[50] - e[200]); S['ema100_fiyat'] = sgn(c_s - e[100])
    S['egim30'] = slope(30); S['egim60'] = slope(60)
    S['supertrend'] = supertrend(h, l, c, 10, 3.0)
    S['kirilim20'] = breakout(h, l, c, 20)
    hh = A.M.h.rolling(60).max(); ll = A.M.l.rolling(60).min()
    S['kanal60'] = sgn(c_s - (hh + ll) / 2)
    S['uyum_5_60'] = np.where(S['son5'] == S['son60'], S['son5'], 0).astype(np.int64)
    S['uyum4'] = np.where((S['son5'] == S['son15']) & (S['son15'] == S['son30']) & (S['son30'] == S['son60']), S['son5'], 0).astype(np.int64)
    tr = np.where(sgn(e[100] - e[100].shift(10)) == S['ema100_fiyat'], S['ema100_fiyat'], 0)
    m3 = sgn(c_s - c_s.shift(3))
    S['trend_geri'] = np.where((tr != 0) & (m3 == -tr), tr, 0).astype(np.int64)
    V = sum(S[k] for k in ('son5', 'son15', 'son30', 'son60', 'ema20_50', 'ema50_200', 'egim30', 'supertrend'))
    for th in (4, 6, 8):
        S[f'oylama_{th}'] = np.where(V >= th, 1, np.where(V <= -th, -1, 0)).astype(np.int64)
    S['rastgele'] = np.where(np.random.default_rng(5).random(len(c)) < 0.5, 1, -1).astype(np.int64)
    return S


if __name__ == '__main__' and len(sys.argv) == 1:
    S = signals(); rows = []
    print('SADECE M1 YON, 8 x 0.03 lot AYNI ANDA, sepet toplam +20 $, gun -60 / +300 $', flush=True)
    print('yaris = 8 islem birden acilsa once +20 $ mi once -60 $ mi (basabas %75); +-1.5$ = simetrik yon dogrulugu (rastgele ~%50)', flush=True)
    print(f'{"yon":>13} | aktif | yaris 22-24/25-26 | +-1.5$ 22-24/25-26 | sepet/gun | 2022-24 / 2024-2y / 2025-26 $/gun | arti | -60 | +300 | 1-10 Ara', flush=True)
    for name, sig in S.items():
        ra, rb = E.race8(sig, L_DAY); rl = Y.race_line(sig)
        s = Y.summary(E.run(sig, L_DAY), L_DAY); s.update(yon=name, yaris_a=ra, yaris_b=rb, yon15_a=rl['yon15_a'], yon15_b=rl['yon15_b'], aktif=rl['aktif']); rows.append(s)
        print(f'{name:>13} | %{100 * rl["aktif"]:3.0f} | %{100 * ra:4.1f} / %{100 * rb:4.1f} | %{100 * rl["yon15_a"]:4.1f} / %{100 * rl["yon15_b"]:4.1f} | {s["sepet"]:9.1f} | '
              f'{s["ort_a"]:+7.2f} / {s["ort_va"]:+7.2f} / {s["ort_b"]:+7.2f} | %{100 * s["arti"]:3.0f} | %{100 * s["zarar_L"]:3.0f} | %{100 * s["hedef"]:3.0f} | {s["aralik"]:+5.0f} $', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_m1_yon.csv'), index=False, float_format='%.4f')
    real = df[df.yon != 'rastgele']
    print(f'\n2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(8)[['yon', 'sepet', 'ort_a', 'ort_va', 'ort_b', 'arti', 'zarar_L', 'hedef', 'aralik', 'yaris_a', 'yaris_b']].to_string(index=False))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    name = sys.argv[2]; L = L_DAY
    S = signals(); R = E.run(S[name], L)
    di = R[:, 0].astype(int); g = R[:, 1]; nb = R[:, 2]; cc = A.dec[di]
    print(f'SECILEN M1 yon {name}, 8 x 0.03 lot birden, sepet +20 $, gun -{L:.0f} / +300 $')
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~cc
        print(f'  {y}: ort gun {g[m].mean():+7.2f} $ | sepet/gun {nb[m].mean():5.1f} | arti gun %{100 * (g[m] > 0).mean():4.1f} | '
              f'-L gun %{100 * (g[m] <= -L + 0.5).mean():4.1f} | +300 gun %{100 * (g[m] >= 299).mean():4.1f}')
    q = np.percentile(g[~cc], [5, 25, 50, 75, 95])
    print('  gun dagilimi %5/25/50/75/95: ' + ' / '.join(f'{x:+.0f}' for x in q) + f' | en kotu {g[~cc].min():+.0f} $')
    for sp in (0.00006, 0.0002):
        s = Y.summary(E.run(S[name], L, sp=sp), L)
        print(f'  spread %{100 * sp:.3f}: {s["ort_a"]:+.2f} / {s["ort_b"]:+.2f} $/gun')
    print('  1-10 Aralik 2026: ' + ', '.join(f'{A.days[d].strftime("%d")} {x:+.0f}' for d, x in zip(di[cc], g[cc])) + f' | toplam {g[cc].sum():+.0f} $')
    gg = g[~cc]
    for E0 in (200.0, 500.0, 1000.0):
        fin = []; dead = 0
        for s0 in range(0, len(gg) - 22, 11):
            Eq = E0
            for x in gg[s0:s0 + 22]:
                Eq += x
                if Eq < L + 20: dead += 1; break
            fin.append(Eq)
        print(f'  22 islem gunu para cekmeden {E0:.0f} $: medyan {np.median(fin):.0f} $, {dead}/{len(fin)} baslangicta kasa gunluk zarari karsilayamaz')
