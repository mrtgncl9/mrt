"""15 Aralik 2026: kullanici surum 63'u Strategy Tester'da calistirdi (XAUUSDm M1, 1 Ocak - 15 Aralik 2026, gercek tik, 200 $,
1:200): +303.07 $, 155 islem, hepsi Ocak'ta; 30 Ocak 19:01'den sonra hic islem yok (tur riski 200 $ bitti, bot durdu).
Bu test ayni yili simule eder: surum 63 (surum 61-62 yonu, 5 emir, +20 $, kurtarma -150 -> -50, kilit 100 $ / %75, tur riski 200 $,
gun +300, lot teminata gore %90) 1:200 ve 1:2000 kaldiracta; RISK BITTI sonrasi (a) bot durur (InpRestartNewDay false, testerdaki
gibi) ya da (b) ertesi gun kasadan yeni tur (InpRestartNewDay true). Ayrica her ayin 1'inde baslayan 2026 kosulari.
  BTC1M=<altin 1 dk pkl> python3 -I altin_63_rapor.py  (sonuc: altin_63_rapor.csv, ozet altin_63_rapor.txt)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c


@njit(cache=True)
def run20(o, h, l, c, sig, win, dstart, k0, k_stop, nord, sp, H, lev, use, lmax, start, restart):
    """run19 (altin_en_yuksek_lot.py) EN YUKSEK lot modu + restart: 1 ise RISK BITTI sonrasi ertesi gun kasadan yeni tur
    (tur riski min(200, bakiye)). Donus: son bakiye, kac kez risk bitti, sepet, gun basi bakiye dizisi, en buyuk toplam lot,
    ilk risk bitti mum indeksi."""
    n = len(c); bal = start; B0 = start; op = False; e = 0.0; d = 0; q = 0.0; cost = 0.0; dreal = 0.0; ddone = False
    peak = 0.0; wait = 0; nb = 0; stopped = False; resc = False; nout = 0; kout = -1
    tg = 20.0; rR = 150.0; rT = -50.0; lockmin = 100.0; lockf = 0.75; risk = 200.0; Lbig = 0.0
    db = np.empty(400); nd = 0
    pts = np.empty(4)
    for k in range(k0, n):
        if dstart[k] >= 0:
            if nd < 400 and k < k_stop:
                db[nd] = bal; nd += 1
            dreal = 0.0; ddone = False
            if stopped and restart == 1 and bal >= 1.0:
                stopped = False; B0 = bal; peak = 0.0
        if op:
            pts[0] = o[k]
            if c[k] >= o[k]:
                pts[1] = l[k]; pts[2] = h[k]
            else:
                pts[1] = h[k]; pts[2] = l[k]
            pts[3] = c[k]
            lim = B0 - risk
            if lim < 0.0: lim = 0.0
            for j in range(4):
                pl = q * d * (pts[j] - e) - cost
                P = bal - B0
                lr = lim - bal
                ll = (lockf * peak - P) if peak >= lockmin else -1e18
                lo = lr if lr > ll else ll
                if pl <= lo:
                    r = pl if j == 0 else lo
                    if bal + r < 0.0: r = -bal
                    bal += r; op = False; nb += 1
                    if lo == lr:
                        stopped = True; nout += 1
                        if kout < 0: kout = k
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
            return bal, nout, nb, db[:nd], Lbig, kout
        if stopped: continue
        s = sig[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s
            per = np.floor(bal * lev * use / (e * 100.0) / nord / 0.01 + 1e-9) * 0.01
            if per < 0.01: per = 0.01
            L = per * nord
            if L > lmax: L = lmax
            if L > Lbig: Lbig = L
            q = L * 100.0; cost = q * e * sp; op = True; resc = False
    if op: bal += q * d * (c[n - 1] - e) - cost
    if nd < 400:
        db[nd] = bal; nd += 1
    return bal, nout, nb, db[:nd], Lbig, kout


if __name__ == '__main__':
    M = A.M; cs = M.c
    dd = cs.diff(); up = dd.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-dd.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch120 = (cs / cs.shift(120) - 1).fillna(0).values * 100
    st = np.where(ch120 > 0.1, 1, np.where(ch120 < -0.1, -1, 0)); s61 = np.where(ext == st, ext, 0).astype(np.int64)
    sp = 0.000054                                     # panel spreadi (3700 $'da 0.20 $, 4900 $'da 0.26 $)
    days = pd.DatetimeIndex(A.days)
    di26 = np.flatnonzero((days >= '2026-01-01') & T.valid)
    idx = M.index
    rows = []; out = []
    def go(name, d0, d1, lev, rs):
        b, nout, nb, db, lb, kout = run20(o, h, l, c, s61, T.win, T.dstart, A.D0[d0], A.D1[d1], 5, sp, 300.0, lev, 0.9, 500.0, 200.0, rs)
        when = str(idx[kout])[:16] if kout >= 0 else '-'
        dl = days[d0:d1 + 1]
        r = dict(kosu=name, kaldirac=f'1:{lev:.0f}', risk_sonrasi='ertesi gun kasadan' if rs else 'durur',
                 basla=str(days[d0].date()), son=round(b, 2), sepet=nb, risk_bitti=nout, ilk_risk_bitti=when, en_buyuk_lot=round(lb, 2))
        # ay sonu bakiyeleri
        for m in range(1, 13):
            z = np.flatnonzero((dl.month == m) & (dl.year == 2026))
            if len(z) and z[-1] + 1 < len(db): r[f'ay{m:02d}'] = round(db[z[-1] + 1], 2)
        rows.append(r)
        return r
    d_last = di26[-1]
    jan = di26[(days[di26].month == 1)]
    for lev in (200.0, 2000.0):
        for rs in (0, 1):
            go('Ocak 2026 (testerla karsilastirma)', jan[0], jan[-1], lev, rs)
            go('1 Oca - 10 Ara 2026', di26[0], d_last, lev, rs)
    for lev in (200.0, 2000.0):
        for rs in (0, 1):
            for m in range(1, 13):
                z = di26[days[di26].month == m]
                if len(z): go(f'ay {m:02d} basi -> 10 Ara', z[0], d_last, lev, rs)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_63_rapor.csv'), index=False)
    pd.set_option('display.width', 250)
    cols = ['kosu', 'kaldirac', 'risk_sonrasi', 'son', 'sepet', 'risk_bitti', 'ilk_risk_bitti', 'en_buyuk_lot']
    print(df[cols].to_string(index=False))
    print()
    mc = [x for x in df.columns if x.startswith('ay')]
    print(df[df.kosu == '1 Oca - 10 Ara 2026'][['kaldirac', 'risk_sonrasi'] + mc].to_string(index=False))
