"""Istek (12 Aralik 2026): "Altinda gunluk 400 kazanirsak olur". Surum 9 (Hedef Avcisi) mantigi altinda:
gunde TEK islem, stopta kasanin tamami (eksi 3 $), TP tam +400 $ (spread dahil). Gun 05:00 UTC (TR 08:00) baslar,
acik islem 20:45 UTC'de (TR 23:45, altinin gunluk kapanisindan once, swap yok) kapanir. Hafta sonu islem yok.
Giris: (a) surum 7 sinyali (M15 40 mum kirilimi H1 EMA50 yonunde ya da M15 hizli hareket), 3 saat icinde yoksa H1 trend
yonunde; (b) 05:00'te hemen H1 trend yonunde; (c) rastgele yon (kontrol). Stop mesafesi fiyatin %'si.
Teori: adil oyunda 200 $'in ayni gun 600 $ olma sansi her yontemle en fazla 197/597 = %33.
SECIM (onceden): 2022-2024'te spread %0.01'de +400 orani en yuksek ayar; 2025, 2026 ve 1-10 Aralik 2026 test.
Veri: BTC1M ortam degiskeni = altin 1 dk pkl (o, h, l, c)."""
import os, sys
import numpy as np, pandas as pd
from numba import njit
M = pd.read_pickle(os.environ['BTC1M'])
o1, h1, l1, c1 = (M[k].values for k in 'ohlc'); t1 = M.index.values.astype('datetime64[ns]').astype('int64')
m15 = M.resample('15min').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last'}).dropna()
c15 = m15.c.values; h15 = m15.h.values; l15 = m15.l.values; i15 = m15.index.values.astype('datetime64[ns]').astype('int64')
H = M.c.resample('1h').last().dropna(); ema = H.ewm(span=50, adjust=False).mean()
trend_h = np.sign(H - ema)                                  # H1 kapanisinda
# her M15 bari icin son KAPANMIS H1 trendi (H1 bar etiketi + 1 saat <= M15 kapanisi)
th = pd.Series(trend_h.values, index=H.index + pd.Timedelta(hours=1))
tr15 = th.reindex(m15.index + pd.Timedelta(minutes=15), method='ffill').fillna(0).values.astype(np.int64)
hh = np.roll(pd.Series(h15).rolling(40).max().values, 1); ll = np.roll(pd.Series(l15).rolling(40).min().values, 1)
sigA = np.where((c15 > hh) & (tr15 > 0), 1, np.where((c15 < ll) & (tr15 < 0), -1, 0))
r = np.log(c15 / np.roll(c15, 1)); sd = pd.Series(r).rolling(30 * 92).std().values
sigB = np.nan_to_num(np.where(r > 3 * sd, 1, np.where(r < -3 * sd, -1, 0))).astype(int); sigB[:31 * 92] = 0

@njit(cache=True)
def walk(o, h, l, j, jend, pos, sl, tp):
    for k in range(j, jend):
        if pos == 1:
            if o[k] <= sl: return o[k], -1
            if l[k] <= sl: return sl, -1
            if o[k] >= tp: return o[k], 1
            if h[k] >= tp: return tp, 1
        else:
            if o[k] >= sl: return o[k], -1
            if h[k] >= sl: return sl, -1
            if o[k] <= tp: return o[k], 1
            if l[k] <= tp: return tp, 1
    return o[jend - 1], 0

days = [d for d in pd.date_range('2022-02-01', '2026-12-10', freq='D') if d.dayofweek < 5]
D0 = np.array([np.searchsorted(t1, (d + pd.Timedelta(hours=5)).value) for d in days])
D1 = np.array([np.searchsorted(t1, (d + pd.Timedelta(hours=20, minutes=45)).value) for d in days])
K0 = np.array([np.searchsorted(i15, (d + pd.Timedelta(hours=5)).value) for d in days])
yrs = np.array([d.year for d in days]); dec = np.array([d >= pd.Timestamp('2026-12-01') for d in days])

