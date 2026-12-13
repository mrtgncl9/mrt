"""Istek (13 Aralik 2026): "Mikro analiz yapsa bulacak yonune, yon konusunu gelistir".
BTC kisa vade yon tahmini: 1 dk mumlardan mikro ozellikler + Binance emir akisi (taker alis hacmi, islem sayisi),
LightGBM ve lojistik regresyon. Soru: bir sonraki hareketin yonu (simetrik bariyer: once +%d mi -%d mi) tahmin edilebiliyor mu,
spread'i (%0.0136) yenecek kadar?
Basabas dogruluk = 0.5 + spread / (2 d): d %0.10 -> %56.8, d %0.25 -> %52.7, d %0.50 -> %51.4.
Ogrenme 2022-01 .. 2024-06, dogrulama 2024-07 .. 2024-12 (agac sayisi), TEST 2025-01 .. sonu (hic gorulmemis).
Veri: BTCZIP = Binance BTCUSDT-1m-YYYY-MM.zip klasoru (o h l c v, islem sayisi, taker alis hacmi)."""
import os, sys, glob, zipfile, io
import numpy as np, pandas as pd
from numba import njit

SP = 0.000136
STEP = 5                                   # her 5 dakikada bir ornek


def load(folder):
    cols = ['t', 'o', 'h', 'l', 'c', 'v', 'tc', 'qv', 'n', 'tb', 'tq', 'x']
    parts = []
    for f in sorted(glob.glob(os.path.join(folder, 'BTCUSDT-1m-*.zip'))):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0])
        d = pd.read_csv(io.BytesIO(raw), header=None, names=cols, usecols=range(12))
        if not np.issubdtype(d['t'].dtype, np.number): d = d[pd.to_numeric(d['t'], errors='coerce').notna()].astype({'t': 'int64'})
        t = d['t'].values.astype('int64')
        if t[0] > 1e14: t = t // 1000                   # 2025+ dosyalari mikrosaniye
        d.index = pd.to_datetime(t, unit='ms')
        parts.append(d[['o', 'h', 'l', 'c', 'v', 'n', 'tb']].astype('float64'))
    M = pd.concat(parts); M = M[~M.index.duplicated()].sort_index()
    return M


@njit(cache=True)
def labels(o, h, l, idx, d, H):
    out = np.zeros(len(idx), np.int8)
    for i in range(len(idx)):
        t = idx[i]
        if t + 1 >= len(o): continue
        e = o[t + 1]; up = e * (1 + d); dn = e * (1 - d)
        for k in range(t + 1, min(t + 1 + H, len(o))):
            hu = h[k] >= up; ld = l[k] <= dn
            if hu and ld: break                            # ayni mumda ikisi: belirsiz, disarida
            if hu: out[i] = 1; break
            if ld: out[i] = -1; break
    return out


def features(M):
    c = M.c; lr = np.log(c).diff()
    v60 = lr.rolling(60).std(); F = pd.DataFrame(index=M.index)
    for k in (1, 2, 3, 5, 10, 15, 30, 60, 240):
        F[f'r{k}'] = np.log(c / c.shift(k)) / (v60 * np.sqrt(k))
    F['vr15'] = lr.rolling(15).std() / v60; F['vr240'] = v60 / lr.rolling(240).std()
    rng = (M.h - M.l).replace(0, np.nan)
    F['body'] = (M.c - M.o) / rng; F['uw'] = (M.h - np.maximum(M.o, M.c)) / rng; F['lw'] = (np.minimum(M.o, M.c) - M.l) / rng
    F['body5'] = F.body.rolling(5).mean()
    for k in (15, 60, 240):
        hh = M.h.rolling(k).max(); ll = M.l.rolling(k).min()
        F[f'pos{k}'] = (c - ll) / (hh - ll).replace(0, np.nan)
    for k in (20, 60, 240):
        F[f'ema{k}'] = np.log(c / c.ewm(span=k, adjust=False).mean()) / v60
    H1 = c.resample('1h').last(); th = np.sign(H1 - H1.ewm(span=50, adjust=False).mean())
    th.index = th.index + pd.Timedelta(hours=1)
    F['h1'] = th.reindex(M.index, method='ffill').values
    hr = M.index.hour + M.index.minute / 60
    F['hs'] = np.sin(2 * np.pi * hr / 24); F['hc'] = np.cos(2 * np.pi * hr / 24); F['we'] = (M.index.dayofweek >= 5).astype(float)
    A = list(F.columns)
    # emir akisi (sadece Binance; MT5'te yok)
    for k in (1, 5, 15, 60):
        F[f'ofi{k}'] = (2 * M.tb.rolling(k).sum() - M.v.rolling(k).sum()) / M.v.rolling(k).sum().replace(0, np.nan)
    F['vz5'] = M.v.rolling(5).mean() / M.v.rolling(240).mean(); F['nz5'] = M.n.rolling(5).mean() / M.n.rolling(240).mean()
    F['vpt'] = (M.v / M.n.replace(0, np.nan)).rolling(15).mean() / (M.v / M.n.replace(0, np.nan)).rolling(240).mean()
    B = [x for x in F.columns if x not in A]
    return F.astype('float32'), A, B


