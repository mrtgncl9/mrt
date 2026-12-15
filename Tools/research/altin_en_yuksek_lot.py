"""15 Aralik 2026: "Dosya ver, lotu en yuksege cek, dene." EN YUKSEK LOT HESAP TESTI: 200 $ ile baslar, dis para yok, risk bitince
bot durur (surum 57-62 gibi). Sepet hedefi +20 $ SABIT (lot ne olursa olsun), kurtarma -150 -> -50 $, kar kilidi 100 $ / %75, tur riski
200 $ (bakiyeden fazla olamaz), gun +300. Lot: sepet toplami sabit 0.15 (surum 62) / 0.30 / 0.50 / 1.00 lot ya da EN YUKSEK: bakiyenin
teminatla acabilecegi en buyuk lot (1:2000, teminatin %90'i; 3700 $'da 200 $ = ~0.95 lot, bakiye buyudukce buyur). 5 emir.
Yon: surum 61-62 (2 saat trend yonunde RSI 72/28, gunde ~1 sepet) ve surum 58 (RSI 72/28 + 60 dk koruma, gunde ~6 sepet).
Dakika ici sira: yukselen mumda acilis -> en dusuk -> en yuksek -> kapanis, dusen mumda acilis -> en yuksek -> en dusuk -> kapanis.
22 islem gunluk pencereler (Subat 2022 - Kasim 2026) + 1-10 Ara 2026 gun gun. Panel spreadi 0.20 $ (1 lotta sepet basi 20 $).
  python3 -I altin_en_yuksek_lot.py  (sonuc: altin_en_yuksek_lot.csv, ozet altin_en_yuksek_lot.txt)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
from altin_zarar_cozum import guard
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run19(o, h, l, c, sig, win, dstart, k0, k_stop, nord, sp, H, lots, lev, use, lmax, start):
    """HESAP (run17 gibi) ama hedef / kurtarma / kilit / risk sabit; sepet toplam lotu = lots (> 0) ya da teminata gore en yuksek
    (lots <= 0: emir basi floor(bal x lev x use / (fiyat x 100) / nord, 0.01), en fazla lmax toplam). Dakika ici sira mum yonune gore.
    Donus: son bakiye, durdu, sepet, gun basi bakiye dizisi, en buyuk toplam lot."""
    n = len(c); bal = start; B0 = start; op = False; e = 0.0; d = 0; q = 0.0; cost = 0.0; dreal = 0.0; ddone = False
    peak = 0.0; wait = 0; nb = 0; stopped = False; resc = False
    tg = 20.0; rR = 150.0; rT = -50.0; lockmin = 100.0; lockf = 0.75; risk = 200.0; Lbig = 0.0
    db = np.empty(400); nd = 0
    pts = np.empty(4)
    for k in range(k0, n):
        if dstart[k] >= 0:
            if nd < 400 and k < k_stop:
                db[nd] = bal; nd += 1
            dreal = 0.0; ddone = False
        if op:
            pts[0] = o[k]
            if c[k] >= o[k]:
                pts[1] = l[k]; pts[2] = h[k]
            else:
                pts[1] = h[k]; pts[2] = l[k]
            pts[3] = c[k]
            lim = B0 - risk
            if lim < 0.0: lim = 0.0
            for j in range(4):                       # fiyat bu noktalardan SIRAYLA gecer; esik once hangisiyse o
                pl = q * d * (pts[j] - e) - cost
                P = bal - B0
                lr = lim - bal                        # tur riski bitti seviyesi (sepet $)
                ll = (lockf * peak - P) if peak >= lockmin else -1e18   # kar kilidi seviyesi
                lo = lr if lr > ll else ll
                if pl <= lo:
                    r = pl if j == 0 else lo          # acilista bosluk varsa bosluk fiyati
                    if bal + r < 0.0: r = -bal
                    bal += r; op = False; nb += 1
                    if lo == lr:
                        stopped = True                # risk bitti: bot durur
                    else:
                        dreal += r; B0 = bal; peak = 0.0; wait = k + 1
                    break
                if pl <= -rR: resc = True
                btp = rT if resc else tg
                hit = False
                if pl >= btp:
                    r = pl if j == 0 else btp; hit = True
                elif dreal + pl >= H:
                    r = pl if j == 0 else H - dreal; hit = True
                if hit:
                    bal += r; dreal += r; op = False; nb += 1
                    if bal - B0 > peak: peak = bal - B0
                    if dreal >= H - 1e-9: ddone = True
                    break
            if stopped:
                continue
        if (not op) and k >= k_stop:
            if nd < 400:
                db[nd] = bal; nd += 1
            return bal, stopped, nb, db[:nd], Lbig
        if stopped: continue
        s = sig[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s
            if lots > 0.0:
                L = lots
            else:
                per = np.floor(bal * lev * use / (e * 100.0) / nord / 0.01 + 1e-9) * 0.01
                if per < 0.01: per = 0.01
                L = per * nord
                if L > lmax: L = lmax
            if L > Lbig: Lbig = L
            q = L * 100.0; cost = q * e * sp; op = True; resc = False
    if op: bal += q * d * (c[n - 1] - e) - cost
    if nd < 400:
        db[nd] = bal; nd += 1
    return bal, stopped, nb, db[:nd], Lbig

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch60 = (cs / cs.shift(60) - 1).fillna(0).values * 100
    ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
    st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); s61 = np.where(ext == st, ext, 0).astype(np.int64)
    sigs = {'surum 61-62 yonu (gunde ~1 sepet)': s61, 'surum 58 yonu (gunde ~6 sepet)': guard(ext, ch60, 0.25)}
    sp = 0.000054
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    wa = np.array([A.yrs[vidx[s0]] for s0 in starts]) <= 2024
    dv = np.flatnonzero(T.valid & A.dec)
    lotset = [('0.15 lot (surum 62: 5 x 0.03)', 0.15), ('0.30 lot (5 x 0.06)', 0.30), ('0.50 lot (5 x 0.10)', 0.50),
              ('1.00 lot (5 x 0.20)', 1.00), ('EN YUKSEK (teminata gore, 1:2000, %90)', 0.0)]
    rows = []; t0 = time.time()
    for sn, sig in sigs.items():
        for ln, L in lotset:
            fin = []; stp = []; g300 = []; dstop = []; Lb = []
            for s0 in starts:
                b, st_, nb, db, lb = run19(o, h, l, c, sig, T.win, T.dstart, A.D0[vidx[s0]], A.D1[vidx[s0 + 21]], 5, sp, 300.0, L, 2000.0, 0.9, 500.0, 200.0)
                fin.append(b); stp.append(st_); g = np.diff(db); g300.append((g >= 299.5).mean()); Lb.append(lb)
                z = np.flatnonzero(db[1:] < 20.0); dstop.append(z[0] + 1 if len(z) else 99)
            fin = np.array(fin); stp = np.array(stp); g300 = np.array(g300); dstop = np.array(dstop)
            b, st_, nb, db, lb = run19(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 5, sp, 300.0, L, 2000.0, 0.9, 500.0, 200.0)
            r = dict(yon=sn, lot=ln)
            for key, m in (('a', wa), ('b', ~wa)):
                r[f'son_medyan_{key}'] = float(np.median(fin[m])); r[f'gun_{key}'] = (fin[m].mean() - 200) / 22
                r[f'bitti_{key}'] = (fin[m] < 20).mean(); r[f'gun300_{key}'] = g300[m].mean()
                r[f'bitis_gunu_medyan_{key}'] = float(np.median(dstop[m]))
            r['en_buyuk_lot'] = float(np.max(Lb))
            r.update(aralik_son=b, aralik_gunler=' '.join(f'{x:+.0f}' for x in np.diff(db)))
            rows.append(r)
    df = pd.DataFrame(rows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_en_yuksek_lot.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 70)
    print(df.round(3).to_string(index=False))
    print(f'{time.time() - t0:.0f} sn')
