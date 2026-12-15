"""15 Aralik 2026: "Zarar ediyor, test devam et" (surum 61). SURUM 61 SEPETININ AYARLARI, 5 YIL (Ocak 2022 - 10 Aralik 2026):
yon kurali (2 saat / 4 saat trend yonunde RSI geri donusu, esik %0 / 0.1 / 0.2, RSI 72/28 ve 75/25) x sepet hedefi (+20 / 30 / 40 / 60 $)
x kurtarma (-150 -> -50, yok, -100 -> -20, -80 -> 0) x emir sayisi (5 / 3 x 0.03) x tur riski (200 / 100 $). Gun +300, kilit 100 $ / %75,
risk biterse yeniden ayni para (batma sayilir). Ayar 2022-24'e gore SECILIR, 2025-26 ve 1-10 Ara 2026 sonradan bakilir (dogrulama).
Panel spreadi 0.20 $ ve zor test spreadi 0.37 $. Ayrica surum 61 ay ay (altin_61_zarar_ay.csv) ve spread etkisi (altin_61_zarar_spread.csv).
  python3 -I altin_61_zarar.py  (sonuc: altin_61_zarar.csv, _ay.csv, _spread.csv; ozet altin_61_zarar.txt)"""
import sys, os, time, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_yon_uzun import run18
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    def tf(P, thr, Hh):
        ex = np.where(rsi > Hh, -1, np.where(rsi < 100 - Hh, 1, 0))
        ch = (cs / cs.shift(P) - 1).fillna(0).values * 100
        st = np.where(ch > thr, 1, np.where(ch < -thr, -1, 0))
        return np.where(ex == st, ex, 0).astype(np.int64)
    sigs = {}
    for Hh, P, thr in itertools.product((72, 75), (120, 240), (0.0, 0.1, 0.2)):
        sigs[f'{Hh}/{100 - Hh} {P // 60} saat %{thr}'] = tf(P, thr, Hh)
    vd = np.flatnonzero(T.valid); yr = A.yrs[vd]; years = [2022, 2023, 2024, 2025, 2026]
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for (nm, sig), tg, (rR, rT), nord, stake, sp in itertools.product(sigs.items(), (20.0, 30.0, 40.0, 60.0),
            ((150.0, -50.0), (0.0, 0.0), (100.0, -20.0), (80.0, 0.0)), (5, 3), (200.0, 100.0), (0.000054, 0.0001)):
        if rR >= stake: continue
        ys = []; ns = []; nw = []
        for y in years:
            dd = vd[yr == y]
            net, bk, bd, br, bt = run18(o, h, l, c, sig, T.win, T.dstart, A.D0[dd[0]], A.D1[dd[-1]], 3.0, nord, tg, sp, 300.0, 0.75, 100.0, stake, rR, rT)
            ys.append((net, len(dd))); ns.append(len(bk)); nw.append(int((bt == 2).sum()))
        net, bk, bd, br, bt = run18(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nord, tg, sp, 300.0, 0.75, 100.0, stake, rR, rT)
        ga = sum(v for v, _ in ys[:3]) / sum(n for _, n in ys[:3]); gb = sum(v for v, _ in ys[3:]) / sum(n for _, n in ys[3:])
        rows.append(dict(spread=('panel 0.20 $' if sp < 0.00006 else 'zor 0.37 $'), yon=nm, hedef=tg, kurtarma=f'{-rR:.0f}->{rT:.0f}' if rR > 0 else 'yok', emir=nord, risk=stake,
                         gun_a=ga, gun_b=gb, **{str(y): v / n for y, (v, n) in zip(years, ys)}, arti_yil=sum(v > 0 for v, _ in ys),
                         sepet_gun=sum(ns) / sum(n for _, n in ys), batma=sum(nw), aralik=net, aralik_batma=int((bt == 2).sum())))
    df = pd.DataFrame(rows)
    base = os.path.dirname(os.path.abspath(__file__))
    df.to_csv(os.path.join(base, 'altin_61_zarar.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 300); pd.set_option('display.max_rows', 200)
    p = df[df.spread == 'panel 0.20 $']; q = df[df.spread == 'zor 0.37 $'].set_index(['yon', 'hedef', 'kurtarma', 'emir', 'risk'])
    p = p.join(q[['gun_a', 'gun_b']].rename(columns={'gun_a': 'zor_a', 'gun_b': 'zor_b'}), on=['yon', 'hedef', 'kurtarma', 'emir', 'risk'])
    s61 = p[(p.yon == '72/28 2 saat %0.1') & (p.hedef == 20) & (p.kurtarma == '-150->-50') & (p.emir == 5) & (p.risk == 200)]
    print('SURUM 61:'); print(s61.round(2).to_string(index=False))
    print('2022-24 ve zor 2022-24 ikisine gore en iyi 25 (secim sadece 2022-24):')
    p['sec'] = p[['gun_a', 'zor_a']].min(axis=1)
    print(p.sort_values('sec', ascending=False).head(25).round(2).to_string(index=False))
    print('ayar sayisi', len(p), '2022-24 arti', int((p.gun_a > 0).sum()), 'ikisi de arti', int(((p.gun_a > 0) & (p.gun_b > 0)).sum()),
          'zor ikisi de arti', int(((p.zor_a > 0) & (p.zor_b > 0)).sum()))
    for col in ('hedef', 'kurtarma', 'emir', 'risk', 'yon'):
        print(p.groupby(col)[['gun_a', 'gun_b', 'zor_a', 'zor_b', 'sepet_gun']].mean().round(2).to_string())
    print('2022-24 ile 2025-26 sonuclarinin sira korelasyonu (288 ayar): panel', round(p.gun_a.corr(p.gun_b, method='spearman'), 2),
          'zor', round(p.zor_a.corr(p.zor_b, method='spearman'), 2), '(0 = gecmiste iyi olan ayar sonra iyi degil)')
    # SURUM 61 AY AY ve SPREAD ETKISI (tek parca 2022 - 10 Ara 2026; 200 $ biterse yeniden 200 $)
    s61 = sigs['72/28 2 saat %0.1']; k0 = A.D0[vd[0]]; k1 = A.D1[vd[-1]]
    mon = M.index.year.values * 100 + M.index.month.values
    arows = []; srows = []
    for spd, lab in ((0.0, 'spread yok'), (0.00003, '0.11 $'), (0.000054, 'panel 0.20 $'), (0.0001, 'zor 0.37 $'), (0.00015, '0.55 $'), (0.0002, '0.74 $')):
        net, bk, bd, br, bt = run18(o, h, l, c, s61, T.win, T.dstart, k0, k1, 3.0, 5, 20.0, spd, 300.0, 0.75, 100.0, 200.0, 150.0, -50.0)
        mm = pd.Series(br).groupby(mon[bk]).sum()
        allm = pd.Series(0.0, index=sorted(set(mon[A.D0[vd]].tolist()))); allm.loc[mm.index] = mm.values
        neg = (allm < 0).values; run = 0; best = 0
        for x in neg:
            run = run + 1 if x else 0; best = max(best, run)
        srows.append(dict(spread=lab, gun_ort=net / len(vd), sepet=len(bk), kazanan=float((br > 0).mean()), batma=int((bt == 2).sum()),
                          kurtarma=int((bt == 1).sum()), eksi_ay=float(neg.mean()), en_kotu_ay=float(allm.min()), en_iyi_ay=float(allm.max()),
                          ust_uste_eksi_ay=best))
        if lab == 'panel 0.20 $':
            arows = [dict(ay=int(k), net=float(v)) for k, v in allm.items()]
    sf = pd.DataFrame(srows); af = pd.DataFrame(arows)
    sf.to_csv(os.path.join(base, 'altin_61_zarar_spread.csv'), index=False, float_format='%.4f')
    af.to_csv(os.path.join(base, 'altin_61_zarar_ay.csv'), index=False, float_format='%.2f')
    print(sf.round(3).to_string(index=False))
    af['yil'] = af.ay // 100
    print(af.pivot_table(index='yil', columns=af.ay % 100, values='net').round(0).to_string())
    print(f'{time.time() - t0:.0f} sn')
