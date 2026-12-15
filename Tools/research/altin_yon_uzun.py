"""15 Aralik 2026: "Yon fark yiyor, uzun test yap gorursun". UZUN YON TESTI: surum 58-60 sepeti (5 x 0.03 ayni anda, stop yok, +20 $,
kurtarma -150 -> -50, kilit 100 $ / %75, gun +300, 200 $ biterse yeniden 200 $) Ocak 2022 - 10 Aralik 2026, her yil ayri ve hepsi.
Giris ANI hep ayni (M1 RSI(14) 72 ustu / 28 alti, sepet yokken); sadece YON degisir: RSI geri donus (surum 55), + trend koruma
(surum 58-60), RSI ters (momentum), o anki 4 saat / 24 saat trend yonu, sadece trend yonundeki geri donus (yukselen piyasada sadece
dusus sonrasi AL, dusen piyasada sadece yukselis sonrasi SAT), rastgele yon (5 tohum ortalamasi). Her sepet: yon, sonuc, o anki
4 saat / 24 saat trendle ayni mi ters mi. Panel spreadi 0.20 $ ve test spreadi 0.37 $ (zor test).
EK: trend yonundeki geri donusun IZGARASI (RSI 70/30, 72/28, 75/25 x trend 2 / 4 / 8 / 24 saat x esik %0 / 0.1 / 0.2 x 60 dk
koruma var / yok x gun hedefi 300 / 60) ve secilen kurallarin HESAP testi (200 $ ile baslar, risk bitince durur, 22 islem gunluk
pencereler, 0.03 sabit ve surum 60 bakiyeye gore lot).
  python3 -I altin_yon_uzun.py  (sonuc: altin_yon_uzun.csv, _yil.csv, _izgara.csv, _hesap.csv; ozet altin_yon_uzun.txt)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
from altin_zarar_cozum import guard
from altin_gun_300_lot import run17
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run18(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nord, tg, sp, H, lockf, lockmin, stake, resR, resT):
    """run16 (yeniden 200 $) + HER SEPET KAYDI: acilis dakikasi, yon, sonuc $, tur (0 hedef, 1 kurtarma, 2 200 $ gitti, 3 kilit, 4 gun hedefi)."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; resc = False; resn = False; ko = 0
    bk = np.empty(200000, np.int64); bd = np.empty(200000, np.int64); br = np.empty(200000); bt = np.empty(200000, np.int64); nb = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            if resn: resc = True
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if E + worst <= 0.0:
                bk[nb] = ko; bd[nb] = d; br[nb] = -E; bt[nb] = 2; nb += 1
                op = False; dep += stake; E = stake; peak = 0.0; wait = k + 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                r = (lv - P) if po > lv - P else po
                E += r; dreal += r; op = False
                bk[nb] = ko; bd[nb] = d; br[nb] = r; bt[nb] = 3; nb += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1
                continue
            btp = resT if resc else tg
            r = 0.0; done = False; ty = 1 if resc else 0
            fc = q * d * (c[k] - e) - cost
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= H: r = fc; done = True; ty = 4
            if done:
                E += r; dreal += r; op = False
                bk[nb] = ko; bd[nb] = d; br[nb] = r; bt[nb] = ty; nb += 1
                if E - stake > peak: peak = E - stake
                if dreal >= H: ddone = True
            elif resR > 0.0 and worst <= -resR:
                resn = True
        if (not op) and k >= k_stop:
            return E + out - dep, bk[:nb], bd[:nb], br[:nb], bt[:nb]
        s = sig[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s; q = oz * nord; cost = q * e * sp; op = True; resc = False; resn = False; ko = k + 1
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, bk[:nb], bd[:nb], br[:nb], bt[:nb]

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    ext = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64)
    ch60 = (cs / cs.shift(60) - 1).fillna(0).values * 100
    ch240 = (cs / cs.shift(240) - 1).fillna(0).values * 100
    ch1440 = (cs / cs.shift(1440) - 1).fillna(0).values * 100
    s240 = np.sign(ch240).astype(np.int64); s1440 = np.sign(ch1440).astype(np.int64)
    on = ext != 0
    def tf(P, thr, e=ext):                             # sadece son P dk fiyat %thr'den fazla o yondeyse geri donus
        ch = (cs / cs.shift(P) - 1).fillna(0).values * 100
        st = np.where(ch > thr, 1, np.where(ch < -thr, -1, 0)).astype(np.int64)
        return np.where(e == st, e, 0).astype(np.int64)
    meth = {'RSI geri donus (surum 55)': ext,
            'RSI geri donus + trend koruma 60 dk (surum 58-60)': guard(ext, ch60, 0.25),
            'RSI ters (momentum: 72 ustu AL)': -ext,
            'RSI aninda 4 saat trend yonu': np.where(on, s240, 0).astype(np.int64),
            'RSI aninda 24 saat trend yonu': np.where(on, s1440, 0).astype(np.int64),
            'sadece 4 saat trend yonunde geri donus': np.where(ext == s240, ext, 0).astype(np.int64),
            'sadece 24 saat trend yonunde geri donus': np.where(ext == s1440, ext, 0).astype(np.int64),
            '24 saat trend yonu + trend koruma 60 dk': guard(np.where(on, s1440, 0).astype(np.int64), ch60, 0.25),
            'sadece 4 saat trend (%0.1 ustu) yonunde geri donus': tf(240, 0.1),
            'sadece 2 saat trend (%0.1 ustu) yonunde geri donus (SURUM 61)': tf(120, 0.1)}
    rng = np.random.default_rng(1)
    rnd = [np.where(on, rng.choice(np.array([-1, 1]), len(ext)), 0).astype(np.int64) for _ in range(5)]
    vd = np.flatnonzero(T.valid)                       # gecerli gunler
    yr = A.yrs[vd]
    years = [y for y in sorted(set(yr.tolist())) if y >= 2022]
    def one(sig, k0, k1, sp=0.000054, H=300.0):
        return run18(o, h, l, c, sig, T.win, T.dstart, k0, k1, 3.0, 5, 20.0, sp, H, 0.75, 100.0, 200.0, 150.0, -50.0)
    rows = []; yrows = []; t0 = time.time()
    allm = list(meth.items()) + [('rastgele yon (5 tohum ort.)', None)]
    for sp, name, sig in [(sp, nm, sg) for sp in (0.000054, 0.0001) for nm, sg in allm]:
        sigs = rnd if sig is None else [sig]
        tot = dict(net=0.0, gun=0, sep=0, kaz=0, batma=0, kur=0)
        tr = dict(a4=[0, 0], t4=[0, 0], a24=[0, 0], t24=[0, 0])  # [sepet, batma] trendle ayni / ters
        ylist = []
        for y in years:
            dd = vd[yr == y]; k0, k1 = A.D0[dd[0]], A.D1[dd[-1]]
            acc = np.zeros(6)
            for sg in sigs:
                net, bk, bd, br, bt = one(sg, k0, k1, sp)
                al4 = bd == s240[np.maximum(bk - 1, 0)]; al24 = bd == s1440[np.maximum(bk - 1, 0)]
                w = bt == 2
                acc += [net, len(bk), (br > 0).sum(), w.sum(), (bt == 1).sum(), 0]
                tr['a4'][0] += al4.sum(); tr['a4'][1] += (w & al4).sum(); tr['t4'][0] += (~al4).sum(); tr['t4'][1] += (w & ~al4).sum()
                tr['a24'][0] += al24.sum(); tr['a24'][1] += (w & al24).sum(); tr['t24'][0] += (~al24).sum(); tr['t24'][1] += (w & ~al24).sum()
            acc /= len(sigs)
            ylist.append(dict(spread=('panel 0.20 $' if sp < 0.00006 else 'zor 0.37 $'), yon=name, yil=y, gun=len(dd), net=acc[0], gun_ort=acc[0] / len(dd), sepet=acc[1], kazanan=acc[2] / max(acc[1], 1),
                              batma=acc[3], kurtarma=acc[4]))
            tot['net'] += acc[0]; tot['gun'] += len(dd); tot['sep'] += acc[1]; tot['kaz'] += acc[2]; tot['batma'] += acc[3]; tot['kur'] += acc[4]
        yrows += ylist
        yd = pd.DataFrame(ylist)
        rows.append(dict(spread=('panel 0.20 $' if sp < 0.00006 else 'zor 0.37 $'), yon=name, net=tot['net'], gun_ort=tot['net'] / tot['gun'], arti_yil=int((yd.net > 0).sum()), yil=len(years),
                         sepet_gun=tot['sep'] / tot['gun'], kazanan=tot['kaz'] / max(tot['sep'], 1), batma=tot['batma'],
                         sepet_basi_batma=tot['sep'] / max(tot['batma'], 1),
                         trend4_ayni_batma=tr['a4'][1] / max(tr['a4'][0], 1), trend4_ters_batma=tr['t4'][1] / max(tr['t4'][0], 1),
                         trend24_ayni_batma=tr['a24'][1] / max(tr['a24'][0], 1), trend24_ters_batma=tr['t24'][1] / max(tr['t24'][0], 1),
                         trend24_ters_pay=tr['t24'][0] / max(tr['a24'][0] + tr['t24'][0], 1)))
    df = pd.DataFrame(rows); yf = pd.DataFrame(yrows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_yon_uzun.csv'), index=False, float_format='%.4f')
    yf.to_csv(os.path.join(base, 'altin_yon_uzun_yil.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 300)
    print(df.round(3).to_string(index=False))
    print(yf.pivot_table(index=['spread', 'yon'], columns='yil', values='gun_ort').round(2).to_string())
    print(yf.pivot_table(index=['spread', 'yon'], columns='yil', values='batma').round(1).to_string())
    # IZGARA (panel spreadi): trend yonundeki geri donus
    dv = np.flatnonzero(T.valid & A.dec)               # 1-10 Ara 2026
    grows = []
    for Hh in (72, 70, 75):
        ex = np.where(rsi > Hh, -1, np.where(rsi < 100 - Hh, 1, 0)).astype(np.int64)
        for P in (120, 240, 480, 1440):
            for thr in (0.0, 0.1, 0.2):
                b0 = tf(P, thr, ex)
                for g in (False, True):
                    sig = guard(b0, ch60, 0.25) if g else b0
                    for H in (300.0, 60.0):
                        ys = []; tn = 0.0; td = 0; ts = 0; tw = 0
                        for y in years:
                            dd = vd[yr == y]; net, bk, bd, br, bt = one(sig, A.D0[dd[0]], A.D1[dd[-1]], 0.000054, H)
                            ys.append(net / len(dd)); tn += net; td += len(dd); ts += len(bk); tw += (bt == 2).sum()
                        net, bk, bd, br, bt = one(sig, A.D0[dv[0]], A.D1[dv[-1]], 0.000054, H)
                        grows.append(dict(rsi=f'{Hh}/{100 - Hh}', trend_dk=P, esik_pct=thr, koruma60=g, gun_hedef=H, gun_ort=tn / td,
                                          arti_yil=sum(v > 0 for v in ys), en_kotu_yil=min(ys), **{str(y): v for y, v in zip(years, ys)},
                                          sepet_gun=ts / td, sepet_basi_batma=ts / max(tw, 1), aralik_net=net, aralik_batma=int((bt == 2).sum())))
    gf = pd.DataFrame(grows)
    gf.to_csv(os.path.join(base, 'altin_yon_uzun_izgara.csv'), index=False, float_format='%.4f')
    print(gf.sort_values('gun_ort', ascending=False).head(15).round(2).to_string(index=False))
    print('izgara arti:', int((gf.gun_ort > 0).sum()), '/', len(gf))
    # HESAP: 200 $ ile baslar, dis para yok, risk bitince durur, gun +300; 22 islem gunluk pencereler (11 gun kaydirmali)
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    wa = np.array([A.yrs[vidx[s0]] for s0 in starts]) <= 2024
    hs = {'surum 58-60 (60 dk koruma)': guard(ext, ch60, 0.25), '4 saat %0.1': tf(240, 0.1),
          '4 saat %0.1 + 60 dk koruma': guard(tf(240, 0.1), ch60, 0.25), '2 saat %0.1 (SURUM 61)': tf(120, 0.1)}
    hrows = []
    for sp in (0.000054, 0.0001):
        for nm, sig in hs.items():
            for lab, kf, km in (('hep 0.03', 1.0, 1.0), ('bakiyeye gore (surum 60-61)', 0.0, 5.0)):
                fin = []; stp = []; g300 = []
                for s0 in starts:
                    b, st, nb, db = run17(o, h, l, c, sig, T.win, T.dstart, A.D0[vidx[s0]], A.D1[vidx[s0 + 21]], 5, sp, 300.0, 0.75, kf, 200.0, km, 200.0, False, 200.0)
                    fin.append(b); stp.append(st); g300.append((np.diff(db) >= 299.5).mean())
                fin = np.array(fin); stp = np.array(stp); g300 = np.array(g300)
                b, st, nb, db = run17(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 5, sp, 300.0, 0.75, kf, 200.0, km, 200.0, False, 200.0)
                r = dict(spread=('panel 0.20 $' if sp < 0.00006 else 'zor 0.37 $'), yon=nm, lot=lab)
                for key, m in (('a', wa), ('b', ~wa)):
                    r[f'gun_{key}'] = (fin[m].mean() - 200) / 22; r[f'bitti_{key}'] = (fin[m] < 20).mean()
                    r[f'durdu_{key}'] = stp[m].mean(); r[f'gun300_{key}'] = g300[m].mean()
                r.update(aralik_net=b - 200, aralik_gunler=' '.join(f'{x:+.0f}' for x in np.diff(db)))
                hrows.append(r)
    hf = pd.DataFrame(hrows)
    hf.to_csv(os.path.join(base, 'altin_yon_uzun_hesap.csv'), index=False, float_format='%.4f')
    print(hf.round(3).to_string(index=False))
    print(f'{time.time() - t0:.0f} sn')
