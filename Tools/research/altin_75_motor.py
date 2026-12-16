"""SURUM 75 ARASTIRMA MOTORU (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py), BTC1M ortam degiskeni.
Gun = NY 17:00 - 17:00 (TR 01:00 - 01:00, kis). sm = gun basindan dakika (NY 17:00 = 0).
Dakika ici yol: yukselen mum acilis -> dip -> tepe -> kapanis, dusen mum acilis -> tepe -> dip -> kapanis.
Islem sonucu net fiyat $ (0.01 lot = 1 ons = 1 $): hedef = m x stop, stop = -stop; spread (fiyat x sp) seviyelere eklenir.
Cikis: NY 16:55 (sm 1435) mumunun acilisi ya da 30 dk+ veri boslugu oncesi kapanis.
  s1_run(): gun acilisi +- K x dunku aralik kirilimi (Williams), istege bagli basabas ve iz suren stop, giris saati siniri.
  orb_run(): seans acilis araligi kirilimi (aralik [T0, T0+L), kirilim T0+L'den Tcut'a), stop = f x aralik genisligi."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P

EXIT_S = (1015 - 1020) % 1440        # NY 16:55
LAST_S = (990 - 1020) % 1440         # NY 16:30 son giris


def ny2sm(hh, mm=0):
    return (hh * 60 + mm - 1020) % 1440


@njit(cache=True)
def walk(o, h, l, c, tmin, sm, j0, q0, e, d, s, m, cost, be, ta, td, exit_s):
    """j0 mumunun q0 noktasinda e fiyatindan d yonunde giris. s stop (fiyat $), m hedef carpani (0 = hedef yok),
    be: kar be x s olunca stop girise (net 0), ta/td: kar ta x s olunca stop = en iyi - td x s. Donus (net $, kod +1/-1/0, cikis j)."""
    n = len(c)
    TPL = m * s + cost if m > 0 else 1e18
    sf = -(s - cost)
    mx = -1e18
    j = j0
    while True:
        if j > j0 and sm[j] >= exit_s:
            return (o[j] - e) * d - cost, 0, j
        if c[j] >= o[j]:
            p1 = l[j]; p2 = h[j]
        else:
            p1 = h[j]; p2 = l[j]
        for q in range(4):
            if j == j0 and q <= q0:
                continue
            if q == 0: p = o[j]
            elif q == 1: p = p1
            elif q == 2: p = p2
            else: p = c[j]
            fav = (p - e) * d
            if fav <= sf:
                if q == 0: return fav - cost, -1, j
                return sf - cost, (-1 if sf < 0 else 2), j
            if fav >= TPL:
                if q == 0: return fav - cost, 1, j
                return TPL - cost, 1, j
            if fav > mx:
                mx = fav
                if be > 0 and mx >= be * s + cost and sf < cost:
                    sf = cost
                if ta > 0 and mx >= ta * s + cost:
                    ns = mx - td * s
                    if ns > sf: sf = ns
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30:
            return (c[j] - e) * d - cost, 0, j
        j += 1


@njit(cache=True)
def cross(o, h, l, c, sm, a, b, up, dw, from_s, last_s):
    """[a, b) icinde sm >= from_s ve sm <= last_s olan mumlarda ilk kirilim. Donus (j, q, yon, seviye)."""
    for j in range(a, b):
        if sm[j] < from_s: continue
        if sm[j] > last_s: break
        if c[j] >= o[j]:
            p1 = l[j]; p2 = h[j]
        else:
            p1 = h[j]; p2 = l[j]
        for q in range(4):
            if q == 0: p = o[j]
            elif q == 1: p = p1
            elif q == 2: p = p2
            else: p = c[j]
            if p > up: return j, q, 1, (o[j] if q == 0 else up)
            if p < dw: return j, q, -1, (o[j] if q == 0 else dw)
    return -1, -1, 0, 0.0


@njit(cache=True)
def s1_run(o, h, l, c, tmin, sm, DA, DB, DR, DO, ok, K, sfac, m, be, ta, td, from_s, last_s, sp, dmul, fixed_s, capd=0.0):
    """Williams kirilimi. ok: gun filtresi (bool). dmul: +1 kirilim yonu, -1 tersi. fixed_s > 0 ise stop = fixed_s x fiyat (oran).
    capd > 0 ise stop en cok capd fiyat $ (kucuk hesapta 0.01 lotun zarar siniri).
    Donus: res (net $; islem yoksa nan), yon, giris fiyati, stop $, kod, giris j."""
    nd = len(DA)
    res = np.full(nd, np.nan); dd = np.zeros(nd); ee = np.zeros(nd); ss = np.zeros(nd); cd = np.zeros(nd, np.int64)
    jj = np.full(nd, -1, np.int64)
    for k in range(nd):
        if not ok[k]: continue
        a = DA[k]; b = DB[k]; R = DR[k]
        up = DO[k] + K * R; dw = DO[k] - K * R
        j, q, d, e = cross(o, h, l, c, sm, a, b, up, dw, from_s, last_s)
        if j < 0: continue
        d = d * dmul
        s = sfac * R if fixed_s <= 0 else fixed_s * e
        if capd > 0 and s > capd: s = capd
        cost = e * sp
        r, code, x = walk(o, h, l, c, tmin, sm, j, q, e, d, s, m, cost, be, ta, td, EXIT_S)
        res[k] = r; dd[k] = d; ee[k] = e; ss[k] = s; cd[k] = code; jj[k] = j
    return res, dd, ee, ss, cd, jj


@njit(cache=True)
def orb_run(o, h, l, c, tmin, sm, DA, DB, ok, T0, L, tcut, f, m, be, ta, td, exit_s, sp, dmul, minw):
    """Seans acilis araligi kirilimi. Aralik = [T0, T0+L) dakikalarinin tepe/dibi; kirilim T0+L ile tcut arasinda.
    stop = f x aralik genisligi (en az minw x fiyat). exit_s: en gec cikis (sm)."""
    nd = len(DA)
    res = np.full(nd, np.nan); dd = np.zeros(nd); ee = np.zeros(nd); ss = np.zeros(nd); cd = np.zeros(nd, np.int64)
    jj = np.full(nd, -1, np.int64)
    for k in range(nd):
        if not ok[k]: continue
        a = DA[k]; b = DB[k]
        hi = -1e18; lo = 1e18; cnt = 0; jr = -1
        for j in range(a, b):
            if sm[j] < T0: continue
            if sm[j] >= T0 + L:
                jr = j; break
            if h[j] > hi: hi = h[j]
            if l[j] < lo: lo = l[j]
            cnt += 1
        if cnt < L // 2 or jr < 0: continue
        w = hi - lo
        if w <= 0: continue
        j, q, d, e = cross(o, h, l, c, sm, jr, b, hi, lo, T0 + L, tcut)
        if j < 0: continue
        d = d * dmul
        s = f * w
        if s < minw * e: s = minw * e
        cost = e * sp
        r, code, x = walk(o, h, l, c, tmin, sm, j, q, e, d, s, m, cost, be, ta, td, exit_s)
        res[k] = r; dd[k] = d; ee[k] = e; ss[k] = s; cd[k] = code; jj[k] = j
    return res, dd, ee, ss, cd, jj


def load_days(end='2026-12-11'):
    """Veri ve gun tablosu. Gun ozellikleri yalniz o gunden onceki bilgiyle."""
    D = P.load()
    o, h, l, c = D['o'], D['h'], D['l'], D['c']
    t = D['t']; dn = D['dn']; n = len(c)
    sm = ((D['nym'] - 1020) % 1440).astype(np.int64)
    tmin = t.values.astype('datetime64[m]').astype(np.int64)
    starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
    ends = np.r_[starts[1:], n]
    rows = []
    for i in range(1, len(starts)):
        a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
        if b - a < 60 or pb - pa < 60: continue
        ta = pd.Timestamp(t[a])
        if ta < pd.Timestamp('2021-12-01') or ta >= pd.Timestamp(end): continue
        R = h[pa:pb].max() - l[pa:pb].min()
        if R <= 0: continue
        rows.append(dict(a=a, b=b, R=R, O=o[a], PO=o[pa], PC=c[pb - 1], C=c[b - 1], H=h[a:b].max(), L=l[a:b].min(),
                         gun=pd.Timestamp(D['tday'][a])))
    G = pd.DataFrame(rows)
    G['yil'] = G.gun.dt.year
    G['hg'] = G.gun.dt.dayofweek                      # islem gununun haftanin gunu (0 = pazartesi)
    G['R20'] = G.R.rolling(20, min_periods=10).mean()                       # dunku dahil son 20 gun aralik ortalamasi
    G['NR7'] = G.R <= G.R.rolling(7, min_periods=7).min()                   # dunku aralik son 7 gunun en darı
    G['NR4'] = G.R <= G.R.rolling(4, min_periods=4).min()
    G['IC'] = G.PC.rolling(20, min_periods=10).mean()                        # son 20 gun kapanis ortalamasi (dun dahil)
    G['TR'] = np.sign(G.O - G.IC)                                            # trend: acilis 20 gun ortalamasinin ustu +1
    G['DY'] = np.sign(G.PC - G.PO)                                           # dunku gun yonu
    G['bas'] = G.gun >= pd.Timestamp('2022-01-01')
    G['per'] = np.where(G.yil <= 2024, 'A', np.where(G.yil == 2025, 'B', 'C'))
    G.loc[G.gun >= pd.Timestamp('2026-11-10'), 'son30'] = True
    G['son30'] = G['son30'].fillna(False).astype(bool)
    return D, o, h, l, c, sm, tmin, G


def summary(G, res, mask=None):
    """Donem ozetleri (1 ons = 0.01 lot): gunde $, islem basina bp, kazanma, t (gunluk bp), islem/gun."""
    px = G.O.values
    bp = res / px * 1e4
    out = {}
    base = G.bas.values if mask is None else (G.bas.values & mask)
    for p, sel in (('A', G.per.values == 'A'), ('B', G.per.values == 'B'), ('C', G.per.values == 'C'), ('D', G.son30.values),
                   ('T', np.ones(len(G), bool))):
        mm = base & sel
        nd = mm.sum()
        if nd == 0:
            continue
        r = np.where(np.isnan(res[mm]), 0.0, res[mm]); b_ = np.where(np.isnan(bp[mm]), 0.0, bp[mm])
        tr = ~np.isnan(res[mm])
        out[f'{p}_usd'] = r.mean()
        out[f'{p}_bpg'] = b_.mean()
        out[f'{p}_t'] = b_.mean() / (b_.std(ddof=1) / np.sqrt(nd)) if b_.std() > 0 else 0.0
        out[f'{p}_n'] = tr.mean()
        out[f'{p}_win'] = (r[tr] > 0).mean() if tr.any() else np.nan
        out[f'{p}_bpi'] = b_[tr].mean() if tr.any() else np.nan
    for y in range(2022, 2027):
        mm = base & (G.yil.values == y)
        out[f'y{y}'] = np.nansum(bp[mm]) / max(mm.sum(), 1)
    return out
