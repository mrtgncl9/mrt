"""SURUM 65 KENAR SECIMI, SAATI DUZELTILMIS VERIYLE (16 Aralik 2026).
altin_veri_utc.py ile duzeltilen veride (her gunun molasi NY 17:00) altin_pro_aileler taramasi yeniden kosuldu (altin_pro_aileler_utc.csv).
2022, 2023 ve 2024'un her birinde arti olan aday aileler burada komsu ayarlariyla ve RASTGELE YON karsilastirmasiyla sinanir:
 E1 ASYA ACILIS MOMENTUMU: NY 18:00 + ilk W dk hareket esigi gecerse o yonde, NY E'de kapanir, stop %.
 E2 NY ACILIS ARALIGI KIRILIMI (ORB): NY S..S+W araligi; ilk kirilan yonde, stop k x aralik, hedef, NY E'de kapanir.
 E3 VOLATILITE KIRILIMI (Williams, surum 64 K2): gun acilisi +- k x dunku aralik, stop m x dunku aralik, gun sonu.
 E4 GUN SONU ALISI: NY x'te AL, NY 16:55'te kapanir (gunluk moladan once), stop %.
SECIM sadece 2022-24 (komsu ortalamasi), 2025 ve 2026 sonra bakilir. Spread zor (%0.01).
  BTC1M=<duzeltilmis pkl> python3 altin_65_secim.py   -> altin_65_secim.csv / .txt"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P
import altin_pro_aileler as F
import altin_pro_saglamlik as S

o, h, l, c, n = F.o, F.h, F.l, F.c, F.n
ndays, day_first, day_last = F.ndays, F.day_first, F.day_last
D = F.D
rng = np.random.default_rng(65)
rows = []


def run(name, fam, ek, ed, es, et, ee, extra=None):
    ek = np.asarray(ek, np.int64)
    if len(ek) == 0: return
    o_ = np.argsort(ek, kind='stable')
    ek = ek[o_]; ed = np.asarray(ed, np.int64)[o_]; es = np.asarray(es, float)[o_]; et = np.asarray(et, float)[o_]; ee = np.asarray(ee, np.int64)[o_]
    ok = ee > ek
    r = P.sim(o, h, l, c, ek[ok], ed[ok], es[ok], et[ok], ee[ok], P.SP2)
    s = P.stats(D, r, name); s['aile'] = fam
    if extra: s.update(extra)
    rows.append(s)


def e1(S_, W, thr, E, slp, rand=False):
    return S.build_c2(S_, W, thr, E, slp, rand)


def e2(S_, W, E, slm, tpm, rand=False):
    i0 = F.at_ny(S_); i1 = F.at_ny((S_ + W) % 1440); ie = F.at_ny(E)
    ek = []; ed = []; es = []; et = []; ee = []
    for d_ in range(ndays):
        a, b, e_ = i0[d_], i1[d_], ie[d_]
        if a < 0 or b < 0 or e_ < 0 or e_ <= b: continue
        hi = h[a:b].max(); lo = l[a:b].min(); R = hi - lo
        if R <= 0: continue
        up = np.flatnonzero(h[b:e_] > hi); dw = np.flatnonzero(l[b:e_] < lo)
        ku = up[0] if len(up) else 10 ** 9; kd = dw[0] if len(dw) else 10 ** 9
        if ku == kd == 10 ** 9: continue
        d = 1 if ku < kd else -1
        if rand: d = 1 if rng.random() < 0.5 else -1
        ek.append(b + min(ku, kd)); ed.append(d); es.append(R * slm); et.append(R * tpm); ee.append(e_)
    return ek, ed, es, et, ee


def e3(k, m, rand=False):
    ek, ed, es, et, ee = S.build_c3(k, m / k, rand)          # build_c3 stopu R x slm x k
    return ek, ed, es, et, ee


def e4(x, slp, d=1, rand=False):
    ent = F.at_ny(x); ie = F.at_ny(16 * 60 + 55)
    ek = []; ed = []; es = []; ee = []
    for d_ in range(ndays):
        a, e_ = ent[d_], ie[d_]
        if a < 1 or e_ < 0 or e_ <= a: continue
        dd = d if not rand else (1 if rng.random() < 0.5 else -1)
        ek.append(a - 1); ed.append(dd); es.append(c[a - 1] * slp); ee.append(e_)
    return ek, ed, es, np.zeros(len(ek)), ee


if __name__ == '__main__':
    t0 = time.time()
    for W in (30, 45, 60, 90):
        for thr in (0.0, 0.0005, 0.001):
            for En, E in (('11:30', 11 * 60 + 30), ('13:30', 13 * 60 + 30), ('16:00', 16 * 60)):
                for slp in (0.002, 0.003, 0.004, 0.006):
                    run(f'E1 Asya NY18:00 ilk {W} dk esik {thr*100:.2f}% -> NY {En} stop {slp*100:.1f}%', 'E1 Asya momentum',
                        *e1(18 * 60, W, thr, E, slp), dict(W=W, thr=thr, E=E, slp=slp))
                run(f'E1 RASTGELE ilk {W} dk esik {thr*100:.2f}% -> NY {En} stop 0.4%', 'E1 rastgele', *e1(18 * 60, W, thr, E, 0.004, True))
    print('E1', time.time() - t0)
    for S_ in (8 * 60 + 30, 8 * 60 + 45, 9 * 60):
        for W in (15, 20, 30):
            for En, E in (('13:30', 13 * 60 + 30), ('16:00', 16 * 60)):
                for slm in (0.5, 0.75, 1.0, 1.5):
                    for tpm in (0.0, 2.0):
                        run(f'E2 ORB NY {S_//60:02d}:{S_%60:02d} +{W} dk -> NY {En} stop {slm} x hedef {tpm} x', 'E2 ORB',
                            *e2(S_, W, E, slm, tpm), dict(S=S_, W=W, E=E, slm=slm, tpm=tpm))
                run(f'E2 RASTGELE ORB NY {S_//60:02d}:{S_%60:02d} +{W} dk -> NY {En} stop 1.0 x', 'E2 rastgele', *e2(S_, W, E, 1.0, 0.0, True))
    print('E2', time.time() - t0)
    for k in (0.2, 0.25, 0.3, 0.4):
        for m in (0.25, 0.3, 0.4, 0.5, 0.75):
            run(f'E3 Williams k {k} stop {m} x dunku aralik', 'E3 Williams', *e3(k, m), dict(k=k, m=m))
        run(f'E3 RASTGELE Williams k {k} stop 0.4 x', 'E3 rastgele', *e3(k, 0.4, True))
    print('E3', time.time() - t0)
    for x in (13 * 60, 13 * 60 + 30, 14 * 60, 14 * 60 + 30, 15 * 60, 15 * 60 + 30, 16 * 60):
        for slp in (0.0, 0.002, 0.003):
            run(f'E4 gun sonu AL NY {x//60:02d}:{x%60:02d} -> 16:55 stop {slp*100:.1f}%', 'E4 gun sonu AL', *e4(x, slp), dict(x=x, slp=slp))
            run(f'E4 gun sonu SAT NY {x//60:02d}:{x%60:02d} -> 16:55 stop {slp*100:.1f}%', 'E4 gun sonu SAT', *e4(x, slp, -1), dict(x=x, slp=slp))
    print('E4', time.time() - t0)
    df = pd.DataFrame(rows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_65_secim.csv'), index=False, float_format='%.4f')
    out = []
    def yaz(s=''):
        print(s); out.append(s)
    yaz(__doc__.split('\n')[0]); yaz('bp/gun = islem gunu basina fiyatin on binde biri (1 ons), zor spread. A = 2022-24 (secim), B = 2025, C = 2026.')
    for fam, g in df.groupby('aile'):
        yaz(f'{fam:18s} ayar {len(g):3d}  ort bp/gun A {g.A_bp_gun.mean():6.2f}  B {g.B_bp_gun.mean():6.2f}  C {g.C_bp_gun.mean():6.2f}  '
            f'A,B,C hepsi arti {int(((g.A_bp_gun > 0) & (g.B_bp_gun > 0) & (g.C_bp_gun > 0)).sum())}  2022/23/24 her yil arti {int(((g.y2022 > 0) & (g.y2023 > 0) & (g.y2024 > 0)).sum())}')
    open(os.path.join(base, 'altin_65_secim.txt'), 'w').write('\n'.join(out) + '\n')
