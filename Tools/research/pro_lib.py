"""PROFESYONEL ARASTIRMA KUTUPHANESI (15 Aralik 2026). Altin 1 dk veri (BTC1M ortam degiskeni, o/h/l/c, UTC = Exness sunucu saati).
- load(): 2022+ veri, New York yerel saati, islem gunu (NY 17:00 kapanisi), yil.
- sim(): tek pozisyon (ust uste binmez), stop + hedef + en gec cikis; giris sonraki mum acilisi; dakika ici yol yukselen mumda
  acilis -> dip -> tepe -> kapanis, dusen mumda acilis -> tepe -> dip -> kapanis; ayni noktada stop ve hedef ise once stop.
  Maliyet: spread (fiyat x sp) her islemde bir kez. Donus: islem listesi (giris indeksi, yon, kar (fiyat $), R).
- stats(): yil yil ve donem (2022-24 secim / 2025 dogrulama / 2026 son test) ozet."""
import os, numpy as np, pandas as pd
from numba import njit

SP = 0.000054          # panel spreadi: 3 700 $'da 0.20 $, 4 900 $'da 0.26 $
SP2 = 0.0001           # zor spread: 3 700 $'da 0.37 $


def load(start='2021-12-01'):
    M = pd.read_pickle(os.environ['BTC1M'])
    M = M[M.index >= start]
    t = M.index
    ny = t.tz_localize('UTC').tz_convert('America/New_York')
    nyh = (ny.hour * 60 + ny.minute).values                        # NY dakika (0..1439)
    tday = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)   # islem gunu: NY 17:00'da baslar
    D = dict(o=M.o.values.astype(np.float64), h=M.h.values.astype(np.float64), l=M.l.values.astype(np.float64),
             c=M.c.values.astype(np.float64), t=t, nym=nyh.astype(np.int64), utcm=(t.hour * 60 + t.minute).values.astype(np.int64),
             tday=tday, year=t.year.values.astype(np.int64), dow=ny.dayofweek.values.astype(np.int64))
    dn = pd.factorize(tday)[0].astype(np.int64)
    D['dn'] = dn
    gap = np.r_[True, np.diff(t.values).astype('timedelta64[m]').astype(np.int64) > 10]
    D['gap'] = gap
    return D


@njit(cache=True)
def sim(o, h, l, c, ek, ed, esl, etp, eend, sp):
    """ek: giris sinyal indeksi (giris ek+1 acilisi), ed: yon +1/-1, esl/etp: stop/hedef mesafesi (fiyat $; <= 0 yok),
    eend: en gec cikis indeksi (o mumun kapanisi). Sinyaller sirali olmali."""
    n = len(c); m = len(ek)
    rk = np.empty(m, np.int64); rd = np.empty(m, np.int64); rp = np.empty(m); rr = np.empty(m); rx = np.empty(m, np.int64)
    cnt = 0; busy = -1
    pts = np.empty(4)
    for i in range(m):
        k = ek[i]
        if k <= busy or k + 1 >= n: continue
        d = ed[i]; e = o[k + 1]; sl = esl[i]; tp = etp[i]; end = eend[i]
        if end >= n: end = n - 1
        cost = e * sp
        slp = e - d * sl if sl > 0 else -1.0
        tpp = e + d * tp if tp > 0 else -1.0
        res = 0.0; x = end; done = False
        for j in range(k + 1, end + 1):
            pts[0] = o[j]
            if c[j] >= o[j]:
                pts[1] = l[j]; pts[2] = h[j]
            else:
                pts[1] = h[j]; pts[2] = l[j]
            pts[3] = c[j]
            for q in range(4):
                p = pts[q]
                if sl > 0 and ((d > 0 and p <= slp) or (d < 0 and p >= slp)):
                    res = (p - e) * d if q == 0 else -sl; x = j; done = True; break
                if tp > 0 and ((d > 0 and p >= tpp) or (d < 0 and p <= tpp)):
                    res = (p - e) * d if q == 0 else tp; x = j; done = True; break
            if done: break
        if not done:
            res = (c[end] - e) * d; x = end
        res -= cost
        rk[cnt] = k; rd[cnt] = d; rp[cnt] = res; rr[cnt] = res / sl if sl > 0 else res / (e * 0.001); rx[cnt] = x
        cnt += 1; busy = x
    return rk[:cnt], rd[:cnt], rp[:cnt], rr[:cnt], rx[:cnt]


def periods(year):
    return np.where(year <= 2024, 'A', np.where(year == 2025, 'B', 'C'))


def stats(D, res, name=''):
    """Donem ozetleri: A = 2022-24 (secim), B = 2025 (dogrulama), C = 2026 (son test). kar bp = fiyatin on binde biri."""
    rk, rd, rp, rr, rx = res
    out = dict(ad=name)
    if len(rk) == 0:
        return out
    yr = D['year'][rk]; px = D['c'][rk]
    bp = rp / px * 1e4                                                  # baz puan (spread dahil)
    ndays = {p: len(np.unique(D['dn'][(periods(D['year']) == p)])) for p in 'ABC'}
    pr = periods(yr)
    for p in 'ABC':
        m = pr == p
        nt = m.sum()
        out[f'{p}_islem_gun'] = nt / max(ndays[p], 1)
        out[f'{p}_kazan'] = (rp[m] > 0).mean() if nt else np.nan
        out[f'{p}_ortR'] = rr[m].mean() if nt else np.nan
        out[f'{p}_bp_islem'] = bp[m].mean() if nt else np.nan
        out[f'{p}_bp_gun'] = bp[m].sum() / max(ndays[p], 1)
        g = rp[m][rp[m] > 0].sum(); ls = -rp[m][rp[m] < 0].sum()
        out[f'{p}_pf'] = g / ls if ls > 0 else np.nan
    for y in range(2022, 2027):
        m = yr == y
        out[f'y{y}'] = bp[m].sum()                                     # yil toplam bp (1 ons basina)
    return out
