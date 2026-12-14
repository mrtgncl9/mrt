"""Istek (14 Aralik 2026): "Test et, iyi en cok kazancli gun olan EA bul".
Botlarin hepsi AYNI veride, varsayilan ayarlariyla, GUN GUN: kazancli gun orani (gunun kapanan kari > 0), zararli gun,
ortalama gun 2022-24 / 2025-26, en kotu gun, 1-10 Aralik 2026 (hic gorulmemis).
Her bot icin daha once yazilan test fonksiyonu kullanilir (kodlar ayni klasorde); her gun 200 $ ile baslar (surum 18 ailesi:
sabit 0.01 lot BTC = 470 $ pozisyon, kapanan islemin gunu).
  python3 -I en_iyi_gun.py XAU   (BTC1M = altin 1 dk pkl)   -> gunluk tablo (scratchpad / GUN_CSV)
  python3 -I en_iyi_gun.py BTC   (BTC1M = BTC 1 dk pkl, SYM15 = surum 18 sembol dosyalari)
  python3 -I en_iyi_gun.py ozet  (iki tabloyu birlestirir, siralar)"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
OUT = os.environ.get('GUN_CSV', '/tmp/claude-0/s/906187380471/scratchpad')
MODE = sys.argv[1] if len(sys.argv) > 1 else 'ozet'


def series(A, R, label):
    """R: [(di, gun kari)] -> tarih indeksli seri"""
    R = [(d, g) for d, g in R if g is not None and np.isfinite(g)]
    return pd.Series([g for _, g in R], index=pd.DatetimeIndex([A.days[d] for d, _ in R]), name=label)


def first(x): return None if x is None else float(x[0])


if MODE == 'XAU':
    import altin_400 as A
    import altin_kisa as K
    import altin_50 as F
    import altin_10 as Z
    import altin_hizli as HZ
    import altin_bol as B
    import altin_10_acik as Q
    import altin_10dk as D
    SP = 0.0001; N = len(A.days); S = {}
    def add(label, fn):
        S[label] = series(A, [(di, fn(di)) for di in range(N)], label); print(label, len(S[label]), flush=True)
    add('22 Altin Hedef 400', lambda di: first(A.one(di, 'sinyal', 0.0015, SP, E=200.0, target=400.0)))
    add('23 Altin Kisa Hedef', lambda di: first(K.one(di, 0.0015, SP, 200.0)))
    pnl, nn, ok = HZ.run(HZ.dir_tr, 3.0, 2.0, 100.0, 0, SP)
    S['24 Altin Hizli Kar'] = series(A, [(di, pnl[di]) for di in range(N) if ok[di]], '24 Altin Hizli Kar')
    add('25 Altin Islem 50', lambda di: first(F.day(di, 0.002, SP, 200.0, 'sinyal')))
    add('26 Altin 10 Islem', lambda di: first(Z.day(di, 20.0, 20.0, 0.002, SP, 'hemen', 10)))
    add('27 Cok Islem 60 (altin)', lambda di: first(Z.day(di, 10.0, 10.0, 0.001, SP, 'hemen0', 200, 200.0, 197.0)))
    add('28 Bol Islem Zarar 30 (altin)', lambda di: first(Z.day(di, 10.0, 10.0, 0.002, SP, 'hemen0', 200, 200.0, 30.0)))
    add('36 Altin Trend Kar', lambda di: first(B.day(di, 'trend', 20.0, 20.0, 0.005, 60.0, SP)))
    sig = Q.signals(np.random.default_rng(5))
    R = Q.run(sig['mom15'], 2.0, 60.0); S['37 Altin 10 Islem'] = series(A, [(int(d), g) for d, g, n in R], '37 Altin 10 Islem')
    R, di = D.run_bot(D.rules()['ema20/50']); S['38 Altin 10dk Yon'] = series(A, [(int(d), g) for d, g, n in R], '38 Altin 10dk Yon')
    pd.DataFrame(S).to_csv(os.path.join(OUT, 'gun_xau.csv'))

if MODE == 'BTC':
    import altin_400 as A
    import btc_10
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    import altin_10 as Z
    Z.MINQ = 0.01
    import altin_kisa as K
    import kucuk_kar as KK
    import hemen as HM
    SP = 0.000136; N = len(A.days); S = {}
    def add(label, fn):
        S[label] = series(A, [(di, fn(di)) for di in range(N)], label); print(label, len(S[label]), flush=True)
    add('09 Hedef Avcisi (+400)', lambda di: first(K.one(di, 0.005, SP, 400.0)))
    add('32/33 Hedef 300', lambda di: first(K.one(di, 0.005, SP, 300.0)))
    add('26 Altin 10 Islem (BTC)', lambda di: first(Z.day(di, 20.0, 20.0, 0.002, SP, 'hemen', 10)))
    add('27 Cok Islem 60 (BTC)', lambda di: first(Z.day(di, 10.0, 10.0, 0.001, SP, 'hemen0', 200, 200.0, 197.0)))
    add('28 Bol Islem Zarar 30 (BTC)', lambda di: first(Z.day(di, 10.0, 10.0, 0.002, SP, 'hemen0', 200, 200.0, 30.0)))
    add('34 Kucuk Kar', lambda di: first(KK.day(di, 10.0, 10.0, 0.005, 50.0, 'trend')))
    add('35 Hemen Kucuk Kar', lambda di: first(HM.day(di, 5.0, 5.0, 0.005, 30.0, 5, 29)))
    # 31 Dakika 1000: her 1 dk mum onceki mum yonunde, 0.01 lot, gun +200 / -100 $ olunca durur
    M = A.M; o, c = M.o.values, M.c.values; r = (c - o) / o
    prev = np.r_[0, np.sign(c[:-1] - o[:-1])]; prev[prev == 0] = 1
    pl = 0.01 * 47000.0 * (prev * r - SP)
    R31 = []
    for di in range(N):
        j0, j1 = A.D0[di], np.searchsorted(A.t1, (A.days[di] + pd.Timedelta(hours=29)).value)
        if j1 - j0 < 60: continue
        cum = np.cumsum(pl[j0:j1]); hit = np.where((cum <= -100.0) | (cum >= 200.0))[0]
        R31.append((di, cum[hit[0]] if len(hit) else cum[-1]))
    S['31 Dakika 1000'] = series(A, R31, '31 Dakika 1000')
    # surum 18 ailesi: kapanan islemler (coklu_hesap.py), gun = islemin kapandigi gun
    from coklu_hesap import trades, combo
    T2 = {s: trades(s, 2) for s in ('BTCUSDT', 'ETHUSDT')}; T9 = {s: trades(s, 9) for s in ('BTCUSDT', 'ETHUSDT')}
    cost = {'BTCUSDT': 0.000136, 'ETHUSDT': 0.0003}
    days = pd.date_range('2022-03-01', '2026-12-10', freq='D')
    for label, T, n in (('18 Rejim Kollar (BTC)', T2, {'BTCUSDT': 470}),
                        ('21 Coklu Sembol (BTC+ETH)', T2, {'BTCUSDT': 470, 'ETHUSDT': 235}),
                        ('29 Bol Islem Rejim (BTC+ETH)', {'BTCUSDT': T2['BTCUSDT'], 'ETHUSDT': T9['ETHUSDT']}, {'BTCUSDT': 470, 'ETHUSDT': 150}),
                        ('30 Sinirsiz Rejim (BTC+ETH)', T9, {'BTCUSDT': 470, 'ETHUSDT': 150})):
        x = combo(T, n, cost)
        S[label] = x.resample('D').sum().reindex(days, fill_value=0.0).rename(label); print(label, flush=True)
    pd.DataFrame(S).to_csv(os.path.join(OUT, 'gun_btc.csv'))

if MODE == 'ozet':
    rows = []
    for sym, f in (('ALTIN', 'gun_xau.csv'), ('BTC', 'gun_btc.csv')):
        G = pd.read_csv(os.path.join(OUT, f), index_col=0, parse_dates=True)
        for col in G.columns:
            g = G[col].dropna(); dec = g.index >= '2026-12-01'; gg = g[~dec]
            a = gg[gg.index.year <= 2024]; b = gg[gg.index.year >= 2025]
            lose = (gg < -0.005).astype(int).values; st = mx = 0
            for x in lose: st = st + 1 if x else 0; mx = max(mx, st)
            v = gg.values; fin = []
            for s0 in range(0, len(v) - 22, 11):            # 22 islem gunu, 200 $, para eklemeden / cekmeden
                E = 200.0
                for x in v[s0:s0 + 22]:
                    E += x
                    if E <= 0: E = 0.0; break
                fin.append(E)
            fin = np.array(fin)
            rows.append(dict(bot=col, sembol=sym, gun=len(gg), kazancli=100 * (gg > 0.005).mean(), zararli=100 * (gg < -0.005).mean(),
                             seri=mx, ay_medyan=np.median(fin), ay_biten=100 * (fin <= 20).mean(),
                             ort_a=a.mean(), ort_b=b.mean(), kazanc_ort=gg[gg > 0.005].mean(), zarar_ort=gg[gg < -0.005].mean(),
                             en_kotu=gg.min(), yil_arti=sum(gg[gg.index.year == y].sum() > 0 for y in range(2022, 2027)),
                             aralik=g[dec].sum(), aralik_k=int((g[dec] > 0.005).sum()), aralik_n=int(dec.sum())))
    df = pd.DataFrame(rows)
    df['iyi'] = (df.ort_a > 0) & (df.ort_b > 0)
    df = df.sort_values(['iyi', 'kazancli'], ascending=[False, False])
    df.to_csv(os.path.join(HERE, 'en_iyi_gun.csv'), index=False, float_format='%.3f')
    print(f'{"bot":>30} {"sembol":>5} | kazancli | zararli | ort gun 2022-24 / 2025-26 | kazancli ort / zararli ort | en kotu | arti yil | '
          f'en uzun zarar serisi | 200 $ 1 ay: medyan / biten | 1-10 Ara')
    for _, r in df.iterrows():
        print(f'{r.bot:>30} {r.sembol:>5} | %{r.kazancli:5.1f} | %{r.zararli:5.1f} | {r.ort_a:+8.2f} / {r.ort_b:+8.2f} $ | {r.kazanc_ort:+7.2f} / {r.zarar_ort:+7.2f} $ | '
              f'{r.en_kotu:+7.1f} | {r.yil_arti}/5 | {r.seri:3d} gun | {r.ay_medyan:5.0f} $ / %{r.ay_biten:4.1f} | {r.aralik:+6.1f} $ ({r.aralik_k}/{r.aralik_n}) {"IYI" if r.iyi else ""}')
