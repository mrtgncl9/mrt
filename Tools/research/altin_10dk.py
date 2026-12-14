"""Istek (14 Aralik 2026): "Mikro analizle en gec 10 dk'da yon bulmali".
Altin (XAUUSD) 1 dk: kapanan mumlardan SONRAKI 10 DAKIKANIN yonu tahmin edilebiliyor mu, spread'i (%0.01) yenecek kadar?
Islem: sonraki mumun acilisinda gir, en gec 10 dk sonra (10. mumun kapanisinda) cik.
 1) Basit mikro kurallar (son 1/5/15 dk yonu, tersi, 1 dk EMA20/50, H1 trend) ve
 2) Makine ogrenmesi (LightGBM, lojistik) 30 mum ozelligi + tik hacmi ile.
    Ogrenme 2022-01 .. 2024-06, dogrulama 2024-07 .. 2024-12, TEST 2025-01 .. 2026-11 (hic gorulmemis), + 1-10 Aralik 2026.
 3) Bot simulasyonu (surum 37 gibi): 0.03 lot, ayni anda en fazla 10 islem, TP +30 $ net, her islem en gec 10 dk sonra kapanir,
    gun -60 / +300 $ olunca hepsi kapanir. Hafta ici 05:00-20:45 UTC (TR 08:00-23:45)."""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A

SP = 0.0001; OZ = 3.0; HZ = 10; NMAX = 10
M = A.M; o, h, l, c = A.o1, A.h1, A.l1, A.c1; T = M.index


def features():
    cc = M.c; lr = np.log(cc).diff(); v60 = lr.rolling(60).std(); F = pd.DataFrame(index=T)
    for k in (1, 2, 3, 5, 10, 15, 30, 60, 240):
        F[f'r{k}'] = np.log(cc / cc.shift(k)) / (v60 * np.sqrt(k))
    F['vr15'] = lr.rolling(15).std() / v60; F['vr240'] = v60 / lr.rolling(240).std()
    rng = (M.h - M.l).replace(0, np.nan)
    F['body'] = (M.c - M.o) / rng; F['uw'] = (M.h - np.maximum(M.o, M.c)) / rng; F['lw'] = (np.minimum(M.o, M.c) - M.l) / rng
    F['body5'] = F.body.rolling(5).mean()
    for k in (15, 60, 240):
        hh = M.h.rolling(k).max(); ll = M.l.rolling(k).min()
        F[f'pos{k}'] = (cc - ll) / (hh - ll).replace(0, np.nan)
    for k in (20, 60, 240):
        F[f'ema{k}'] = np.log(cc / cc.ewm(span=k, adjust=False).mean()) / v60
    kk = np.clip(np.searchsorted(A.i15, A.t1, 'right') - 1, 0, None); F['h1'] = A.tr15[kk]
    hr = T.hour + T.minute / 60
    F['hs'] = np.sin(2 * np.pi * hr / 24); F['hc'] = np.cos(2 * np.pi * hr / 24)
    F['vz5'] = M.v.rolling(5).mean() / M.v.rolling(240).mean(); F['vz1'] = M.v / M.v.rolling(60).mean()
    F['vdir5'] = ((M.c - M.o) * M.v).rolling(5).sum() / (np.abs(M.c - M.o) * M.v).rolling(5).sum().replace(0, np.nan)
    return F.astype('float32')


def rules():
    cc = M.c; S = {}
    for k in (1, 5, 15):
        r = np.sign(cc - cc.shift(k)).fillna(0).values.astype(np.int64)
        S[f'son{k}dk'] = r; S[f'ters{k}dk'] = -r
    S['ema20/50'] = np.sign(cc.ewm(span=20, adjust=False).mean() - cc.ewm(span=50, adjust=False).mean()).fillna(0).values.astype(np.int64)
    kk = np.clip(np.searchsorted(A.i15, A.t1, 'right') - 1, 0, None); S['h1 trend'] = A.tr15[kk].astype(np.int64)
    return S


# ornekler: islem saatleri icinde (giris + 10 dk 20:45'ten once), hafta ici
day_of = np.full(len(T), -1, np.int64)
for di in range(len(A.days)):
    j0, j1 = A.D0[di], A.D1[di]
    if j1 - j0 >= 60: day_of[j0:j1 - HZ - 1] = di
idx = np.where(day_of >= 0)[0]
idx = idx[idx + HZ < len(T)]
ent = o[idx + 1]; ext = c[idx + HZ]
mv = ext - ent                                           # 10 dk fiyat hareketi
yr = A.yrs[day_of[idx]]; dec = A.dec[day_of[idx]]
P_A = (yr <= 2024) & ~dec; P_B = (yr >= 2025) & ~dec
ti = T[idx]
TR = ti < pd.Timestamp('2024-07-01'); VA = (ti >= pd.Timestamp('2024-07-01')) & (ti < pd.Timestamp('2025-01-01')); TE = (ti >= pd.Timestamp('2025-01-01')) & ~dec


