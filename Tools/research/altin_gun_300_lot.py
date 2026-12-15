"""15 Aralik 2026: kullanici surum 58'i Strategy Tester'da 1-14 Ara 2026 (gercek tik, 1:200, 200 $, InpDailyTarget 500) calistirdi:
+841.47 $ (9 islem gunu, 50 sepet, 42 kazanan); "gunluk bunu 300 kazanacak ayar yapmaliyiz". Raporda +344.76 $ tek sepetten (9 Ara 19:00
sunucu = Fed karari dakikasi, SAT sepeti fiyat 25 $ dusunce). GUNDE 300 ICIN LOT: HESAP TESTI, 200 $ ile baslar, dis para yok, risk bitince
bot durur (surum 57-59 gibi). Sepet surum 58 (5 emir ayni anda, RSI 72/28, trend koruma 60 dk %0.25), gunluk hedef 300 $. Lot carpani k:
emir lotu 0.03 x k; sepet hedefi, kurtarma (-150 -> -50), kar kilidi (100 $, %75) k ile buyur; tur riski 200 $ x k (ya da sabit 200 $),
bakiyeden fazla olamaz. Sabit k (1 / 2 / 3.33 / 5) ya da BAKIYEYE GORE k = bakiye / 200 (her 200 $ icin 0.03 lot, en fazla 5 / 10).
22 islem gunluk 112 pencere + 1-10 Ara 2026 gun gun. Panel spreadi 0.20 $.
  python3 -I altin_gun_300_lot.py  (sonuc: altin_gun_300_lot.csv, ozet altin_gun_300_lot.txt)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
from altin_zarar_cozum import guard
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run17(o, h, l, c, sig, win, dstart, k0, k_stop, nord, sp, H, lockf, kfix, per, kmax, rmul, rfix, start):
    """HESAP: bal (kapanan bakiye), tur basi B0. Sepet acilirken k = kfix (> 0) ya da min(kmax, max(1, bal // per)).
    Sepet nord x 0.03 x k lot (3k ons/emir), hedef 20k, kurtarma -150k -> -50k, kilit 100k / lockf, tur riski min(rmul x k | rmul (rfix), B0).
    Risk biterse (bal + acik <= B0 - risk) hepsi kapanir, bot durur. Donus: son bakiye, durdu, sepet, gun basi bakiye dizisi."""
    n = len(c); bal = start; B0 = start; op = False; e = 0.0; d = 0; q = 0.0; cost = 0.0; dreal = 0.0; ddone = False
    peak = 0.0; wait = 0; nb = 0; stopped = False; resc = False; resn = False; tg = 20.0; rR = 150.0; rT = -50.0; lockmin = 100.0; risk = 200.0
    db = np.empty(400); nd = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            if nd < 400 and k < k_stop:
                db[nd] = bal; nd += 1
            dreal = 0.0; ddone = False
        if op:
            if resn: resc = True
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            lim = B0 - risk
            if lim < 0.0: lim = 0.0
            if bal + worst <= lim:
                r = (lim - bal) if po > lim - bal else po
                if bal + r < 0.0: r = -bal
                bal += r; op = False; stopped = True; nb += 1
                continue
            P = bal - B0
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                r = (lv - P) if po > lv - P else po
                bal += r; dreal += r; op = False; nb += 1
                B0 = bal; peak = 0.0; wait = k + 1
                continue
            btp = rT if resc else tg
            r = 0.0; done = False
            fc = q * d * (c[k] - e) - cost
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= H: r = fc; done = True
            if done:
                bal += r; dreal += r; op = False; nb += 1
                if bal - B0 > peak: peak = bal - B0
                if dreal >= H: ddone = True
            elif rR > 0.0 and worst <= -rR:
                resn = True
        if (not op) and k >= k_stop:
            if nd < 400:
                db[nd] = bal; nd += 1
            return bal, stopped, nb, db[:nd]
        if stopped: continue
        s = sig[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            kk = kfix
            if kk <= 0.0:
                kk = float(int(bal // per))
                if kk < 1.0: kk = 1.0
                if kk > kmax: kk = kmax
            e = o[k + 1]; d = s; q = 3.0 * kk * nord; cost = q * e * sp; op = True; resc = False; resn = False
            tg = 20.0 * kk; rR = 150.0 * kk; rT = -50.0 * kk; lockmin = 100.0 * kk
            risk = rmul if rfix else rmul * kk
            if risk > B0: risk = B0
    if op: bal += q * d * (c[n - 1] - e) - cost
    if nd < 400:
        db[nd] = bal; nd += 1
    return bal, stopped, nb, db[:nd]

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    sa = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch60 = (cs / cs.shift(60) - 1).fillna(0).values * 100
    ga = guard(sa, ch60, 0.25)
    sp = 0.000054
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024
    dv = np.flatnonzero(T.valid & A.dec)
    # ad, gunluk hedef, sabit k (0 = bakiyeye gore), her kac $ bakiye = 0.03, en fazla k, tur riski $ (k ile carpilir), risk sabit mi
    cfg = [('surum 59: 0.03 lot (k 1), gun +300', 300.0, 1.0, 200.0, 1.0, 200.0, False),
           ('k 1, gun +500 (kullanicinin testi)', 500.0, 1.0, 200.0, 1.0, 200.0, False),
           ('0.06 lot (k 2), tur riski 400', 300.0, 2.0, 200.0, 2.0, 200.0, False),
           ('0.10 lot (k 3.33), tur riski 667', 300.0, 10 / 3, 200.0, 10 / 3, 200.0, False),
           ('0.10 lot (k 3.33), tur riski 200', 300.0, 10 / 3, 200.0, 10 / 3, 200.0, True),
           ('0.15 lot (k 5), tur riski 1000', 300.0, 5.0, 200.0, 5.0, 200.0, False),
           ('BAKIYEYE GORE: her 200 $ = 0.03, en fazla 0.15, risk 200 x k', 300.0, 0.0, 200.0, 5.0, 200.0, False),
           ('BAKIYEYE GORE: her 200 $ = 0.03, en fazla 0.15, risk 100 x k', 300.0, 0.0, 200.0, 5.0, 100.0, False),
           ('BAKIYEYE GORE: her 200 $ = 0.03, en fazla 0.15, risk sabit 200', 300.0, 0.0, 200.0, 5.0, 200.0, True),
           ('BAKIYEYE GORE: her 200 $ = 0.03, en fazla 0.30, risk 200 x k', 300.0, 0.0, 200.0, 10.0, 200.0, False),
           ('BAKIYEYE GORE: her 300 $ = 0.03, en fazla 0.15, risk 200 x k', 300.0, 0.0, 300.0, 5.0, 200.0, False),
           ('BAKIYEYE GORE: her 400 $ = 0.03, en fazla 0.15, risk 200 x k', 300.0, 0.0, 400.0, 5.0, 200.0, False)]
    rows = []; t0 = time.time()
    for name, H, kf, per, km, rm, rf in cfg:
        fin = []; stp = []; g300 = []; gpos = []; glos = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            b, st, nb, db = run17(o, h, l, c, ga, T.win, T.dstart, A.D0[d0], A.D1[d1], 5, sp, H, 0.75, kf, per, km, rm, rf, 200.0)
            fin.append(b); stp.append(st); g = np.diff(db)
            g300.append((g >= 299.5).mean()); gpos.append((g > 0).mean()); glos.append((g <= -99.5).mean())
        fin = np.array(fin); stp = np.array(stp)
        b, st, nb, db = run17(o, h, l, c, ga, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 5, sp, H, 0.75, kf, per, km, rm, rf, 200.0)
        gd = np.diff(db)
        row = dict(ayar=name)
        for key, m in (('a', wa), ('b', ~wa)):
            row[f'son_medyan_{key}'] = float(np.median(fin[m])); row[f'son_ort_{key}'] = fin[m].mean()
            row[f'gun_{key}'] = (fin[m].mean() - 200) / 22; row[f'durdu_{key}'] = stp[m].mean(); row[f'bitti_{key}'] = (fin[m] < 20).mean()
            row[f'gun300_{key}'] = np.mean(np.array(g300)[m]); row[f'gun_eksi100_{key}'] = np.mean(np.array(glos)[m])
            row[f'ort300_{key}'] = (fin[m] >= 200 + 300 * 22).mean()
        row.update(aralik_son=b, aralik_durdu=bool(st), aralik_gunler=' '.join(f'{x:+.0f}' for x in gd))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_gun_300_lot.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 80)
    print(df.round(3).to_string(index=False))
    print(f'{time.time() - t0:.0f} sn')
