"""Istek (14 Aralik 2026): "Altin acik bugun, altinda bol islemli saglam kazanc veren bot".
XAUUSD 1 dk, gunde cok islem, tek pozisyon, her islem kapaninca yenisi. 200 $ hesap, gun 05:00-20:45 UTC (TR 08:00-23:45),
hafta ici. Lot ons cinsinden: 0.01 lot = 1 ons, en az 1 ons, 1 ons adim (risk / stop'a gore asagi yuvarlanir).
Aileler:
 trend      : her islem H1 EMA50 trend yonunde (surum 35 mantigi), hemen.
 ters       : trend'in tersi.
 bant       : M15 Bollinger(N, k) disinda kapanis -> ortaya donus yonunde (asagida al, yukarida sat), sonraki mum acilisinda.
 bant_trend : ayni sinyal, kirilim yonunde.
Her islem: hedef T $ net (spread dahil), stop fiyatin %p'si, risk R $. Gun -L $ olunca durur (+300 olunca da).
SECIM 2022-24 ortalama gun (spread %0.01), TEST 2025-26, gorulmemis 1-10 Aralik 2026. Veri: BTC1M = altin 1 dk pkl."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
from altin_kisa import walk2

BB = {}


def bands(N, k):
    if (N, k) not in BB:
        s = pd.Series(A.c15); m = s.rolling(N).mean().values; sd = s.rolling(N).std().values
        sig = np.where(A.c15 < m - k * sd, 1, np.where(A.c15 > m + k * sd, -1, 0))   # 1 = asagida (al), -1 = yukarida (sat)
        BB[(N, k)] = sig.astype(np.int64)
    return BB[(N, k)]


def trade(j, jend, pos, T, R, p, L, g, sp):
    ep = A.o1[j]; d = p * ep; r = min(R, L + g)
    oz = np.floor(r / (d + ep * sp) + 1e-9)
    if oz < 1: oz = 1.0
    if oz * (d + ep * sp) > L + g + 1e-9: return None
    need = min(T, 300.0 - g); tpd = (need + oz * ep * sp) / oz
    xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
    return oz * pos * (xp - ep) - oz * ep * sp, kx


def day(di, fam, T, R, p, L, sp, N=20, k=2.0, rng=None):
    j, jend = A.D0[di], A.D1[di]
    if jend - j < 60: return None
    g = 0.0; n = 0
    if fam in ('trend', 'ters', 'rastgele'):
        while j < jend - 1 and -L < g < 300.0:
            kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = int(A.tr15[kk]) or 1
            if fam == 'ters': pos = -pos
            if fam == 'rastgele': pos = 1 if rng.random() < 0.5 else -1
            x = trade(j, jend, pos, T, R, p, L, g, sp)
            if x is None: break
            g += x[0]; n += 1; j = x[1] + 1
        return g, n
    sig = bands(N, k)
    kb = A.K0[di]
    while kb < len(A.i15) - 1 and -L < g < 300.0:
        tclose = A.i15[kb] + int(15 * 60e9)
        if tclose >= A.t1[jend - 1]: break
        s = sig[kb]
        if s != 0:
            j = np.searchsorted(A.t1, tclose)
            if j >= jend - 1: break
            pos = s if fam == 'bant' else -s
            x = trade(j, jend, pos, T, R, p, L, g, sp)
            if x is None: break
            g += x[0]; n += 1
            kb = max(kb + 1, np.searchsorted(A.i15, A.t1[x[1]], 'right'))   # cikistan sonra kapanan ilk mum
            continue
        kb += 1
    return g, n


def run(fam, T, R, p, L, sp, N=20, k=2.0, seed=0):
    rng = np.random.default_rng(seed); out = []
    for di in range(len(A.days)):
        x = day(di, fam, T, R, p, L, sp, N, k, rng)
        if x is not None: out.append((di, *x))
    return np.array(out)


def summary(Rr):
    di = Rr[:, 0].astype(int); g = Rr[:, 1]; n = Rr[:, 2]
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
    return n[~c].mean(), g[a].mean(), g[b].mean(), (g[~c] > 0).mean(), g[c].sum(), g, di


if __name__ == '__main__' and len(sys.argv) == 1:
    SP = 0.0001
    rows = []
    print(f'{"aile":>10} {"N":>3} {"k":>4} {"T":>3} {"R":>3} {"stop%":>5} {"L":>3} | islem/gun | 2022-24 / 2025-26 ort gun | arti gun | 1-10 Ara', flush=True)
    def show(fam, T, R, p, L, N=0, k=0.0):
        Rr = run(fam, T, R, p, L, SP, N or 20, k or 2.0); s = summary(Rr)
        rows.append((fam, N, k, T, R, p, L, s[0], s[1], s[2], s[3], s[4]))
        print(f'{fam:>10} {N:3d} {k:4.1f} {T:3.0f} {R:3.0f} {p * 100:5.2f} {L:3.0f} | {s[0]:9.1f} | {s[1]:+6.2f} / {s[2]:+6.2f} $ | %{100 * s[3]:4.1f} | {s[4]:+5.0f} $', flush=True)
    for fam in ('trend', 'ters'):
        for p in (0.001, 0.002, 0.003, 0.005):
            for T in (10.0, 20.0, 40.0):
                for L in (30.0, 60.0):
                    show(fam, T, T, p, L)
    for fam in ('bant', 'bant_trend'):
        for N, k in ((20, 2.0), (20, 2.5), (50, 2.0), (50, 2.5)):
            for p in (0.002, 0.003, 0.005):
                for T, R in ((10.0, 10.0), (10.0, 20.0), (20.0, 20.0)):
                    show(fam, T, R, p, 60.0, N, k)
    df = pd.DataFrame(rows, columns=['aile', 'N', 'k', 'T', 'R', 'stop', 'L', 'islem', 'ort_a', 'ort_b', 'arti', 'aralik'])
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_bol.csv'), index=False, float_format='%.4f')
    print(f'\n2022-24 arti: {(df.ort_a > 0).sum()}/{len(df)} | iki donem arti: {((df.ort_a > 0) & (df.ort_b > 0)).sum()}')
    print(df.sort_values('ort_a', ascending=False).head(8).to_string(index=False))
    b = df.sort_values('ort_a', ascending=False).iloc[0]
    print('\nrastgele yon (ayni ayar, trend ailesi icin kontrol):')
    for fam in ('trend', 'rastgele'):
        s = summary(run(fam, b['T'], b['R'], b['stop'], b['L'], SP)); print(f'  {fam}: {s[0]:.1f} islem, {s[1]:+.2f} / {s[2]:+.2f} $')


# Iki donemde de arti, en cok islem acan ayar (surum 36): trend, +20 / 20 $, stop %0.5, gunluk -60 $
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'secilen':
    T, R, p, L = 20.0, 20.0, 0.005, 60.0
    for sp in (0.00006, 0.0001, 0.0002):
        s = summary(run('trend', T, R, p, L, sp))
        print(f'spread %{sp * 100:.3f}: {s[0]:.1f} islem/gun, ort gun {s[1]:+.2f} / {s[2]:+.2f} $, arti gun %{100 * s[3]:.1f}, 1-10 Ara {s[4]:+.0f} $', flush=True)
    Rr = run('trend', T, R, p, L, 0.0001); di = Rr[:, 0].astype(int); g = Rr[:, 1]
    for y in range(2022, 2027):
        m = (A.yrs[di] == y) & ~A.dec[di]
        print(f'{y}: ort gun {g[m].mean():+6.2f} $, arti gun %{100 * (g[m] > 0).mean():4.1f}, -60 gun %{100 * (g[m] <= -L + 1).mean():4.1f}', flush=True)
    c = A.dec[di]; print('1-10 Aralik 2026:', ' '.join(f'{A.days[d].day}:{x:+.0f}' for d, x in zip(di[c], g[c])))
    nd = len(A.days)
    for E0 in (200.0, 500.0):
        ends = []
        for s0 in range(0, nd - 22, 22):
            if A.dec[s0:s0 + 22].any(): continue
            E = E0
            for d_ in range(s0, s0 + 22):
                Le = min(L, E - 3.0)
                if Le < 19: break
                x = day(d_, 'trend', T, R, p, Le, 0.0001)
                if x is not None: E += x[0]
            ends.append(E)
        e = np.array(ends)
        print(f'{E0:.0f} $ ile 22 islem gunu (1 ay, para cekme yok, {len(e)} baslangic): son medyan {np.median(e):.0f} $, '
              f'baslangicin ustunde {int((e > E0).sum())}, hesap bitti (islem acamaz) {int((e < 22).sum())}', flush=True)
