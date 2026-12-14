"""Istek (14 Aralik 2026): "Yon konusunu gelistir, baya iyi yon bulsun" (surum 40 sepet botu: 0.03 lot x en fazla 10,
acik islemlerin TOPLAM kari +20 $ olunca hepsi kapanir, gun -60 / +300 $).
1) YON YARISI: her 1 dk mum kapanisinda sinyal yonunde 10 x 0.03 lot (30 ons) acilsa, fiyat once sepet hedefine mi
   (+20 $ net = spread dahil ~1.0 $ lehte) yoksa gunluk zarara mi (-60 $ = ~1.6 $ aleyhte) gider? Rastgele yon ~%61 kazanir,
   kazanc 20 / kayip 60 oldugu icin basabas %75. Ayrica simetrik +-1.5 $ yarisi (rastgele %50).
2) SEPET BOTU (altin_sepet.sim_day ile ayni kurallar) her yon yontemiyle; secenek: yon donunce sepeti kapat (ters sinyal).
3) Makine ogrenmesi (LightGBM): 40+ ozellik (1 dk .. gunluk), etiket = simetrik +-1.3 $ yarisi (en fazla 4 saat).
   Ogrenme 2022-02 .. 2024-06, dogrulama 2024-07 .. 2024-12, TEST 2025-01 .. 2026-11 + 1-10 Aralik 2026 (gorulmemis).
Yon yontemleri (hepsi mum KAPANISINDA bilinenle, giris sonraki mumun acilisi):
  mom5 / mom15 / ema : son 5 / 15 dk yonu, 1 dk EMA20/50 (surum 40 = mom5)
  h1 / h4 / d1        : H1 EMA50, H4 EMA50, gunluk EMA20 trendi (son KAPANMIS mumla)
  gun_acilis          : fiyat bugunun (UTC) acilisinin ustunde al, altinda sat
  asya_kirilim        : 00-05 UTC (TR 03-08) araliginin ustune kapanis al, altina sat (son kirilim yonu)
  dun_kirilim         : dunun en yuksek / en dusugunun kirilimi
  vwap                : fiyat gunun (05:00'ten) hacim agirlikli ortalamasinin ustunde al
  uyum4               : son 5 dk, son 15 dk, H1, H4 ayni yondeyse o yon, degilse bekle
  trend3              : H1, H4, gunluk ayni yondeyse o yon
  trend3_mom15        : trend3 ve son 15 dk ayni yondeyse
  rsi_geri            : H1 trend yonunde, M5 RSI(14) geri cekilmisse (yukari trendde <40, asagida >60)
  bb_ters             : M5 Bollinger(20,2) disina tasma -> tersine (ortalamaya donus)
  hep_al              : her zaman al (yon bulma degil; 2024-26 altin yukselisi icin karsilastirma)
  rastgele            : kontrol
SECIM 2022-24; TEST 2025-26; gorulmemis 1-10 Aralik 2026. Spread %0.01.
  python3 -I altin_yon.py            -> hepsi (altin_yon.csv)
  python3 -I altin_yon.py oylama     -> 8 gosterge oylamasi"""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10_acik as Q

M = A.M; T = M.index; o, h, l, c = A.o1, A.h1, A.l1, A.c1
OZ = 3.0; NMAX = 10; BTP = 20.0; SP = 0.0001; DAY_T = 300.0; L_DAY = 60.0
avail = T + pd.Timedelta(minutes=1)                       # 1 dk mumun kapanisi = bilginin kullanilabilir oldugu an
dkey = T.normalize().values.astype('int64'); hr = T.hour.values.astype(np.int64)


def htf_trend(rule, span):
    X = M.c.resample(rule).last().dropna()
    e = X.ewm(span=span, adjust=False).mean()
    s = pd.Series(np.sign(X - e).values, index=X.index + pd.Timedelta(rule))   # mum KAPANDIKTAN sonra bilinir
    return s.reindex(avail, method='ffill').fillna(0).values.astype(np.int64)


