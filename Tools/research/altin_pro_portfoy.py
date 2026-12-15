"""15 Aralik 2026: secilen 3 kenarin (sadece 2022-24 komsuluk ortalamasiyla) PORTFOYU ve 200 $ hesapta PARA YONETIMI.
 K1 LONDON MOMENTUM: NY 03:00 + ilk 90 dk getirisi %0.05 ustu -> o yonde, NY 16:00'da kapat, stop %0.4.
 K2 WILLIAMS KIRILIMI: islem gunu acilisi (NY 17:00) +- 0.25 x dunku aralik ilk asilan yon, stop 0.5 x dunku aralik, gun sonu kapat.
 K3 ASYA ALISI: NY 18:30'da AL, 180 dk tut, stop %0.3.
Islem basina risk = bakiyenin f'i (stop mesafesine gore lot, en az 0.01, en fazla teminatin %90'i / 3); bakiye her islemle buyur.
Baslangic 200 $, iki donem: 2022-24 (secim) ve 2025 - 10 Ara 2026 (secimden sonra). Gunluk hedef +300 $: o gun yeni islem acilmaz.
  BTC1M=<altin 1 dk pkl> python3 -I altin_pro_portfoy.py   (sonuc: altin_pro_portfoy.csv / _islemler.csv)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import pro_lib as P
import altin_pro_aileler as F
import altin_pro_saglamlik as S

D = F.D; o, h, l, c = F.o, F.h, F.l, F.c; n = F.n
base = os.path.dirname(os.path.abspath(__file__))


def kenarlar(sp):
    out = []
    ek, ed, es, et, ee = S.build_c2(3 * 60, 90, 0.0005, 16 * 60, 0.004)
    out.append(('K1 London momentum', ek, ed, es, et, ee))
    ek, ed, es, et, ee = S.build_c3(0.25, 2.0)
    out.append(('K2 Williams kirilim', ek, ed, es, et, ee))
    ent = F.at_ny(18 * 60 + 30); ent = ent[ent >= 0]; ek = ent - 1
    out.append(('K3 Asya alisi', ek, np.ones(len(ek), np.int64), c[ek] * 0.003, np.zeros(len(ek)), np.minimum(ent + 179, n - 1)))
    T = []
    for nm, ek, ed, es, et, ee in out:
        ek = np.asarray(ek, np.int64); o_ = np.argsort(ek, kind='stable')
        r = P.sim(o, h, l, c, ek[o_], np.asarray(ed, np.int64)[o_], np.asarray(es, float)[o_], np.asarray(et, float)[o_], np.asarray(ee, np.int64)[o_], sp)
        rk, rd, rp, rr, rx = r
        # stop mesafesi (lot icin) giris sirasina gore
        smap = dict(zip(ek[o_].tolist(), np.asarray(es, float)[o_].tolist()))
        for i in range(len(rk)):
            T.append((nm, int(rk[i]) + 1, int(rx[i]), int(rd[i]), float(rp[i]), float(smap[int(rk[i])]), float(o[rk[i] + 1])))
    T = pd.DataFrame(T, columns=['kenar', 'giris', 'cikis', 'yon', 'kar_ons', 'stop_ons', 'fiyat'])
    T['zaman'] = D['t'][T.giris.values]; T['cikis_zaman'] = D['t'][T.cikis.values]
    T['gun'] = D['tday'][T.giris.values]
    return T.sort_values('giris').reset_index(drop=True)


def hesap(T, f, start, t0, t1, H=300.0, lev=2000.0):
    """olay sirali hesap: girislerde lot, cikista kar. Gunluk hedef: o gunun kapanan kari >= H ise yeni giris yok."""
    T = T[(T.zaman >= t0) & (T.zaman < t1)]
    ev = []
    for i, r in T.iterrows():
        ev.append((r.giris, 1, i)); ev.append((r.cikis, 2, i))
    ev.sort()
    bal = start; lots = {}; dayp = {}; curve = []; peak = start; mdd = 0.0; dead = False
    for t, typ, i in ev:
        r = T.loc[i]
        if typ == 1:
            if dead or dayp.get(r.gun, 0.0) >= H: continue
            risk1 = r.stop_ons * 100.0                                       # 1 lot stop riski $
            lot = np.floor(f * bal / risk1 / 0.01 + 1e-9) * 0.01
            if lot < 0.01:
                if risk1 * 0.01 > 0.25 * bal: continue                       # en kucuk lot bile bakiyenin %25'inden fazla risk: girme
                lot = 0.01
            mx = np.floor(bal * lev * 0.9 / (r.fiyat * 100.0) / 3 / 0.01) * 0.01
            lot = min(lot, mx)
            if lot < 0.01: continue
            lots[i] = lot
        elif i in lots:
            pnl = r.kar_ons * 100.0 * lots.pop(i)
            bal += pnl; dayp[r.gun] = dayp.get(r.gun, 0.0) + pnl
            curve.append((r.cikis_zaman, bal))
            peak = max(peak, bal); mdd = max(mdd, (peak - bal) / peak)
            if bal < 5.0: dead = True
    days = pd.Series(dayp)
    return bal, mdd, days, curve


if __name__ == '__main__':
    pd.set_option('display.width', 220)
    rows = []
    for spn, sp in (('panel', P.SP), ('zor', P.SP2)):
        T = kenarlar(sp)
        if spn == 'zor':
            T.to_csv(os.path.join(base, 'altin_pro_portfoy_islemler.csv'), index=False, float_format='%.4f')
        # 0.01 lot sabit (1 ons): kenar ve yil bazinda $
        T['yil'] = T.zaman.dt.year
        tab = T.pivot_table(index='kenar', columns='yil', values='kar_ons', aggfunc='sum').round(0)
        print(f'\n[{spn}] 0.01 lot (1 ons) SABIT: yil yil toplam $  (islem/gun: ' +
              ', '.join(f'{k} {len(g) / D["tday"][D["year"] >= 2022].nunique():.2f}' for k, g in T.groupby('kenar')) + ')')
        tab.loc['TOPLAM'] = tab.sum()
        print(tab.to_string())
        dp = T.groupby(['gun', 'kenar']).kar_ons.sum().unstack().fillna(0)
        print('gunluk kar korelasyonu:\n', dp.corr().round(2).to_string())
        for (pn, t0, t1) in (('2022-24 (secim)', '2022-01-01', '2025-01-01'), ('2025 - 10 Ara 2026 (sonra)', '2025-01-01', '2026-12-11')):
            for f in (0.01, 0.02, 0.05, 0.10, 0.20):
                bal, mdd, days, curve = hesap(T, f, 200.0, t0, t1)
                nd = D['tday'][(D['t'] >= t0) & (D['t'] < t1)].nunique()
                cv = pd.Series([b for _, b in curve], index=[t for t, _ in curve]) if curve else pd.Series(dtype=float)
                m300 = (days >= 299.5).mean() * len(days) / nd if len(days) else 0.0
                last = cv[cv.index >= cv.index[-1] - pd.Timedelta(days=30)] if len(cv) else cv
                rows.append(dict(spread=spn, donem=pn, risk=f, son=round(bal, 2), en_buyuk_dusus=round(mdd, 3), gun_300=round(m300, 4),
                                 gun_ort=round((bal - 200) / nd, 2), son_30_gun_kar=round(last.iloc[-1] - last.iloc[0], 2) if len(last) > 1 else 0.0,
                                 en_kotu_gun=round(days.min(), 2) if len(days) else 0, ilk_300_gun=str(days[days >= 299.5].index.min())[:10] if (days >= 299.5).any() else '-'))
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(base, 'altin_pro_portfoy.csv'), index=False)
    print('\nHESAP (200 $ baslangic, islem basina risk = bakiyenin %):')
    print(R.to_string(index=False))