def score(d, m):
    """d: yon (+1/-1/0) ornek basina; m: maske. Dogruluk, 0.03 lotta islem basi $, gunde islem."""
    k = m & (d != 0) & (mv != 0)
    if k.sum() == 0: return np.nan, np.nan, 0.0
    acc = (np.sign(mv[k]) == d[k]).mean()
    usd = (OZ * (d[k] * mv[k] - ent[k] * SP)).mean()
    nd = len(np.unique(day_of[idx][m]))
    return acc, usd, k.sum() / max(nd, 1)


def be(m):
    """basabas dogruluk: kazanc = kayip olacak dogruluk (ortalama |hareket| ve spread ile)"""
    a = np.abs(mv[m]).mean(); s = (ent[m] * SP).mean()
    return 0.5 + s / (2 * a)


@njit(cache=True)
def sim_day(o, h, l, c, sig, j0, j1, oz, tp_usd, slm, sp, L, target, nmax, hz):
    act = np.zeros(nmax, np.bool_); ent = np.zeros(nmax); dr = np.zeros(nmax, np.int64); kin = np.zeros(nmax, np.int64)
    slp = np.zeros(nmax); tpp = np.zeros(nmax)
    real = 0.0; ntr = 0
    for k in range(j0, j1):
        for i in range(nmax):
            if not act[i] or kin[i] > k: continue
            if dr[i] == 1:
                if l[k] <= slp[i]: real += oz * (min(o[k], slp[i]) - ent[i]) - oz * ent[i] * sp; act[i] = False
                elif h[k] >= tpp[i]: real += oz * (max(o[k], tpp[i]) - ent[i]) - oz * ent[i] * sp; act[i] = False
            else:
                if h[k] >= slp[i]: real += oz * (ent[i] - max(o[k], slp[i])) - oz * ent[i] * sp; act[i] = False
                elif l[k] <= tpp[i]: real += oz * (ent[i] - min(o[k], tpp[i])) - oz * ent[i] * sp; act[i] = False
            if act[i] and k >= kin[i] + hz - 1:          # en gec 10 dk: 10. mumun kapanisinda cik
                real += oz * dr[i] * (c[k] - ent[i]) - oz * ent[i] * sp; act[i] = False
        fl = 0.0
        for i in range(nmax):
            if act[i]: fl += oz * dr[i] * (c[k] - ent[i]) - oz * ent[i] * sp
        if real + fl <= -L or real + fl >= target or k == j1 - 1:
            real += fl
            break
        if sig[k] != 0 and k + 1 < j1:
            free = -1
            for i in range(nmax):
                if not act[i]: free = i; break
            if free >= 0:
                e = o[k + 1]; d = sig[k]
                dist = (tp_usd + oz * e * sp) / oz
                act[free] = True; ent[free] = e; dr[free] = d; kin[free] = k + 1
                tpp[free] = e + d * dist; slp[free] = e - d * dist * slm
                ntr += 1
    return real, ntr


def run_bot(sig, tp=30.0, slm=2.0, L=60.0, sp=SP):
    out = []
    for di in range(len(A.days)):
        j0, j1 = A.D0[di], A.D1[di]
        if j1 - j0 < 60: continue
        g, n = sim_day(o, h, l, c, sig, j0, j1, OZ, tp, slm, sp, L, 300.0, NMAX, HZ)
        out.append((di, g, n))
    R = np.array(out); di = R[:, 0].astype(int)
    return R, di


def bot_line(name, sig, L=60.0, tp=30.0, periods=None):
    R, di = run_bot(sig, tp=tp, L=L); g = R[:, 1]; n = R[:, 2]
    ti_d = np.array([A.days[d] for d in di])
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; dc = A.dec[di]
    va = (ti_d >= pd.Timestamp('2024-07-01')) & (ti_d < pd.Timestamp('2025-01-01'))
    print(f'  {name:>22} TP {tp:3.0f} gun -{L:3.0f} | islem/gun {n[~dc].mean():5.1f} | 2022-24 {g[a].mean():+7.2f} | 2024-2.yari {g[va].mean():+7.2f} | '
          f'2025-26 {g[b].mean():+7.2f} $ | -L gun %{100 * (g[~dc] <= -L + 0.5).mean():4.1f} | +300 %{100 * (g[~dc] >= 299).mean():4.1f} | 1-10 Ara {g[dc].sum():+5.0f} $', flush=True)


