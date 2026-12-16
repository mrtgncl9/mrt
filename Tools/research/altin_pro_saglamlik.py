"""15 Aralik 2026: altin_pro_aileler.py'de 2022-24 kuralina uyup 2025 ve 2026'da da arti kalan adaylarin SAGLAMLIK testi:
 C1 ASYA SAATI ALIS (UTC 23:00 / NY 18:00-21:00): giris saati kaydirilinca, tutma suresi degisince ayni mi? Gunluk ara (rollover)
    sonrasi genis spread riskine karsi NY saatine gore de.
 C2 LONDON ACILIS MOMENTUMU (NY 03:00 = London 08:00): ilk W dk getirisi esigi asarsa o yonde, NY E'ye kadar, stop %S.
 C3 WILLIAMS VOLATILITE KIRILIMI: gun acilisi +- k x dunku aralik, stop m x k x aralik, gun sonu cikis.
 C4 AVRUPA OGLE ALIS (UTC 11:00 / NY 06:00-08:00).
Her biri: 3 spread (panel %0.0054, zor %0.01, cok zor %0.015), yil yil; ayrica ayni saatte RASTGELE yon (C2, C3) karsilastirmasi.
  BTC1M=<altin 1 dk pkl> python3 -I altin_pro_saglamlik.py   (sonuc: altin_pro_saglamlik.csv)"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P
import altin_pro_aileler as F      # veri ve yardimcilar (ayni D)

D = F.D; o, h, l, c = F.o, F.h, F.l, F.c; n = F.n; ndays = F.ndays; day_first = F.day_first; day_last = F.day_last
SPS = (('panel', P.SP), ('zor', P.SP2), ('cok zor', 0.00015))
rows = []
rng = np.random.default_rng(7)


def run(name, fam, ek, ed, esl, etp, eend, extra=None):
    ek = np.asarray(ek, np.int64); o_ = np.argsort(ek, kind='stable')
    ek = ek[o_]; ed = np.asarray(ed, np.int64)[o_]; esl = np.asarray(esl, float)[o_]; etp = np.asarray(etp, float)[o_]; eend = np.asarray(eend, np.int64)[o_]
    ok = (ek >= 0) & (eend > ek); ek, ed, esl, etp, eend = ek[ok], ed[ok], esl[ok], etp[ok], eend[ok]
    for spn, sp in SPS:
        r = P.sim(o, h, l, c, ek, ed, esl, etp, eend, sp)
        s = P.stats(D, r, name); s['aile'] = fam; s['spread'] = spn
        if extra: s.update(extra)
        rows.append(s)


def build_c2(S, W, thr, E, slp, rand=False):
    i0 = F.at_ny(S); i1 = F.at_ny((S + W) % 1440); ie = F.at_ny(E)
    ek = []; ed = []; ee = []
    for d_ in range(ndays):
        a, b, e_ = i0[d_], i1[d_], ie[d_]
        if a < 0 or b < 0 or e_ < 0 or e_ <= b: continue
        r_ = c[b] / o[a] - 1
        if abs(r_) <= thr or r_ == 0: continue
        dd = int(np.sign(r_))
        if rand: dd = 1 if rng.random() < 0.5 else -1
        ek.append(b); ed.append(dd); ee.append(e_)
    ek = np.array(ek, np.int64)
    return ek, np.array(ed), c[ek] * slp if len(ek) else np.array([]), np.zeros(len(ek)), np.array(ee)


def build_c3(k, slm, rand=False):
    ek = []; ed = []; es = []; ee = []
    for d_ in range(1, ndays):
        a = day_first[d_]; e_ = day_last[d_]; R = F.dh[d_ - 1] - F.dl[d_ - 1]
        if R <= 0 or e_ - a < 60: continue
        up = np.flatnonzero(h[a:e_] > o[a] + k * R); dw = np.flatnonzero(l[a:e_] < o[a] - k * R)
        ku = up[0] if len(up) else 10 ** 9; kd = dw[0] if len(dw) else 10 ** 9
        if ku == kd == 10 ** 9: continue
        dd = 1 if ku < kd else -1
        if rand: dd = 1 if rng.random() < 0.5 else -1
        ek.append(a + min(ku, kd)); ed.append(dd); es.append(R * slm * k); ee.append(e_)
    return np.array(ek), np.array(ed), np.array(es), np.zeros(len(ek)), np.array(ee)


if __name__ == '__main__':
    t0 = time.time()
    # C1 / C4: saat alis (UTC ve NY)
    for base, hrs in (('UTC', [(22, 30), (23, 0), (23, 15), (23, 30), (0, 0), (0, 30), (1, 0), (10, 0), (10, 30), (11, 0), (11, 30), (12, 0)]),
                      ('NY', [(18, 0), (18, 30), (19, 0), (19, 30), (20, 0), (21, 0), (6, 0), (6, 30), (7, 0), (7, 30)])):
        for H, Mi in hrs:
            x = H * 60 + Mi
            if base == 'UTC':
                ent = F.at_utc(x)
            else:
                ent = F.at_ny(x); ent = ent[ent >= 0]
            for hold in (60, 90, 120, 180):
                for slp in (0.0, 0.003):
                    ek = ent - 1
                    run(f'C{"1" if (H >= 18 or H <= 1) else "4"} {base} {H:02d}:{Mi:02d} AL {hold} dk stop {slp*100:.1f}%', 'C1/C4 saat alis', ek,
                        np.ones(len(ek)), c[ek] * slp, np.zeros(len(ek)), np.minimum(ent + hold - 1, n - 1))
    print('C1/C4', time.time() - t0)
    # C2 London momentum komsulugu
    for W in (15, 30, 45, 60, 90):
        for thr in (0.0005, 0.001, 0.0015, 0.002, 0.003):
            for En, E in (('11:30', 11 * 60 + 30), ('13:30', 13 * 60 + 30), ('16:00', 16 * 60)):
                for slp in (0.002, 0.003, 0.004, 0.006, 0.0):
                    run(f'C2 London NY03:00 ilk {W} dk esik {thr*100:.2f}% -> NY {En} stop {slp*100:.1f}%', 'C2 London momentum',
                        *build_c2(3 * 60, W, thr, E, slp))
                run(f'C2 RASTGELE YON London ilk {W} dk esik {thr*100:.2f}% -> NY {En} stop 0.4%', 'C2 rastgele', *build_c2(3 * 60, W, thr, E, 0.004, True))
    # farkli seans: Frankfurt 02:00 NY, London 02:30, 03:30, 04:00
    for S in (2 * 60, 2 * 60 + 30, 3 * 60 + 30, 4 * 60):
        run(f'C2 baslangic NY {S//60:02d}:{S%60:02d} ilk 60 dk esik 0.10% -> NY 16:00 stop 0.4%', 'C2 London momentum', *build_c2(S, 60, 0.001, 16 * 60, 0.004))
    print('C2', time.time() - t0)
    # C3 Williams komsulugu
    for k in (0.2, 0.25, 0.3, 0.35, 0.4):
        for slm in (0.5, 0.75, 1.0, 1.5, 2.0):
            run(f'C3 Williams k {k} stop {slm} x', 'C3 Williams', *build_c3(k, slm))
        run(f'C3 RASTGELE YON Williams k {k} stop 1.0 x', 'C3 rastgele', *build_c3(k, 1.0, True))
    print('C3', time.time() - t0)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_pro_saglamlik' + os.environ.get('CIKTI_EK', '') + '.csv'), index=False, float_format='%.4f')
    print(len(df), time.time() - t0)