def m5_series():
    m5 = M.resample('5min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
    d = m5.c.diff(); up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    ma = m5.c.rolling(20).mean(); sd = m5.c.rolling(20).std(); z = (m5.c - ma) / sd.replace(0, np.nan)
    ix = m5.index + pd.Timedelta(minutes=5)
    f = lambda s: pd.Series(s.values, index=ix).reindex(avail, method='ffill').values
    return f(rsi), f(z)


@njit(cache=True)
def day_states(h, l, c, v, dkey, hr, starth):
    n = len(c); asia = np.zeros(n, np.int64); prevb = np.zeros(n, np.int64); vw = np.zeros(n, np.int64)
    cur = -1; ah = -1e18; al = 1e18; sa = 0; th = -1e18; tl = 1e18; ph = -1e18; pl = 1e18; sp = 0; pv = 0.0; vv = 0.0
    for k in range(n):
        if dkey[k] != cur:
            if cur != -1: ph = th; pl = tl
            cur = dkey[k]; ah = -1e18; al = 1e18; sa = 0; th = -1e18; tl = 1e18; sp = 0; pv = 0.0; vv = 0.0
        if h[k] > th: th = h[k]
        if l[k] < tl: tl = l[k]
        if hr[k] < starth:
            if h[k] > ah: ah = h[k]
            if l[k] < al: al = l[k]
        else:
            if ah > -1e17:
                if c[k] > ah: sa = 1
                elif c[k] < al: sa = -1
            asia[k] = sa
            pv += c[k] * v[k]; vv += v[k]
            if vv > 0:
                w = pv / vv
                vw[k] = 1 if c[k] > w else (-1 if c[k] < w else 0)
        if ph > -1e17:
            if c[k] > ph: sp = 1
            elif c[k] < pl: sp = -1
        prevb[k] = sp
    return asia, prevb, vw


def signals():
    S0 = Q.signals(np.random.default_rng(5))
    S = {'mom5': S0['mom5'], 'mom15': S0['mom15'], 'ema': S0['ema']}
    h1 = htf_trend('1h', 50); h4 = htf_trend('4h', 50); d1 = htf_trend('1D', 20)
    S['h1'] = h1; S['h4'] = h4; S['d1'] = d1
    dopen = M.o.groupby(T.normalize()).transform('first').values
    S['gun_acilis'] = np.sign(c - dopen).astype(np.int64)
    asia, prevb, vw = day_states(h, l, c, M.v.values.astype(np.float64), dkey, hr, 5)
    S['asya_kirilim'] = asia; S['dun_kirilim'] = prevb; S['vwap'] = vw
    m5, m15 = S0['mom5'], S0['mom15']
    S['uyum4'] = np.where((m5 == m15) & (m15 == h1) & (h1 == h4), h1, 0).astype(np.int64)
    t3 = np.where((h1 == h4) & (h4 == d1), h1, 0).astype(np.int64)
    S['trend3'] = t3; S['trend3_mom15'] = np.where(t3 == m15, t3, 0).astype(np.int64)
    rsi, z = m5_series()
    S['rsi_geri'] = np.where((h1 > 0) & (rsi < 40), 1, np.where((h1 < 0) & (rsi > 60), -1, 0)).astype(np.int64)
    S['bb_ters'] = np.where(z < -2, 1, np.where(z > 2, -1, 0)).astype(np.int64)
    S['hep_al'] = np.ones(len(c), np.int64)
    S['rastgele'] = S0['rastgele']
    return S


# ---------- 1) yon yarisi ----------
@njit(cache=True)
def race(o, h, l, sig, idx, upd, dnd, sp, hz):
    """her ornek k: sonraki mum acilisinda sig[k] yonunde gir; once +upd (spread dahil) mi, -dnd mi?  1 kazandi, 0 kaybetti, -1 sonuc yok"""
    out = np.full(len(idx), -1, np.int64)
    n = len(o)
    for t in range(len(idx)):
        k = idx[t]; d = sig[k]
        if d == 0 or k + 1 >= n: continue
        e = o[k + 1]; cost = e * sp
        up = e + d * (upd + cost); dn = e - d * (dnd - cost)
        for j in range(k + 1, min(n, k + 1 + hz)):
            if d == 1:
                if l[j] <= dn: out[t] = 0; break
                if h[j] >= up: out[t] = 1; break
            else:
                if h[j] >= dn: out[t] = 0; break
                if l[j] <= up: out[t] = 1; break
    return out


day_of = np.full(len(T), -1, np.int64)
for di in range(len(A.days)):
    j0, j1 = A.D0[di], A.D1[di]
    if j1 - j0 >= 60: day_of[j0:j1 - 1] = di
IDX = np.where(day_of >= 0)[0]
yr = A.yrs[day_of[IDX]]; dc = A.dec[day_of[IDX]]
PA = (yr <= 2024) & ~dc; PB = (yr >= 2025) & ~dc


def race_line(sig):
    """sepet yarisi (+20 / -60 $ = +0.67 / -2.0 $ fiyat + spread) ve simetrik +-1.5 $ yarisi kazanma oranlari"""
    r1 = race(o, h, l, sig, IDX, BTP / (OZ * NMAX), L_DAY / (OZ * NMAX), SP, 600)
    r2 = race(o, h, l, sig, IDX, 1.5, 1.5, 0.0, 600)
    f = lambda r, m: (r[m & (r >= 0)] == 1).mean() if (m & (r >= 0)).any() else np.nan
    act = sig[IDX] != 0
    return dict(sepet_yaris_a=f(r1, PA), sepet_yaris_b=f(r1, PB), sepet_yaris_ara=f(r1, dc),
                yon15_a=f(r2, PA), yon15_b=f(r2, PB), yon15_ara=f(r2, dc), aktif=act[~dc].mean())


# ---------- 2) sepet botu (+ yon donunce sepeti kapat secenegi) ----------
@njit(cache=True)
def sim_day(o, h, l, c, sig, j0, j1, oz, nmax, mode, btp, flip, sp, L, target):
    ent = np.zeros(nmax); dr = np.zeros(nmax, np.int64); n = 0
    real = 0.0; nb = 0; nw = 0; ntr = 0; nf = 0
    for k in range(j0, j1):
        D = 0; S = 0.0; cost = 0.0
        for i in range(n):
            D += dr[i]; S += dr[i] * ent[i]; cost += oz * ent[i] * sp
        if n > 0:
            po = oz * (D * o[k] - S) - cost
            ph = oz * (D * h[k] - S) - cost; pl = oz * (D * l[k] - S) - cost
            pmax = max(ph, pl)
            res = 0
            if po >= btp: real += po; res = 1
            elif pmax >= btp: real += btp; res = 1
            if res != 0:
                nb += 1; nw += 1; n = 0; D = 0; S = 0.0; cost = 0.0
        if flip and n > 0 and sig[k] != 0 and sig[k] * D < 0:      # yon dondu: sepeti mum kapanisinda kapat
            real += oz * (D * c[k] - S) - cost; nb += 1; nf += 1; n = 0; D = 0; S = 0.0; cost = 0.0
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
    return real, nb, nw, ntr, nf


def run(sig, mode, flip, L=L_DAY, sp=SP):
    out = []
    for di in range(len(A.days)):
        j0, j1 = A.D0[di], A.D1[di]
        if j1 - j0 < 60: continue
        g, nb, nw, nt, nf = sim_day(o, h, l, c, sig, j0, j1, OZ, NMAX, mode, BTP, flip, sp, L, DAY_T)
        out.append((di, g, nb, nw, nt, nf))
    return np.array(out)


def summary(R, L=L_DAY):
    di = R[:, 0].astype(int); g = R[:, 1]; nb = R[:, 2]; nw = R[:, 3]; nt = R[:, 4]
    a = (A.yrs[di] <= 2024) & ~A.dec[di]; b = (A.yrs[di] >= 2025) & ~A.dec[di]; cc = A.dec[di]
    d_ = np.array([A.days[x] for x in di]); va = (d_ >= pd.Timestamp('2024-07-01')) & (d_ < pd.Timestamp('2025-01-01'))
    return dict(islem=nt[~cc].mean(), sepet=nb[~cc].mean(), sepet_kazan=nw[~cc].sum() / max(nb[~cc].sum(), 1), ort_a=g[a].mean(), ort_va=g[va].mean(),
                ort_b=g[b].mean(), arti=(g[~cc] > 0).mean(), zarar_L=(g[~cc] <= -L + 0.5).mean(), hedef=(g[~cc] >= DAY_T - 1).mean(), aralik=g[cc].sum())


# ---------- 3) makine ogrenmesi ----------
def ml_signal(S):
    import lightgbm as lgb
    import altin_10dk as K
    F = K.features()
    for k in ('h1', 'h4', 'd1', 'gun_acilis', 'asya_kirilim', 'dun_kirilim', 'vwap'):
        F['s_' + k] = S[k].astype('float32')
    rsi, z = m5_series(); F['rsi5'] = rsi.astype('float32'); F['bbz5'] = z.astype('float32')
    dopen = M.o.groupby(T.normalize()).transform('first').values
    v60 = np.log(M.c).diff().rolling(60).std().values
    F['gun_r'] = (np.log(c / dopen) / v60).astype('float32')
    F['dow'] = T.dayofweek.values.astype('float32')
    lab = race(o, h, l, np.ones(len(c), np.int64), IDX, 1.3, 1.3, 0.0, 240)      # 1: once +1.3 $ (yukari), 0: once -1.3 $
    ok = lab >= 0; X = F.values[IDX]; y = lab
    ti = T[IDX]
    TRm = (ti < pd.Timestamp('2024-07-01')) & ok; VAm = (ti >= pd.Timestamp('2024-07-01')) & (ti < pd.Timestamp('2025-01-01'))
    st = np.zeros(len(IDX), bool); st[::3] = True
    mdl = lgb.LGBMClassifier(n_estimators=3000, learning_rate=0.02, num_leaves=31, min_child_samples=2000, subsample=0.7, subsample_freq=1,
                             colsample_bytree=0.7, reg_lambda=5.0, verbose=-1)
    mdl.fit(X[TRm & st], y[TRm & st], eval_set=[(X[VAm & ok], y[VAm & ok])], callbacks=[lgb.early_stopping(150, verbose=False)])
    p = mdl.predict_proba(X)[:, 1]
    imp = pd.Series(mdl.booster_.feature_importance('gain'), index=F.columns).sort_values(ascending=False)
    TE = (ti >= pd.Timestamp('2025-01-01')) & ~dc
    acc = lambda m: ((p[m & ok] > 0.5) == (y[m & ok] == 1)).mean()
    info = (f'LightGBM {mdl.best_iteration_} agac | +-1.3 $ yon dogru: ogrenme %{100 * acc(TRm):.1f}, dogrulama %{100 * acc(VAm):.1f}, '
            f'TEST 2025-26 %{100 * acc(TE):.1f}, 1-10 Ara %{100 * acc(dc):.1f} | en etkili: '
            + ', '.join(f'{k} {v / imp.sum() * 100:.0f}%' for k, v in imp.head(6).items()))
    out = {}
    conf = np.abs(p - 0.5)
    for q in (1.0, 0.3, 0.1):
        th = np.quantile(conf[VAm], 1 - q) if q < 1 else -1.0
        sig = np.zeros(len(c), np.int64)
        sig[IDX] = np.where(conf > th, np.where(p > 0.5, 1, -1), 0)
        out[f'ml_{int(q * 100)}'] = sig
    return out, info


if __name__ == '__main__' and len(sys.argv) == 1:
    S = signals()
    print('1) YON YARISI + 2) SEPET BOTU (0.03 lot x en fazla 10, toplam +20 $ kapat, gun -60 / +300 $)', flush=True)
    print('   sepet yarisi: 10 x 0.03 lot birden acilsa once +20 $ mi -60 $ mi (rastgele ~%61, basabas %75); +-1.5 $: simetrik yon dogrulugu (rastgele %50)', flush=True)
    rows = []
    hdr = f'{"yon":>13} | aktif | sepet yarisi 22-24/25-26/Ara | +-1.5$ dogru 22-24/25-26/Ara | {"acilis":>8} {"ters":>4} | islem | 2022-24 / 2024-2y / 2025-26 $/gun | arti | -60 | 1-10 Ara'
    print(hdr, flush=True)

    def do(name, sig):
        rl = race_line(sig)
        for mname, mode in (('kademeli', 1), ('hepsi', 0)):
            for flip in (0, 1):
                s = summary(run(sig, mode, flip)); s.update(rl); s.update(yon=name, acilis=mname, ters_kapat=flip); rows.append(s)
                print(f'{name:>13} | %{100 * rl["aktif"]:3.0f} | %{100 * rl["sepet_yaris_a"]:4.1f} %{100 * rl["sepet_yaris_b"]:4.1f} %{100 * rl["sepet_yaris_ara"]:4.1f} | '
                      f'%{100 * rl["yon15_a"]:4.1f} %{100 * rl["yon15_b"]:4.1f} %{100 * rl["yon15_ara"]:4.1f} | {mname:>8} {flip:4d} | {s["islem"]:5.1f} | '
                      f'{s["ort_a"]:+7.2f} / {s["ort_va"]:+7.2f} / {s["ort_b"]:+7.2f} | %{100 * s["arti"]:3.0f} | %{100 * s["zarar_L"]:3.0f} | {s["aralik"]:+5.0f} $', flush=True)

    for name, sig in S.items():
        do(name, sig)
    print('\n3) MAKINE OGRENMESI', flush=True)
    MS, info = ml_signal(S)
    print('  ' + info, flush=True)
    print('  (ML 2022-24 sutunu ogrenme verisi: sadece 2024-2.yari, 2025-26 ve Aralik gecerli)', flush=True)
    for name, sig in MS.items():
        do(name, sig)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_yon.csv'), index=False, float_format='%.4f')
    real = df[~df.yon.isin(['rastgele', 'hep_al']) & ~df.yon.str.startswith('ml_')]
    print(f'\nkural yontemleri 2022-24 arti: {(real.ort_a > 0).sum()}/{len(real)} | iki donem arti: {((real.ort_a > 0) & (real.ort_b > 0)).sum()}')
    print(real.sort_values('ort_a', ascending=False).head(10)[['yon', 'acilis', 'ters_kapat', 'islem', 'ort_a', 'ort_va', 'ort_b', 'arti', 'zarar_L', 'aralik',
                                                               'sepet_yaris_a', 'sepet_yaris_b', 'yon15_a', 'yon15_b']].to_string(index=False))


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'oylama':
    # YON OYLAMASI: 8 gosterge (son 5 dk, son 15 dk, 1 dk EMA20/50, H1, H4, gunluk, VWAP, gun acilisi) oy verir;
    # en az k tanesi ayni yondeyse (ve oy farki >= k - (8 - k)) o yon, degilse bekle.
    S = signals()
    keys = ('mom5', 'mom15', 'ema', 'h1', 'h4', 'd1', 'vwap', 'gun_acilis')
    V = np.sum([S[k] for k in keys], axis=0)
    print('YON OYLAMASI (8 gosterge): oy farki >= esik ise o yon', flush=True)
    for th in (2, 4, 6, 8):
        sig = np.where(V >= th, 1, np.where(V <= -th, -1, 0)).astype(np.int64)
        rl = race_line(sig)
        for mname, mode in (('kademeli', 1), ('hepsi', 0)):
            s = summary(run(sig, mode, 0))
            print(f'  oy farki >= {th} | aktif %{100 * rl["aktif"]:3.0f} | sepet yarisi %{100 * rl["sepet_yaris_a"]:4.1f} %{100 * rl["sepet_yaris_b"]:4.1f} %{100 * rl["sepet_yaris_ara"]:4.1f} | '
                  f'+-1.5$ %{100 * rl["yon15_a"]:4.1f} %{100 * rl["yon15_b"]:4.1f} %{100 * rl["yon15_ara"]:4.1f} | {mname:>8} | islem {s["islem"]:5.1f} | '
                  f'{s["ort_a"]:+7.2f} / {s["ort_va"]:+7.2f} / {s["ort_b"]:+7.2f} $/gun | arti %{100 * s["arti"]:3.0f} | -60 %{100 * s["zarar_L"]:3.0f} | 1-10 Ara {s["aralik"]:+5.0f} $', flush=True)
