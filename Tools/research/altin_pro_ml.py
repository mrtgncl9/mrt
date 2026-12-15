"""15 Aralik 2026: "ultra hizli" bot icin son profesyonel deneme: MAKINE OGRENMESI (LightGBM) ile 15 / 30 / 60 dk yon tahmini,
YURUYEN PENCERE (walk-forward): esik 2022-23 ile egitip 2024'te secilir; sonra 2022-24 ile egitip 2025, 2022-25 ile egitip 2026
test edilir (model test yilini hic gormez). Ozellikler: 1-240 dk getiriler (oynakliga bolunmus), RSI, SMA uzakligi, aralik icindeki yer,
oynaklik oranlari, saat (UTC / NY), haftanin gunu, seans getirileri (Asya 18:00, London 03:00, COMEX 08:20 NY), dunku aralik.
Islem: tahmin olasiligi 0.5 +- m disindaysa o yonde, H dk tut, stop 1.5 x 60 dk oynaklik x sqrt(H). Spread panel / zor.
  BTC1M=<altin 1 dk pkl> python3 -I altin_pro_ml.py   (sonuc: altin_pro_ml.csv)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import lightgbm as lgb
import pro_lib as P
import altin_pro_aileler as F

D = F.D; o, h, l, c = F.o, F.h, F.l, F.c; n = F.n; nym = D['nym']; year = D['year']
cs = pd.Series(c); lc = np.log(cs)
r1 = lc.diff()
vol60 = r1.rolling(60, min_periods=30).std().values
X = {}
for w in (1, 5, 15, 30, 60, 120, 240):
    X[f'r{w}'] = (lc - lc.shift(w)).values / (vol60 * np.sqrt(w) + 1e-12)
d_ = cs.diff(); up = d_.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-d_.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
X['rsi'] = (100 - 100 / (1 + up / dn)).values
for w in (60, 240):
    X[f'sma{w}'] = (c - cs.rolling(w).mean().values) / (c * vol60 * np.sqrt(w) + 1e-12)
    hi = F.rng_max(h, w); lo = F.rng_min(l, w)
    X[f'pos{w}'] = (c - lo) / (hi - lo + 1e-9)
v15 = r1.rolling(15).std().values; v240 = r1.rolling(240).std().values
X['v15_60'] = v15 / (vol60 + 1e-12); X['v60_240'] = vol60 / (v240 + 1e-12); X['vol60'] = vol60
X['utch'] = D['utcm'] / 60.0; X['nyh'] = nym / 60.0; X['dow'] = D['dow'].astype(float)
# seans getirileri (o gunun seans acilisindan bu yana; acilis olmadiysa NaN)
for nm, S in (('asya', 18 * 60), ('london', 3 * 60), ('comex', 8 * 60 + 20)):
    i0 = F.at_ny(S); arr = np.full(n, np.nan)
    smS = (S - 1020) % 1440
    for d0 in range(F.ndays):
        a = i0[d0]
        if a < 0: continue
        e = F.day_last[d0]
        arr[a:e + 1] = (c[a:e + 1] / o[a] - 1) / (vol60[a:e + 1] + 1e-12)
    X[f'ses_{nm}'] = arr
prevR = np.full(n, np.nan); todaymv = np.full(n, np.nan)
for d0 in range(1, F.ndays):
    a, e = F.day_first[d0], F.day_last[d0]
    R = F.dh[d0 - 1] - F.dl[d0 - 1]
    prevR[a:e + 1] = R / c[a]
    todaymv[a:e + 1] = (c[a:e + 1] - o[a]) / (R + 1e-9)
X['prevR'] = prevR; X['todaymv'] = todaymv
X = pd.DataFrame(X)
feat = list(X.columns)

rows = []
t0 = time.time()
step = 5                                              # her 5 dk bir ornek (egitim)
for H in (15, 30, 60):
    fwd = np.r_[c[H + 1:] / o[1:n - H] - 1, np.full(H + 1, np.nan)]          # giris sonraki acilis, H dk sonra kapanis
    ok_t = np.isfinite(fwd) & np.isfinite(vol60) & (np.arange(n) % step == 0) & ~D['gap']
    cost = P.SP
    def fit(mask):
        m = mask & ok_t & (np.abs(fwd) > cost)
        y = (fwd[m] > 0).astype(int)
        mdl = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=31, min_child_samples=500, subsample=0.7, subsample_freq=1,
                                 colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
        mdl.fit(X.values[m], y)
        return mdl
    def trade(mdl, mask, mg, sp):
        idx = np.flatnonzero(mask & np.isfinite(vol60) & (np.arange(n) % 1 == 0))
        idx = idx[idx % step == 0]                                           # her 5 dk bir karar
        p = mdl.predict_proba(X.values[idx])[:, 1]
        sel = np.abs(p - 0.5) > mg
        ek = idx[sel]; ed = np.where(p[sel] > 0.5, 1, -1)
        sl = 1.5 * vol60[ek] * np.sqrt(H) * c[ek]
        return P.sim(o, h, l, c, ek, ed, sl, np.zeros(len(ek)), np.minimum(ek + H, n - 1), sp)
    # 1) esik secimi: 2022-23 egit, 2024'te bak
    mdl = fit(year <= 2023)
    best = None
    for mg in (0.02, 0.04, 0.06, 0.08, 0.10, 0.12):
        r = trade(mdl, year == 2024, mg, P.SP2)
        bp = (r[2] / c[r[0]] * 1e4)
        s = dict(H=H, asama='secim 2024 (2022-23 egitim)', marj=mg, islem=len(bp), islem_gun=len(bp) / 250, bp_islem=bp.mean() if len(bp) else np.nan,
                 bp_gun=bp.sum() / 250, kazan=(bp > 0).mean() if len(bp) else np.nan)
        rows.append(s)
        if len(bp) >= 50 and (best is None or s['bp_gun'] > best[1]): best = (mg, s['bp_gun'])
    mg = best[0] if best else 0.1
    # 2) 2025: 2022-24 egitim; 3) 2026: 2022-25 egitim
    for ty, tr in ((2025, year <= 2024), (2026, year <= 2025)):
        mdl = fit(tr)
        for spn, sp in (('panel', P.SP), ('zor', P.SP2)):
            r = trade(mdl, year == ty, mg, sp)
            bp = (r[2] / c[r[0]] * 1e4); nd = len(np.unique(D['dn'][year == ty]))
            rows.append(dict(H=H, asama=f'TEST {ty}', marj=mg, spread=spn, islem=len(bp), islem_gun=len(bp) / nd, bp_islem=bp.mean() if len(bp) else np.nan,
                             bp_gun=bp.sum() / nd, kazan=(bp > 0).mean() if len(bp) else np.nan))
    print(H, time.time() - t0, flush=True)
df = pd.DataFrame(rows)
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_pro_ml.csv'), index=False, float_format='%.4f')
pd.set_option('display.width', 200)
print(df.round(3).to_string(index=False))
