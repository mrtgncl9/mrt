"""Istek (14 Aralik 2026): "0.03 ayni anda 10 islem acacak, goldda kar hedefi 30 dolar olacak, altinda hizli hizli mikro analiz
yapip girecek, alacak cikacak".
XAUUSD 1 dk. Sabit 0.03 lot (3 ons), ayni anda en fazla 10 pozisyon, her pozisyon TP +30 $ net (spread dahil; ~10 $ fiyat),
stop = TP x m (fiyat). Her 1 dk mum kapanisinda bos yer varsa ve mikro sinyal varsa bir pozisyon daha acar (sonraki mum acilisi).
Gunluk varlik stopu: gunun gerceklesen + acik kar/zarari -L $ olunca hepsini kapatir, o gun biter (+300 $ olunca da).
Gun 05:00-20:45 UTC (TR 08:00-23:45), hafta ici, 20:45'te hepsi kapanir. Spread %0.01.
Mikro sinyaller (1 dk mumlardan, mum kapanisinda):
 mom5   : son 5 dk yon             | ters5 : son 5 dk tersi
 mom15  : son 15 dk yon            | ema   : 1 dk EMA20 > EMA50 ise al, < ise sat
 mom_h1 : son 5 dk yon H1 trendle ayniysa (degilse sinyal yok)
 h1     : H1 EMA50 trend yonu (surum 36)    | rastgele : kontrol
SECIM 2022-24 ortalama gun; TEST 2025-26; gorulmemis 1-10 Aralik 2026."""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A

SP = 0.0001; LOT_OZ = 3.0; TP_USD = 30.0; NMAX = 10


@njit(cache=True)
def sim_day(o, h, l, c, sig, j0, j1, oz, tp_usd, slm, sp, L, target, nmax):
    act = np.zeros(nmax, np.bool_); ent = np.zeros(nmax); dr = np.zeros(nmax, np.int64)
    slp = np.zeros(nmax); tpp = np.zeros(nmax)
    real = 0.0; ntr = 0; stopped = False
    for k in range(j0, j1):
        # 1) bu mumda cikislar (stop once: kotumser)
        for i in range(nmax):
            if not act[i] or k == 0: continue
            if dr[i] == 1:
                if l[k] <= slp[i]: real += oz * (min(o[k], slp[i]) - ent[i]) - oz * ent[i] * sp; act[i] = False
                elif h[k] >= tpp[i]: real += oz * (max(o[k], tpp[i]) - ent[i]) - oz * ent[i] * sp; act[i] = False
            else:
                if h[k] >= slp[i]: real += oz * (ent[i] - max(o[k], slp[i])) - oz * ent[i] * sp; act[i] = False
                elif l[k] <= tpp[i]: real += oz * (ent[i] - min(o[k], tpp[i])) - oz * ent[i] * sp; act[i] = False
        # 2) varlik stopu / hedef (mum kapanisinda)
        fl = 0.0
        for i in range(nmax):
            if act[i]: fl += oz * dr[i] * (c[k] - ent[i]) - oz * ent[i] * sp
        if real + fl <= -L or real + fl >= target or k == j1 - 1:
            real += fl
            for i in range(nmax): act[i] = False
            stopped = True
            break
        # 3) yeni pozisyon (bos yer + sinyal): sonraki mum acilisinda
        if sig[k] != 0 and k + 1 < j1:
            free = -1
            for i in range(nmax):
                if not act[i]: free = i; break
            if free >= 0:
                e = o[k + 1]; d = sig[k]
                dist = (tp_usd + oz * e * sp) / oz
                act[free] = True; ent[free] = e; dr[free] = d; tpp[free] = e + d * dist; slp[free] = e - d * dist * slm
                ntr += 1
    return real, ntr


def signals(rng):
    c = A.M.c; cv = c.values
    S = {}
    r5 = np.sign(c - c.shift(5)).fillna(0).values.astype(np.int64)
    r15 = np.sign(c - c.shift(15)).fillna(0).values.astype(np.int64)
    e = np.sign(c.ewm(span=20, adjust=False).mean() - c.ewm(span=50, adjust=False).mean()).fillna(0).values.astype(np.int64)
    kk = np.clip(np.searchsorted(A.i15, A.t1, 'right') - 1, 0, None); h1 = A.tr15[kk].astype(np.int64)
    # 1 dk mumun KAPANISINDA bilinen H1 trend: tr15 M15 bar kapanisina gore; burada mumun acilis zamanina gore alinir (en fazla 15 dk eski)
    S['mom5'] = r5; S['ters5'] = -r5; S['mom15'] = r15; S['ema'] = e
    S['mom_h1'] = np.where(r5 == h1, r5, 0).astype(np.int64); S['h1'] = h1
    S['rastgele'] = np.where(rng.random(len(cv)) < 0.5, 1, -1).astype(np.int64)
    return S


def run(sig, slm, L, sp=SP, nmax=NMAX):
    out = []
    for di in range(len(A.days)):
        j0, j1 = A.D0[di], A.D1[di]
        if j1 - j0 < 60: continue
        g, n = sim_day(A.o1, A.h1, A.l1, A.c1, sig, j0, j1, LOT_OZ, TP_USD, slm, sp, L, 300.0, nmax)
        out.append((di, g, n))
    return np.array(out)


def summary(R, L):
    di = R[:, 0].astype(int); g = R[:, 1]; n = R[:, 2]
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; c = A.dec[di]
    return dict(islem=n[~c].mean(), ort_a=g[a].mean(), ort_b=g[b].mean(), arti=(g[~c] > 0).mean(),
                zarar_L=(g[~c] <= -L + 0.5).mean(), hedef=(g[~c] >= 299).mean(), aralik=g[c].sum())


if __name__ == '__main__' and len(sys.argv) == 1:
    S = signals(np.random.default_rng(5))
    rows = []
    print(f'{"sinyal":>9} {"stop":>4} {"L":>4} | islem/gun | 2022-24 / 2025-26 ort gun | arti gun | -L gun | 1-10 Ara', flush=True)
    for name in ('mom5', 'ters5', 'mom15', 'ema', 'mom_h1', 'h1', 'rastgele'):
        for slm in (0.5, 1.0, 2.0):
            for L in (60.0, 100.0, 150.0):
                s = summary(run(S[name], slm, L), L); s.update(sinyal=name, stop=slm, L=L); rows.append(s)
                print(f'{name:>9} {slm:4.1f} {L:4.0f} | {s["islem"]:9.1f} | {s["ort_a"]:+7.2f} / {s["ort_b"]:+7.2f} $ | %{100 * s["arti"]:4.1f} | '
                      f'%{100 * s["zarar_L"]:4.1f} | {s["aralik"]:+6.0f} $', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_10_acik.csv'), index=False, float_format='%.4f')
    real = df[df.sinyal != 'rastgele']
    print(f'\n2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(6).to_string(index=False))
