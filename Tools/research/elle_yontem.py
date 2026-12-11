"""Kullanicinin elle yaptigi: M1'de hizli dusus/yukselis gorunce o yone 0.8 lotla art arda 8 islem, karin yarisini alip cik.
1 saniyelik Binance BTCUSDT verisi (son 31 gun, 2026-11-10 .. 2026-12-10).
Tetik: son L saniyede fiyat >= D $ hareket. Giris tetikte; hareket her A $ daha surdukce ek giris (en fazla 8), her biri LOT.
Cikis: fiyat en iyi noktadan kazanilan hareketin yarisi kadar (en az R $) geri donunce hepsi kapanir, ya da H sn sonra.
Spread 6.4 $ (her giriste). Ayrica: hesap (124.82 $) islem icinde sifirlanir miydi? ve 'devam etme orani'."""
import sys, glob, zipfile, io
import numpy as np, pandas as pd
from numba import njit
SPREAD = 6.4
files = sorted(glob.glob(sys.argv[1]))
parts = []
for f in files:
    with zipfile.ZipFile(f) as z: raw = z.read(z.namelist()[0])
    parts.append(pd.read_csv(io.BytesIO(raw), header=None, usecols=[2, 3, 4]).values)
X = np.vstack(parts).astype(np.float64); h, l, c = X[:, 0], X[:, 1], X[:, 2]
print(f'{len(files)} gun, {len(c)} saniye, fiyat {c.min():.0f} - {c.max():.0f}')

@njit(cache=True)
def cont(h, l, c, L, D, Xd):
    """tetikten sonra fiyat ayni yonde +Xd mi gider, ters yonde -Xd mi once? (devam / donus sayisi)"""
    n = len(c); up = 0; dn = 0; i = L
    while i < n - 1:
        mv = c[i] - c[i - L]
        d = 1 if mv >= D else (-1 if mv <= -D else 0)
        if d == 0: i += 1; continue
        ep = c[i]; j = i + 1
        while j < n - 1:
            if d == 1 and h[j] >= ep + Xd: up += 1; break
            if d == 1 and l[j] <= ep - Xd: dn += 1; break
            if d == -1 and l[j] <= ep - Xd: up += 1; break
            if d == -1 and h[j] >= ep + Xd: dn += 1; break
            j += 1
        i = j + 1
    return up, dn

@njit(cache=True)
def manual(h, l, c, L, D, A, nmax, lot, R, H, eq0, cool):
    n = len(c); res = []; wipe = 0; i = L
    while i < n - 1:
        mv = c[i] - c[i - L]
        d = 1 if mv >= D else (-1 if mv <= -D else 0)
        if d == 0: i += 1; continue
        eps = np.zeros(nmax); k = 1; eps[0] = c[i]; best = c[i]; j = i + 1; out = 0.0; wiped = False
        while True:
            # en kotu an: hesap bitti mi
            worst = l[j] if d == 1 else h[j]
            fl = 0.0
            for q in range(k): fl += lot * (d * (worst - eps[q]) - SPREAD)
            if fl <= -eq0: out = -eq0; wiped = True; break
            px = c[j]
            if d * (px - best) > 0: best = px
            while k < nmax and d * (px - eps[k - 1]) >= A:     # hareket surdukce ekle
                eps[k] = px; k += 1
            gain = d * (best - eps[0])
            if d * (best - px) >= max(R, 0.5 * gain) or j - i >= H or j == n - 1:
                for q in range(k): out += lot * (d * (px - eps[q]) - SPREAD)
                break
            j += 1
        res.append(out); wipe += wiped
        i = j + 1 + cool                                      # bekleme: ayni hareketi tekrar sayma
    return np.array(res), wipe

print('\n1) Hizli hareketten sonra fiyat AYNI yonde mi devam ediyor? (X $ ileri mi, X $ geri mi once)')
for L, D in [(15, 20), (30, 30), (60, 40), (60, 80)]:
    row = []
    for Xd in [10, 20, 40]:
        u, dn = cont(h, l, c, L, D, float(Xd)); row.append(f'{Xd:2d}$: devam %{100*u/max(1,u+dn):.0f} ({u+dn})')
    print(f'  son {L:2d} sn {D:2d} $ hareket -> ' + ' | '.join(row))

print('\n2) Senin yontemin: 8 x 0.8 lot, karin yarisi (en az R $) geri gelince kapat, sonra 5 dk bekle (hesap 124.82 $)')
print(f'  {"tetik":>14} {"R":>4} | {"islem":>5} | {"gunde":>5} | {"karli %":>7} | {"31 gun toplam":>13} | {"ort.":>7} | hesap sifirlanan')
for L, D in [(30, 30), (60, 40), (60, 80), (60, 150)]:
    for R in [10.0, 20.0, 40.0]:
        r, w = manual(h, l, c, L, float(D), 5.0, 8, 0.8, R, 300, 124.82, 300)
        print(f'  {L:2d} sn {D:3d} $ hrk {R:4.0f} | {len(r):5d} | {len(r)/31:5.0f} | {100*(r > 0).mean():6.0f}% | {r.sum():+12.0f} $ | {r.mean():+6.1f} $ | {w} kez (%{100*w/max(1,len(r)):.0f})')

@njit(cache=True)
def account(h, l, c, L, D, A, nmax, lot, R, H, bal, cool, start):
    """ayni yontem, TEK hesap: bakiye islemden isleme tasinir; bakiye biterse dur. Donus: (son bakiye, bitis saniyesi, islem)"""
    n = len(c); i = max(L, start); ntr = 0
    while i < n - 1:
        mv = c[i] - c[i - L]
        d = 1 if mv >= D else (-1 if mv <= -D else 0)
        if d == 0: i += 1; continue
        eps = np.zeros(nmax); k = 1; eps[0] = c[i]; best = c[i]; j = i + 1; out = 0.0
        while True:
            worst = l[j] if d == 1 else h[j]
            fl = 0.0
            for q in range(k): fl += lot * (d * (worst - eps[q]) - SPREAD)
            if fl <= -bal: out = -bal; break
            px = c[j]
            if d * (px - best) > 0: best = px
            while k < nmax and d * (px - eps[k - 1]) >= A:
                eps[k] = px; k += 1
            gain = d * (best - eps[0])
            if d * (best - px) >= max(R, 0.5 * gain) or j - i >= H or j == n - 1:
                for q in range(k): out += lot * (d * (px - eps[q]) - SPREAD)
                break
            j += 1
        bal += out; ntr += 1
        if bal <= 1.0: return 0.0, j, ntr
        i = j + 1 + cool
    return bal, n - 1, ntr

print('\n3) TEK HESAP, 124.82 $ ile her gun yeniden baslasa: hesap ne kadar dayanir? (31 baslangic gunu)')
for L, D, R in [(60, 150, 10.0), (60, 150, 20.0), (60, 80, 10.0), (30, 30, 10.0)]:
    lives = []; ends = []
    for day in range(31):
        b, t, ntr = account(h, l, c, L, float(D), 5.0, 8, 0.8, R, 300, 124.82, 300, day * 86400)
        lives.append((t - day * 86400) / 3600.0); ends.append(b)
    ends = np.array(ends); lives = np.array(lives)
    print(f'  son {L} sn {D} $ hareket, R {R:.0f} $: hesap biten baslangic {int((ends <= 0).sum())}/31, '
          f'dayanma suresi medyan {np.median(lives):.1f} saat, kazancla bitiren {int((ends > 124.82).sum())}/31')
