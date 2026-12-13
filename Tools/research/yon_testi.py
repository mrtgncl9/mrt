"""Istek (13 Aralik 2026): "Yon yanlis giriyor, yon konusu gelistir".
Surum 32 (BTC, gunde tek islem, stop %0.5, stopta kasa gider, TP tam +300 $) icin YON kurallari karsilastirmasi.
200 $ hesap, hedef +300 (TP ~%0.76), spread %0.0136, hafta sonu dahil, gun 05:00 UTC (TR 08:00), islem en gec 20:45 UTC.
Adil oyunda (yon tahmini yok) hedef gunu ~ %39.6. Bir kural bunun belirgin ustune cikmiyorsa yonu bilmiyor demektir.
SECIM 2022-24 (ortalama gun $), TEST 2025-26, gorulmemis 1-10 Aralik 2026.
Veri: BTC1M ortam degiskeni = BTCUSDT 1 dk pkl."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import walk2, one as one32

SP = 0.000136; P = 0.005; TG = 300.0; E = 200.0; RES = 3.0


def trade(di, j, pos, ep=None):
    jend = A.D1[di]
    if pos == 0 or j >= jend - 1: return 0.0, 0
    if ep is None: ep = A.o1[j]
    risk = E - RES; d = P * ep
    oz = risk / (d + ep * SP); tpd = (TG + oz * ep * SP) / oz
    xp, res, _ = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * d, ep + pos * tpd)
    return max(-E, oz * pos * (xp - ep) - oz * ep * SP), 1


def asof(series, label_shift, T):
    """T anindan once KAPANMIS son barin degeri (bar etiketi + sure <= T)."""
    idx = series.index + label_shift
    k = idx.searchsorted(T, 'right') - 1
    return series.values[k] if k >= 0 else np.nan


def build():
    M = A.M
    H1 = M.c.resample('1h').last().dropna()
    H4 = M.c.resample('4h').last().dropna()
    D1 = M.c.resample('1D').last().dropna()
    f = {}
    f['h1'] = np.sign(H1 - H1.ewm(span=50, adjust=False).mean())
    f['h1_20'] = np.sign(H1 - H1.ewm(span=20, adjust=False).mean())
    f['h4'] = np.sign(H4 - H4.ewm(span=50, adjust=False).mean())
    f['d1'] = np.sign(D1 - D1.ewm(span=20, adjust=False).mean())
    dl = np.log(H1).diff()
    up = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    f['rsi'] = 100 - 100 / (1 + up / dn)
    mid = H1.rolling(50).mean(); sd = H1.rolling(50).std()
    f['bbz'] = (H1 - mid) / sd
    sh = {'h1': pd.Timedelta(hours=1), 'h1_20': pd.Timedelta(hours=1), 'rsi': pd.Timedelta(hours=1), 'bbz': pd.Timedelta(hours=1),
          'h4': pd.Timedelta(hours=4), 'd1': pd.Timedelta(days=1)}
    rows = []
    for di, d in enumerate(A.days):
        T = d + pd.Timedelta(hours=5); j = A.D0[di]
        r = {k: asof(f[k], sh[k], T) for k in f}
        p0 = A.o1[j] if j < len(A.o1) else np.nan
        j24 = np.searchsorted(A.t1, (T - pd.Timedelta(hours=24)).value); j7 = np.searchsorted(A.t1, (T - pd.Timedelta(days=7)).value)
        r['m24'] = np.sign(p0 - A.o1[j24]); r['m7'] = np.sign(p0 - A.o1[j7])
        ja = np.searchsorted(A.t1, d.value)
        r['asia_hi'] = A.h1[ja:j].max() if j > ja else np.nan; r['asia_lo'] = A.l1[ja:j].min() if j > ja else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def breakout(di, lvl_up, lvl_dn, fade):
    """Gun icinde ilk kirilan seviyede gir (stop emri). fade: ters yone gir."""
    j, jend = A.D0[di], A.D1[di]
    hu = np.where(A.h1[j:jend] >= lvl_up)[0]; ld = np.where(A.l1[j:jend] <= lvl_dn)[0]
    ku = hu[0] if len(hu) else 10 ** 9; kd = ld[0] if len(ld) else 10 ** 9
    if ku == kd: return 0.0, 0
    if ku < kd: k = j + ku; pos = 1; ep = max(lvl_up, A.o1[k])
    else: k = j + kd; pos = -1; ep = min(lvl_dn, A.o1[k])
    if fade: pos = -pos
    return trade(di, k + 1, pos, ep)


def s32_entry(di, wait_h=3):
    """Surum 32 / altin_kisa.one ile ayni giris: 3 saat icinde M15 sinyali, yoksa H1 trend."""
    j, jend = A.D0[di], A.D1[di]
    k = A.K0[di]; pos = 0; tlim = A.t1[j] + int(wait_h * 3600e9)
    while k < len(A.i15) - 1 and A.i15[k] + 15 * 60e9 <= tlim:
        if A.sigA[k] != 0 or A.sigB[k] != 0:
            pos = A.sigA[k] if A.sigA[k] != 0 else A.sigB[k]; j = np.searchsorted(A.t1, A.i15[k] + int(15 * 60e9)); break
        k += 1
    if pos == 0:
        j = np.searchsorted(A.t1, tlim); kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = A.tr15[kk] or 1
    return (None, 0) if j >= jend else (j, int(pos))


def rule(name, di, F):
    j = A.D0[di]; r = F.iloc[di]
    if name == 'surum32': x = one32(di, P, SP, TG, E=E); return (x[0], 1) if x is not None else (0.0, 0)
    if name == 'h1': return trade(di, j, int(r.h1))
    if name == 'h1_ters': return trade(di, j, -int(r.h1))
    if name == 'h1_ema20': return trade(di, j, int(r.h1_20))
    if name == 'h4': return trade(di, j, int(r.h4))
    if name == 'd1': return trade(di, j, int(r.d1))
    if name == 'd1_ters': return trade(di, j, -int(r.d1))
    if name == 'dun': return trade(di, j, int(r.m24))
    if name == 'dun_ters': return trade(di, j, -int(r.m24))
    if name == 'hafta': return trade(di, j, int(r.m7))
    if name == 'hafta_ters': return trade(di, j, -int(r.m7))
    if name == 'rsi_ters': return trade(di, j, 1 if r.rsi < 50 else -1)
    if name == 'bb_ters': return trade(di, j, 1 if r.bbz < 0 else -1)
    if name == 'uc_uyum':                                   # H1, H4, D1 ayni yondeyse gir, degilse o gun islem yok
        return trade(di, j, int(r.h1)) if r.h1 == r.h4 == r.d1 != 0 else (0.0, 0)
    if name == 'uc_uyum_ters':
        return trade(di, j, -int(r.h1)) if r.h1 == r.h4 == r.d1 != 0 else (0.0, 0)
    if name.startswith('kirilim') or name.startswith('kirilim_ters'):
        q = float(name.split('_')[-1]) / 100; p0 = A.o1[j]
        return breakout(di, p0 * (1 + q), p0 * (1 - q), 'ters' in name)
    if name in ('asya', 'asya_ters'):
        if np.isnan(r.asia_hi): return 0.0, 0
        return breakout(di, r.asia_hi, r.asia_lo, name == 'asya_ters')
    if name in ('s32_h4', 's32_d1', 's32_h4d1'):            # surum 32 yonu; ust zaman dilimi ters ise o gun islem yok
        jj, pos = s32_entry(di)
        if jj is None: return 0.0, 0
        if 'h4' in name and r.h4 != pos: return 0.0, 0
        if 'd1' in name and r.d1 != pos: return 0.0, 0
        return trade(di, jj, pos)
    if name == 'oy':                                        # H1, H4, D1 cogunluk oyu
        v = int(np.sign((r.h1 or 0) + (r.h4 or 0) + (r.d1 or 0))) or int(r.h1) or 1
        return trade(di, j, v)
    if name == 'trend_kirilim_0.2':                         # sadece H1 trend yonundeki %0.2 kirilimda gir
        pos = int(r.h1) or 1; p0 = A.o1[j]; jend = A.D1[di]
        lv = p0 * (1 + pos * 0.002)
        hit = np.where(A.h1[j:jend] >= lv)[0] if pos > 0 else np.where(A.l1[j:jend] <= lv)[0]
        if not len(hit): return 0.0, 0
        k = j + hit[0]; ep = max(lv, A.o1[k]) if pos > 0 else min(lv, A.o1[k])
        return trade(di, k + 1, pos, ep)
    raise ValueError(name)


RULES = ['surum32', 'h1', 'h1_ters', 'h1_ema20', 'h4', 'd1', 'd1_ters', 'dun', 'dun_ters', 'hafta', 'hafta_ters',
         'rsi_ters', 'bb_ters', 'uc_uyum', 'uc_uyum_ters', 'kirilim_0.2', 'kirilim_0.4', 'kirilim_ters_0.2', 'kirilim_ters_0.4',
         'asya', 'asya_ters', 's32_h4', 's32_d1', 's32_h4d1', 'oy', 'trend_kirilim_0.2']

if __name__ == '__main__':
    btc_10.set_days(True)
    A.K0 = np.array([np.searchsorted(A.i15, (d + pd.Timedelta(hours=5)).value) for d in A.days])
    F = build()
    ok = np.array([A.D1[i] - A.D0[i] >= 60 for i in range(len(A.days))])
    sel = ok & (A.yrs <= 2024); tst = ok & (A.yrs >= 2025) & ~A.dec; dec = ok & A.dec
    rng = np.random.default_rng(7)
    rnd = np.array([[trade(di, A.D0[di], 1 if rng.random() < 0.5 else -1)[0] if ok[di] else 0.0 for di in range(len(A.days))] for _ in range(20)])
    print(f'gun: secim {sel.sum()}, test {tst.sum()}, Aralik {dec.sum()} | teori hedef gunu %{100 * (E - RES) / (E - RES + TG):.1f}')
    print(f'{"kural":>16} | 2022-24: hedef% / ort gun / islem gun% | 2025-26: hedef% / ort gun | 1-10 Ara')
    print(f'{"rastgele(20x)":>16} | %{100 * (rnd[:, sel] >= TG - 1).mean():4.1f} / {rnd[:, sel].mean():+6.1f} $ / %100 | '
          f'%{100 * (rnd[:, tst] >= TG - 1).mean():4.1f} / {rnd[:, tst].mean():+6.1f} $ | {rnd[:, dec].sum(1).mean():+5.0f} $', flush=True)
    out = {}
    for nm in RULES:
        R = np.array([rule(nm, di, F) if ok[di] else (0.0, 0) for di in range(len(A.days))]); g = R[:, 0]; t = R[:, 1] > 0
        out[nm] = g
        print(f'{nm:>16} | %{100 * (g[sel] >= TG - 1).mean():4.1f} / {g[sel].mean():+6.1f} $ / %{100 * t[sel].mean():3.0f} | '
              f'%{100 * (g[tst] >= TG - 1).mean():4.1f} / {g[tst].mean():+6.1f} $ | {g[dec].sum():+5.0f} $ ({int((g[dec] >= TG - 1).sum())}/{dec.sum()})', flush=True)
    best = max((k for k in RULES if k != 'surum32'), key=lambda k: out[k][sel].mean())
    g = out[best]
    print(f'\nSECILEN (2022-24 ortalama gun): {best} | 2025-26 ort gun {g[tst].mean():+.1f} $ (surum32 {out["surum32"][tst].mean():+.1f} $)')
    allm = ok & ~A.dec
    print('Tum donem (2022-02 .. 2026-11) ortalama gun, en iyi 6:',
          ', '.join(f'{k} {out[k][allm].mean():+.1f} $' for k in sorted(RULES, key=lambda k: -out[k][allm].mean())[:6]),
          f'| rastgele {rnd[:, allm].mean():+.1f} $')