def one(di, mode, p, spread, E=200.0, target=400.0, reserve=3.0, wait_h=3, rng=None):
    j, jend = D0[di], D1[di]
    if jend - j < 60: return None                         # tatil / veri yok
    if mode == 'rastgele': pos = 1 if rng.random() < 0.5 else -1
    else:
        k = K0[di]; pos = 0
        if mode == 'sinyal':
            tlim = t1[j] + int(wait_h * 3600e9)
            while k < len(i15) - 1 and i15[k] + 15 * 60e9 <= tlim:
                if sigA[k] != 0 or sigB[k] != 0:
                    pos = sigA[k] if sigA[k] != 0 else sigB[k]; j = np.searchsorted(t1, i15[k] + int(15 * 60e9)); break
                k += 1
            if pos == 0: j = np.searchsorted(t1, tlim)
        if pos == 0:
            kk = max(0, np.searchsorted(i15, t1[j], 'right') - 1); pos = tr15[kk] or 1
    if j >= jend: return None
    ep = o1[j]; risk = E - reserve; d = p * ep
    oz = risk / (d + ep * spread)                        # ons (0.01 lot = 1 ons)
    tpd = (target + oz * ep * spread) / oz
    xp, res = walk(o1, h1, l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
    pnl = oz * pos * (xp - ep) - oz * ep * spread
    return max(-E, pnl), res, oz / 100.0

def evaluate(mode, p, spread, seed=0):
    rng = np.random.default_rng(seed); out = []
    for di in range(len(days)):
        x = one(di, mode, p, spread, rng=rng)
        out.append((di, *x) if x is not None else None)
    out = [x for x in out if x is not None]
    di = np.array([x[0] for x in out]); pnl = np.array([x[1] for x in out]); lot = np.array([x[3] for x in out])
    return di, pnl, lot

def rates(di, pnl, mask):
    m = mask[di]; w = pnl[m] >= 400 - 1e-6; b = pnl[m] <= -190
    return 100 * w.mean(), 100 * b.mean(), pnl[m].mean(), m.sum()

if __name__ == '__main__' and len(sys.argv) == 1:
    sel = (yrs >= 2022) & (yrs <= 2024)
    print(f'{len(days)} hafta ici gun (2022-02 .. 2026-12-10)\n')
    print(f'{"giris":>8} {"stop%":>5} {"spread%":>7} | 2022-24: +400 / -200 / ort | 2025: +400 / -200 | 2026: +400 / -200 | lot medyan')
    best = None
    for mode in ('sinyal', 'trend', 'rastgele'):
        for p in (0.001, 0.0015, 0.002, 0.003, 0.004):
            for sp in (0.00005, 0.0001, 0.0002):
                di, pnl, lot = evaluate(mode, p, sp)
                a = rates(di, pnl, sel); b = rates(di, pnl, (yrs == 2025)); c = rates(di, pnl, (yrs == 2026) & ~dec)
                print(f'{mode:>8} {p * 100:5.2f} {sp * 100:7.3f} | %{a[0]:4.1f} / %{a[1]:4.1f} / {a[2]:+6.1f}$ | %{b[0]:4.1f} / %{b[1]:4.1f} | %{c[0]:4.1f} / %{c[1]:4.1f} | {np.median(lot):.2f}', flush=True)
                if sp == 0.0001 and mode != 'rastgele' and (best is None or a[0] > best[0]): best = (a[0], mode, p)
    print('\nSECILEN (2022-24, spread %0.01):', best)

def detail(mode='sinyal', p=0.0015):
    """Secilen ayar: yillar, spreadler, 1-10 Aralik gun gun, gercek 200 $ hesap (para eklenmez, EA gibi her gun tum kasa)."""
    for sp in (0.00005, 0.0001, 0.0002):
        di, pnl, lot = evaluate(mode, p, sp)
        yy = ' | '.join(f'{y}: %{rates(di, pnl, (yrs == y) & ~dec)[0]:4.1f}/%{rates(di, pnl, (yrs == y) & ~dec)[1]:4.1f}' for y in range(2022, 2027))
        a = rates(di, pnl, ~dec)
        print(f'spread %{sp * 100:.3f}: +400 %{a[0]:.1f}, 200$ biten %{a[1]:.1f}, arada %{100 - a[0] - a[1]:.1f}, her sabah 200$ ile ort gun {a[2]:+.1f} $ | {yy}')
    di, pnl, lot = evaluate(mode, p, 0.0001)
    print('\n1-10 Aralik 2026 (gorulmemis), spread %0.01, her sabah 200 $:')
    for k in np.where(dec[di])[0]:
        print(f'  {days[di[k]].date()} {pnl[k]:+7.1f} $  lot {lot[k]:.2f}')
    m = dec[di]; print(f'  toplam {pnl[m].sum():+.0f} $, +400 gun {(pnl[m] >= 399).sum()}/{m.sum()}')
    # gercek hesap: 200 $ baslar, her gun tum kasa riske (EA varsayilani), hedef gun basi + 400 $; 20 islem gunu
    starts = [i for i in range(len(days)) if not dec[i] and i + 20 < len(days) and not dec[i + 20]]
    surv, mx, fin, first = [], [], [], []
    for s in starts[::2]:
        E = 200.0; best = E; n = 0
        for t in range(s, s + 20):
            x = one(t, mode, p, 0.0001, E=E)
            if x is None: continue
            E = max(0.0, E + x[0]); n += 1; best = max(best, E)
            if E < 5: break
        surv.append(n if E < 5 else 99); mx.append(best); fin.append(E); first.append(n)
    surv = np.array(surv); mx = np.array(mx); fin = np.array(fin)
    print(f'\nGercek 200 $ hesap ({len(fin)} baslangic, 20 islem gunu, para eklenmez, her gun tum kasa):')
    print(f'  ilk gun biten %{100 * (surv == 1).mean():.0f} | 20 gun sonunda hesap duran %{100 * (fin >= 5).mean():.1f} | son medyan {np.median(fin):.0f} $')
    for th in (600, 1000, 2000, 5000):
        print(f'  en az bir kez {th} $ ve ustu goren %{100 * (mx >= th - 1).mean():.1f}')

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'detay':
    detail()

def account(cap=None, n_days=20, mode='sinyal', p=0.0015, sp=0.0001):
    """Gercek 200 $ hesap, para eklenmez. cap=None: her gun tum kasa (surum 9); cap=200: her gun en fazla 200 $ risk, kalan kasada."""
    starts = [i for i in range(len(days)) if not dec[i] and i + n_days < len(days) and not dec[i + n_days]]
    fin, mx = [], []
    for s in starts[::2]:
        E = 200.0; best = E
        for t in range(s, s + n_days):
            x = one(t, mode, p, sp, E=E if cap is None else min(E, cap))
            if x is None: continue
            E = max(0.0, E + x[0]); best = max(best, E)
            if E < 5: break
        fin.append(E); mx.append(best)
    fin = np.array(fin); mx = np.array(mx)
    return fin, mx

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'hesap':
    for cap in (None, 200.0):
        for nd in (5, 20, 60):
            fin, mx = account(cap, nd)
            print(f'{"tum kasa" if cap is None else "en fazla 200 $ risk"} {nd:2d} islem gunu: hesap duran %{100 * (fin >= 5).mean():4.1f}, '
                  f'200 $ ustunde %{100 * (fin > 200).mean():4.1f}, son medyan {np.median(fin):5.0f} $, ortalama {fin.mean():5.0f} $, '
                  f'en az bir kez 1000 $ %{100 * (mx >= 999).mean():4.1f}', flush=True)