if __name__ == '__main__':
    print(f'ornek {len(idx)} dk | ortalama |10 dk hareket| ' + ', '.join(f'{y}: {np.abs(mv[yr == y]).mean():.2f} $' for y in range(2022, 2027))
          + f' | spread ~{(ent * SP).mean():.2f} $', flush=True)
    print(f'basabas dogruluk: 2022-24 %{100 * be(P_A):.1f}, 2025-26 %{100 * be(P_B):.1f}\n', flush=True)

    print('1) BASIT MIKRO KURALLAR (her dakika, 10 dk tut)', flush=True)
    S = rules()
    for name, s in S.items():
        d = s[idx]
        a = score(d, P_A); b = score(d, P_B); dc = score(d, dec)
        print(f'  {name:>9}: dogru %{100 * a[0]:4.1f} / %{100 * b[0]:4.1f} | islem basi {a[1]:+.2f} / {b[1]:+.2f} $ | 1-10 Ara %{100 * dc[0]:4.1f} {dc[1]:+.2f} $', flush=True)

    print('\n2) MAKINE OGRENMESI (sonraki 10 dk yonu)', flush=True)
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    F = features(); X = F.values[idx]; y = (mv > 0).astype(int); ok = mv != 0
    st = np.zeros(len(idx), bool); st[::2] = True               # ogrenmede her 2 dk'da bir ornek
    mtr = TR & ok & st; mva = VA & ok
    mdl = lgb.LGBMClassifier(n_estimators=3000, learning_rate=0.02, num_leaves=31, min_child_samples=1000, subsample=0.7, subsample_freq=1,
                             colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
    mdl.fit(X[mtr], y[mtr], eval_set=[(X[mva], y[mva])], callbacks=[lgb.early_stopping(150, verbose=False)])
    pg = mdl.predict_proba(X)[:, 1]
    Xn = np.nan_to_num(X); sc = StandardScaler().fit(Xn[mtr])
    lg = LogisticRegression(C=0.1, max_iter=1000).fit(sc.transform(Xn[mtr]), y[mtr])
    pl = lg.predict_proba(sc.transform(Xn))[:, 1]
    imp = pd.Series(mdl.booster_.feature_importance('gain'), index=F.columns).sort_values(ascending=False)
    print(f'  LightGBM {mdl.best_iteration_} agac; en etkili: ' + ', '.join(f'{k} {v / imp.sum() * 100:.0f}%' for k, v in imp.head(6).items()), flush=True)
    best = None
    for mname, p in (('LightGBM', pg), ('Lojistik', pl)):
        conf = np.abs(p - 0.5)
        for q in (1.0, 0.3, 0.1, 0.03):
            th = np.quantile(conf[VA], 1 - q) if q < 1 else -1.0     # esik dogrulama donemine gore
            d = np.where(conf > th, np.where(p > 0.5, 1, -1), 0)
            v = score(d, VA); t = score(d, TE); dc = score(d, dec)
            print(f'  {mname:>8} en emin %{100 * q:3.0f}: dogrulama dogru %{100 * v[0]:4.1f} {v[1]:+.2f} $/islem ({v[2]:5.1f}/gun) | '
                  f'TEST 2025-26 dogru %{100 * t[0]:4.1f} {t[1]:+.2f} $/islem ({t[2]:5.1f}/gun) | 1-10 Ara %{100 * dc[0]:4.1f} {dc[1]:+.2f} $', flush=True)
            if best is None or v[1] > best[0]: best = (v[1], mname, q, th, p)

    print('\n3) BOT (0.03 lot, en fazla 10 acik, her islem en gec 10 dk, TP +30 $, stop TP x2, gun -60 / +300 $)', flush=True)
    for name in ('son15dk', 'son5dk', 'ters1dk', 'ema20/50', 'h1 trend'):
        bot_line(name, S[name])
        bot_line(name, S[name], tp=10.0)
    _, mname, q, th, p = best
    conf = np.abs(p - 0.5)
    sig = np.zeros(len(T), np.int64)
    sig[idx] = np.where(conf > th, np.where(p > 0.5, 1, -1), 0)
    print(f'  ML: dogrulamada en iyi = {mname} en emin %{100 * q:.0f} (2022-24 ogrenme donemi, sadece 2024-2.yari ve 2025-26 gecerli)', flush=True)
    bot_line(f'{mname} %{100 * q:.0f}', sig)
    bot_line(f'{mname} %{100 * q:.0f}', sig, tp=10.0)
    rng = np.random.default_rng(5)
    bot_line('rastgele', np.where(rng.random(len(T)) < 0.5, 1, -1).astype(np.int64))