def evaluate(p, y, days, d, label):
    be = 0.5 + SP / (2 * d); out = []
    conf = np.abs(p - 0.5); ok = y != 0
    for q in (1.0, 0.2, 0.1, 0.05, 0.02):
        th = np.quantile(conf[ok], 1 - q) if q < 1 else -1
        m = ok & (conf > th) if q < 1 else ok
        acc = ((p[m] > 0.5) == (y[m] > 0)).mean()
        ev = (2 * acc - 1) * d - SP
        out.append(f'en emin %{q * 100:3.0f}: dogru %{100 * acc:4.1f} (n {m.sum():6d}, gunde {m.sum() / days * STEP:5.1f}) islem basi {ev * 100:+.3f}%')
    print(f'  {label} | basabas %{100 * be:.1f}\n    ' + '\n    '.join(out), flush=True)


if __name__ == '__main__':
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    M = load(os.environ['BTCZIP'])
    print('veri', M.index[0], '..', M.index[-1], len(M), flush=True)
    F, A, B = features(M)
    o, h, l = M.o.values, M.h.values, M.l.values
    idx = np.arange(300, len(M) - 2, STEP)
    X = F.values[idx]; T = M.index[idx]
    tr = T < pd.Timestamp('2024-07-01'); va = (T >= pd.Timestamp('2024-07-01')) & (T < pd.Timestamp('2025-01-01')); te = T >= pd.Timestamp('2025-01-01')
    days_te = (T[te][-1] - T[te][0]).days + 1
    rows = []
    for d, Hm in ((0.001, 240), (0.0025, 720), (0.005, 1440)):
        y = labels(o, h, l, idx, d, Hm)
        print(f'\n=== bariyer %{d * 100:.2f} (en fazla {Hm} dk) | etiketli %{100 * (y != 0).mean():.1f}, yukari payi test %{100 * (y[te] > 0).sum() / (y[te] != 0).sum():.1f} ===', flush=True)
        for name, cols in (('mum (MT5)', A), ('mum + emir akisi', A + B)):
            ci = [list(F.columns).index(c) for c in cols]
            Xc = X[:, ci]; ytr = y[tr]; m_tr = ytr != 0; m_va = y[va] != 0
            mdl = lgb.LGBMClassifier(n_estimators=2000, learning_rate=0.03, num_leaves=31, min_child_samples=500, subsample=0.7, subsample_freq=1,
                                     colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
            mdl.fit(Xc[tr][m_tr], (ytr[m_tr] > 0).astype(int), eval_set=[(Xc[va][m_va], (y[va][m_va] > 0).astype(int))],
                    callbacks=[lgb.early_stopping(100, verbose=False)])
            p = mdl.predict_proba(Xc[te])[:, 1]
            evaluate(p, y[te], days_te, d, f'LightGBM {name} ({mdl.best_iteration_} agac)')
            if name.startswith('mum ('):
                Xn = np.nan_to_num(Xc); sc = StandardScaler().fit(Xn[tr][m_tr])
                lr_ = LogisticRegression(C=0.1, max_iter=500).fit(sc.transform(Xn[tr][m_tr]), (ytr[m_tr] > 0).astype(int))
                evaluate(lr_.predict_proba(sc.transform(Xn[te]))[:, 1], y[te], days_te, d, f'Lojistik {name}')
            imp = pd.Series(mdl.booster_.feature_importance('gain'), index=cols).sort_values(ascending=False)
            print('    en etkili:', ', '.join(f'{k} {v / imp.sum() * 100:.0f}%' for k, v in imp.head(6).items()), flush=True)
