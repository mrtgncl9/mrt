"""15 Aralik 2026: "Gunluk kara ulasacak ultra hizli bot; analizde cok profesyonel calis, test et, en iyi sonucu bulana kadar
buyuk kaynaklardan yararlan." STRATEJI AILELERI TARAMASI (stoplu, spread dahil, tek pozisyon):
 F1 SAAT ETKISI (Donati-Jung tezi: Asya saatlerinde yukselis, Bati saatlerinde dusus): UTC saat basinda al / sat, 30-120 dk tut.
 F2 GUN ICI MOMENTUM (Gao-Han-Li-Zhou 2018; Ma-Bouri-Xu-Zhou 2025 altin vadeli): seans acilisinin ilk 30/60 dk yonunde islem.
 F3 ACILIS ARALIGI KIRILIMI (ORB; NY 08:45-09:05, NY 09:30, London: Asya araligi 00-07 UTC).
 F4 VOLATILITE KIRILIMI (Larry Williams: gun acilisi + k x dunku aralik).
 F5 RSI GERI DONUS (surum 61 sinyali) + STOP / HEDEF (son 60 dk araligina gore) ve tersi.
 F6 DONCHIAN KIRILIMI (son N dk tepe / dip), stop / hedef araliga gore.
SECIM sadece 2022-24 (A); 2025 (B) dogrulama, 2026 (C) son test. Iki spread: panel (fiyatin %0.0054) ve zor (%0.01).
  BTC1M=<altin 1 dk pkl> python3 -I altin_pro_aileler.py   (sonuc: altin_pro_aileler.csv, ozet altin_pro_ozet.txt)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
n = len(c); nym = D['nym']; dn = D['dn']; utcm = D['utcm']
sm = (nym - 1020) % 1440                         # seans dakikasi: 0 = NY 17:00
key = dn * 1440 + sm
ndays = dn.max() + 1
day_first = np.searchsorted(dn, np.arange(ndays)); day_last = np.r_[day_first[1:] - 1, n - 1]


def at_ny(x):
    """her islem gunu icin NY saat x (dakika) ve sonrasindaki ilk mum indeksi; yoksa -1"""
    s = (x - 1020) % 1440
    idx = np.searchsorted(key, np.arange(ndays) * 1440 + s)
    ok = (idx < n)
    idx = np.where(ok, idx, n - 1)
    ok &= (dn[idx] == np.arange(ndays)) & (np.abs(sm[idx] - s) <= 5)
    return np.where(ok, idx, -1)


def at_utc(x):
    """UTC saat x (dakika) mumu (ayni gun icinde, 5 dk tolerans)"""
    tt = D['t']
    dd = tt.normalize()
    # utc gunu icin
    ukey = ((dd - dd[0]).days.values.astype(np.int64)) * 1440 + utcm
    nd = (dd[-1] - dd[0]).days + 1
    idx = np.searchsorted(ukey, np.arange(nd) * 1440 + x)
    ok = idx < n
    idx = np.where(ok, idx, n - 1)
    ok &= np.abs(ukey[idx] - (np.arange(nd) * 1440 + x)) <= 5
    return idx[ok]


def rng_max(a, w):
    return pd.Series(a).rolling(w, min_periods=w).max().values


def rng_min(a, w):
    return pd.Series(a).rolling(w, min_periods=w).min().values


rows = []


def run(name, fam, ek, ed, esl, etp, eend):
    o_ = np.argsort(ek, kind='stable')
    ek = np.asarray(ek, np.int64)[o_]; ed = np.asarray(ed, np.int64)[o_]
    esl = np.asarray(esl, np.float64)[o_]; etp = np.asarray(etp, np.float64)[o_]; eend = np.asarray(eend, np.int64)[o_]
    ok = (ek >= 0) & (eend > ek)
    ek, ed, esl, etp, eend = ek[ok], ed[ok], esl[ok], etp[ok], eend[ok]
    for spn, sp in (('panel', P.SP), ('zor', P.SP2)):
        r = P.sim(o, h, l, c, ek, ed, esl, etp, eend, sp)
        s = P.stats(D, r, name); s['aile'] = fam; s['spread'] = spn
        rows.append(s)


dh = np.array([h[day_first[d]:day_last[d] + 1].max() for d in range(ndays)]); dl = np.array([l[day_first[d]:day_last[d] + 1].min() for d in range(ndays)])


if __name__ == '__main__':
    t0 = time.time()
    # ---------------- F1 SAAT ETKISI ----------------
    for H in range(24):
        ent = at_utc(H * 60)
        for hold in (30, 60, 120):
            for d in (1, -1):
                for slp in (0.0, 0.003):
                    ek = ent - 1
                    run(f'F1 UTC {H:02d}:00 {"AL" if d > 0 else "SAT"} {hold} dk stop {slp*100:.1f}%', 'F1 saat', ek, np.full(len(ek), d),
                        c[ek] * slp, np.zeros(len(ek)), ent + hold - 1)
    print('F1', time.time() - t0)

    # ---------------- F2 GUN ICI MOMENTUM ----------------
    sess = {'Asya 18:00 NY': 18 * 60, 'London 03:00 NY': 3 * 60, 'COMEX 08:20 NY': 8 * 60 + 20, 'Borsa 09:30 NY': 9 * 60 + 30}
    ends = {'13:30 NY': 13 * 60 + 30, '16:00 NY': 16 * 60}
    for sn, S in sess.items():
        i0 = at_ny(S)
        for W in (30, 60):
            i1 = at_ny((S + W) % 1440)
            for thr in (0.0, 0.001, 0.002):
                for en, E in list(ends.items()) + [('+60 dk', None), ('+180 dk', None)]:
                    if E is not None and (E - 1020) % 1440 <= (S + W - 1020) % 1440: continue
                    ie = at_ny(E) if E is not None else None
                    for rev in (1, -1):
                        for slp in (0.0, 0.004):
                            ek = []; ed = []; ee = []
                            for d_ in range(ndays):
                                a, b = i0[d_], i1[d_]
                                if a < 0 or b < 0: continue
                                r_ = c[b] / o[a] - 1
                                if abs(r_) <= thr or r_ == 0: continue
                                e_ = (ie[d_] if E is not None else b + (60 if en == '+60 dk' else 180))
                                if E is not None and e_ < 0: continue
                                ek.append(b); ed.append(int(np.sign(r_)) * rev); ee.append(min(e_, day_last[d_]))
                            ek = np.array(ek, np.int64)
                            if len(ek) == 0: continue
                            run(f'F2 {sn} ilk {W} dk {"YONUNDE" if rev > 0 else "TERSINE"} esik {thr*100:.1f}% -> {en} stop {slp*100:.1f}%', 'F2 momentum',
                                ek, np.array(ed), c[ek] * slp, np.zeros(len(ek)), np.array(ee))
    print('F2', time.time() - t0)

    # ---------------- F3 ORB ----------------
    orbs = {'NY 08:45-09:05': (8 * 60 + 45, 20, 13 * 60 + 30), 'NY 09:30-10:00': (9 * 60 + 30, 30, 16 * 60), 'NY 09:30-09:45': (9 * 60 + 30, 15, 16 * 60),
            'London Asya 19:00-03:00 NY': (19 * 60, 480, 11 * 60), 'COMEX 08:20-08:50': (8 * 60 + 20, 30, 13 * 60 + 30)}
    for on, (S, W, E) in orbs.items():
        i0 = at_ny(S); i1 = at_ny((S + W) % 1440); ie = at_ny(E)
        for slm in (0.5, 1.0):
            for tpm in (0.0, 1.0, 2.0, 3.0):
                for side in (0, 1, -1):
                    ek = []; ed = []; es = []; et = []; ee = []
                    for d_ in range(ndays):
                        a, b, e_ = i0[d_], i1[d_], ie[d_]
                        if a < 0 or b < 0 or e_ < 0 or e_ <= b: continue
                        hi = h[a:b].max(); lo = l[a:b].min(); R = hi - lo
                        if R <= 0: continue
                        seg_h = h[b:e_]; seg_l = l[b:e_]
                        up = np.flatnonzero(seg_h > hi); dw = np.flatnonzero(seg_l < lo)
                        ku = up[0] if len(up) else 10 ** 9; kd = dw[0] if len(dw) else 10 ** 9
                        if ku == kd == 10 ** 9: continue
                        d = 1 if ku < kd else -1
                        if side != 0 and d != side: continue
                        ek.append(b + min(ku, kd)); ed.append(d); es.append(R * slm); et.append(R * tpm); ee.append(e_)
                    if not ek: continue
                    run(f'F3 ORB {on} stop {slm} x aralik hedef {tpm} x {"iki yon" if side == 0 else ("sadece AL" if side > 0 else "sadece SAT")}', 'F3 ORB',
                        np.array(ek), np.array(ed), np.array(es), np.array(et), np.array(ee))
    print('F3', time.time() - t0)

    # ---------------- F4 VOLATILITE KIRILIMI ----------------
    for k in (0.3, 0.5, 0.7):
        for slm in (0.5, 1.0):
            ek = []; ed = []; es = []; ee = []
            for d_ in range(1, ndays):
                a = day_first[d_]; e_ = day_last[d_]; R = dh[d_ - 1] - dl[d_ - 1]
                if R <= 0 or e_ - a < 60: continue
                up_l = o[a] + k * R; dw_l = o[a] - k * R
                up = np.flatnonzero(h[a:e_] > up_l); dw = np.flatnonzero(l[a:e_] < dw_l)
                ku = up[0] if len(up) else 10 ** 9; kd = dw[0] if len(dw) else 10 ** 9
                if ku == kd == 10 ** 9: continue
                d = 1 if ku < kd else -1
                ek.append(a + min(ku, kd)); ed.append(d); es.append(R * slm * k); ee.append(e_)
            run(f'F4 Williams k {k} stop {slm} x', 'F4 vol kirilim', np.array(ek), np.array(ed), np.array(es), np.zeros(len(ek)), np.array(ee))
    print('F4', time.time() - t0)

    # ---------------- F5 RSI GERI DONUS + STOP ----------------
    cs = pd.Series(c); dd_ = cs.diff()
    up_ = dd_.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn_ = (-dd_.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up_ / dn_)).values
    ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
    R60 = rng_max(h, 60) - rng_min(l, 60)
    for hiL in ((72, 28), (80, 20)):
        ext = np.where(rsi > hiL[0], -1, np.where(rsi < hiL[1], 1, 0))
        for flt in ('yok', 'trend 2s'):
            sig = ext.copy()
            if flt == 'trend 2s':
                st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); sig = np.where(ext == st, ext, 0)
            ek = np.flatnonzero(sig != 0)
            ek = ek[np.r_[True, np.diff(ek) > 1]]                 # sinyal basi
            ek = ek[(ek > 200) & np.isfinite(R60[ek])]
            for rev in (1, -1):
                for slm in (0.5, 1.0):
                    for tpm in (0.5, 1.0, 2.0):
                        for hold in (60, 240):
                            run(f'F5 RSI {hiL[0]}/{hiL[1]} filtre {flt} {"geri donus" if rev > 0 else "TERS (momentum)"} stop {slm} x R60 hedef {tpm} x stop {hold} dk', 'F5 RSI',
                                ek, sig[ek] * rev, R60[ek] * slm, R60[ek] * slm * tpm, np.minimum(ek + hold, n - 1))
    print('F5', time.time() - t0)

    # ---------------- F6 DONCHIAN ----------------
    for N in (60, 120, 240):
        hh = rng_max(h, N); ll = rng_min(l, N)
        hp = np.r_[np.nan, hh[:-1]]; lp = np.r_[np.nan, ll[:-1]]
        bu = np.flatnonzero(c > hp); bd = np.flatnonzero(c < lp)
        for rev in (1, -1):
            for slm in (0.5, 1.0):
                for tpm in (1.0, 2.0, 3.0):
                    for hold in (120, 480):
                        ek = np.r_[bu, bd]; ed = np.r_[np.ones(len(bu), np.int64), -np.ones(len(bd), np.int64)] * rev
                        R = (hp - lp)[ek]
                        ok = np.isfinite(R) & (R > 0)
                        ek = ek[ok]; ed = ed[ok]; R = R[ok]
                        run(f'F6 Donchian {N} dk {"kirilim yonunde" if rev > 0 else "TERSINE"} stop {slm} x aralik hedef {tpm} x stop {hold} dk', 'F6 Donchian',
                            ek, ed, R * slm, R * slm * tpm, np.minimum(ek + hold, n - 1))
    print('F6', time.time() - t0)

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_pro_aileler' + os.environ.get('CIKTI_EK', '') + '.csv'), index=False, float_format='%.4f')
    print(len(df), 'satir', time.time() - t0)
