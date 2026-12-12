"""Istek (12 Aralik 2026): "Tahmin eden kesin kazanan bot yap, bol islemli, test et, kazanana kadar durma".
M5 mumlarinda yon TAHMINI: LightGBM regresyonu, ileri H mumluk getiriyi (oynakliga bolunmus) tahmin eder.
Tahmin ust/alt q dilimindeyse islem: AL / SAT, H mum tut (sinyal ayni yondeyse surdur), sonraki acilista cik.
Durust test duzeni:
  egitim 2022-01..2023-12 -> ayar secimi 2024 (DOGRULAMA)
  sonra ayarlar KILITLI: 2025 = 2022-2024 ile egitilmis model, 2026 = 2022-2025 ile egitilmis model (TEST, hic gorulmemis)
Maliyet: spread %0.0136 (gidis-donus) + gunluk swap %0.03. Tum ozellikler MQL5'te ayni sekilde hesaplanabilir."""
import os, sys, time, itertools
import numpy as np, pandas as pd
from numba import njit
import lightgbm as lgb

COST = 0.000136; SWAP_BAR = 0.0003 / 288.0
PKL = os.environ.get('BTC1M', '/tmp/claude-0/s/906187380471/scratchpad/btc1m.pkl')

def load_m5():
    df = pd.read_pickle(PKL)
    df.index = pd.DatetimeIndex(df.index).as_unit('ns')
    m5 = df.resample('5min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    return m5

def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values

def features(m5):
    o, h, l, c = (m5[k].values for k in 'ohlc')
    lc = np.log(c); r1 = np.diff(lc, prepend=lc[0])
    F = {}
    vol = pd.Series(r1).rolling(288).std(ddof=0).values           # 1 gunluk M5 getiri oynakligi
    vol = np.maximum(vol, 1e-5)
    for k in [1, 2, 3, 6, 12, 24, 48, 96, 288]:
        F[f'r{k}'] = (lc - np.roll(lc, k)) / (vol * np.sqrt(k))
    F['v12'] = pd.Series(r1).rolling(12).std(ddof=0).values / vol
    F['v48'] = pd.Series(r1).rolling(48).std(ddof=0).values / vol
    F['vday'] = vol * 1000.0                                          # mutlak oynaklik
    for n in [12, 48, 288]:
        hh = pd.Series(h).rolling(n).max().values; ll = pd.Series(l).rolling(n).min().values
        F[f'pos{n}'] = (c - ll) / np.maximum(hh - ll, 1e-9)
    for n in [20, 50, 200]:
        F[f'e{n}'] = (c / ema(c, n) - 1) / vol
    rng = np.maximum(h - l, 1e-9)
    F['body'] = (c - o) / rng
    F['uw'] = (h - np.maximum(o, c)) / rng
    F['lw'] = (np.minimum(o, c) - l) / rng
    F['rngv'] = (rng / c) / vol
    t = m5.index
    F['hour'] = t.hour.values.astype(float)
    F['dow'] = t.dayofweek.values.astype(float)
    X = pd.DataFrame(F, index=m5.index)
    return X, vol

@njit(cache=True)
def sim(o, sig, H, cost, swapbar):
    """sig[i] (i kapanisinda): +1/-1/0. Giris o[i+1]. H mum sonra: sinyal ayni yondeyse surdur, degilse o[i+1]'de cik.
    Ters sinyal gelirse o[i+1]'de cevir. Donus: (giris_i, cikis_i, yon, getiri)."""
    n = len(o); out = np.zeros((n, 4)); k = 0
    pos = 0; ei = 0; ep = 0.0; last = 0
    for i in range(n - 1):
        if pos != 0:
            close = False
            if sig[i] == -pos:
                close = True
            elif i - last >= H:
                if sig[i] == pos:
                    last = i
                else:
                    close = True
            if close:
                xp = o[i + 1]; bars = i + 1 - ei
                out[k, 0] = ei; out[k, 1] = i + 1; out[k, 2] = pos
                out[k, 3] = pos * (xp / ep - 1) - cost - swapbar * bars
                k += 1; pos = 0
        if pos == 0 and sig[i] != 0:
            pos = sig[i]; ei = i + 1; ep = o[i + 1]; last = i
    return out[:k]

PARAMS = dict(objective='regression', learning_rate=0.03, num_leaves=15, min_data_in_leaf=2000,
              feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=10.0, verbose=-1,
              num_threads=4, seed=1)

def target(o, vol, H):
    lo = np.log(o)
    y = (np.roll(lo, -(H + 1)) - np.roll(lo, -1)) / (vol * np.sqrt(H))
    y[-(H + 2):] = np.nan
    return y

def fit(X, y, mask, rounds):
    m = mask & np.isfinite(y) & np.isfinite(X.values).all(1)
    yy = np.clip(y[m], -4, 4)
    return lgb.train(PARAMS, lgb.Dataset(X.values[m], yy), num_boost_round=rounds)

def evaluate(tr, idx, a, b, px=47000.0):
    t = idx[tr[:, 0].astype(int)]
    m = (t >= pd.Timestamp(a)) & (t < pd.Timestamp(b))
    r = tr[m, 3]
    days = (pd.Timestamp(b) - pd.Timestamp(a)).days
    if len(r) == 0: return dict(n=0, tpd=0, win=0, usd001=0, pf=0)
    gw = r[r > 0].sum(); gl = -r[r < 0].sum()
    return dict(n=len(r), tpd=round(len(r) / days, 1), win=round(100 * (r > 0).mean(), 1),
                usd001=round(r.sum() * px * 0.01, 0), pf=round(gw / gl if gl > 0 else 99, 2),
                avg=round(r.mean() * px, 2))

if __name__ == '__main__':
    t0 = time.time()
    m5 = load_m5(); X, vol = features(m5); o = m5.o.values; idx = m5.index
    print('M5 mum', len(m5), idx[0], idx[-1], 'ozellik', X.shape[1], flush=True)
    tr_mask = (idx >= '2022-01-03') & (idx < '2023-12-31')
    va_a, va_b = '2024-01-01', '2025-01-01'
    rows = []
    for H in [3, 6, 12, 24]:
        y = target(o, vol, H)
        for rounds in [200, 500]:
            mdl = fit(X, y, tr_mask, rounds)
            p = mdl.predict(X.values)
            ptr = p[tr_mask]
            for q in [0.02, 0.05, 0.10, 0.20, 0.30]:
                hi, lo_ = np.quantile(ptr, 1 - q), np.quantile(ptr, q)
                sig = np.where(p >= hi, 1, np.where(p <= lo_, -1, 0)).astype(np.int64)
                for cost in [COST, 0.0003]:
                    trd = sim(o, sig, H, cost, SWAP_BAR)
                    e_tr = evaluate(trd, idx, '2022-01-03', '2023-12-31')
                    e_va = evaluate(trd, idx, va_a, va_b)
                    rows.append(dict(H=H, rounds=rounds, q=q, cost=cost,
                                     tr_tpd=e_tr['tpd'], tr_usd=e_tr['usd001'], tr_win=e_tr['win'],
                                     va_tpd=e_va['tpd'], va_usd=e_va['usd001'], va_win=e_va['win'], va_pf=e_va['pf'],
                                     va_avg=e_va['avg']))
            print(H, rounds, round(time.time() - t0), flush=True)
    R = pd.DataFrame(rows)
    pd.set_option('display.width', 200); pd.set_option('display.max_rows', 200)
    print(R.to_string())
    R.to_csv('/tmp/claude-0/s/906187380471/scratchpad/tahmin_va.csv', index=False)
