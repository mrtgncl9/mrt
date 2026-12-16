"""SURUM 64 EA KURALLARININ DAKIKA DAKIKA TEKRARI (15 Aralik 2026).
Arastirma (altin_pro_portfoy.py) islemleri toplu ve vektorel kuruyordu. Burada EA'nin kendi akisi tek tek taklit edilir:
islem gunu NY 17:00'da baslar; K1 04:31 mumunun acilisinda 03:00 acilisi / 04:30 kapanisi ile karar verir; K2 gun acilisi +- 0.25 x dunku
aralik seviyesine DOKUNDUGU fiyattan girer (EA tikte girer; arastirma bir sonraki mum acilisinda girerdi); K3 18:30 acilisinda alir.
Lot: bakiye x risk % / (stop x 100), alt sinir 0.01 (0.01 riski bakiyenin maxmin'inden buyukse acilmaz; EA varsayilani %10). Gun kapanan kari +300 $ olunca yeni
giris yok. Stoplar dakika ici yolla (yukselen mum acilis -> dip -> tepe -> kapanis). Maliyet: fiyat x spread her islemde bir kez.
Calistirma: BTC1M=<xau1m.pkl> python3 altin_64_ea_tekrar.py [--izgara]   (--izgara: 48 ayar x 54 baslangic, ~12 dk)"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = (nym - 1020) % 1440                                   # islem gunu dakikasi (0 = NY 17:00)
tmin = (t.values.astype('datetime64[m]').astype(np.int64))


def tekrar(t0, t1, risk=0.02, start=200.0, sp=P.SP2, H=300.0, wil_next_open=False, maxmin=0.25, use=(1, 2, 3), k1s=0.004, k3s=0.003,
           k2x=0.5, dloss=0.0, seans_kapat=False):
    i0 = int(np.searchsorted(t.values, np.datetime64(t0))); i1 = int(np.searchsorted(t.values, np.datetime64(t1)))
    bal = start; peak = start; mdd = 0.0
    pos = {}                                                # kenar -> (yon, giris, stop fiyati, lot, giris dk, maliyet)
    trades = []; dayp = {}
    cur = -1; dayOpen = 0.0; R = 0.0; wil = False; done = [False] * 4; wdir = 0; prevH = prevL = 0.0; curH = curL = 0.0
    i03 = -1

    def lot_for(dist):
        risk1 = dist * 100.0
        lot = np.floor(bal * risk / risk1 / 0.01 + 1e-9) * 0.01
        if lot < 0.01:
            if risk1 * 0.01 > maxmin * bal: return 0.0
            lot = 0.01
        return lot

    def close(k, px, j, why):
        nonlocal bal, peak, mdd
        d, e, slp, lot, em, cost = pos.pop(k)
        pnl = ((px - e) * d - cost) * 100.0 * lot
        bal += pnl; dayp[cur] = dayp.get(cur, 0.0) + pnl
        peak = max(peak, bal); mdd = max(mdd, (peak - bal) / peak)
        trades.append((k, t[em], t[j], d, e, px, lot, pnl, why, cur))

    def open_(k, d, px, dist, j):
        if dayp.get(cur, 0.0) >= H or bal < 5.0 or k not in use: return True
        if dloss > 0 and dayp.get(cur, 0.0) <= -dloss: return True
        lot = lot_for(dist)
        if lot <= 0: return True
        pos[k] = (d, px, px - d * dist, lot, j, px * sp)
        return True

    for j in range(max(i0, 1), i1):
        if dn[j] != cur:                                    # yeni islem gunu
            if cur >= 0:
                prevH, prevL = curH, curL
            for k in list(pos):                             # onceki gunden kalan (olmamali)
                close(k, o[j], j, 'eski gun')
            cur = dn[j]; dayOpen = o[j]; curH = h[j]; curL = l[j]
            wil = prevH > prevL; R = prevH - prevL; done = [False] * 4; wdir = 0; i03 = -1
        else:
            curH = max(curH, h[j]); curL = min(curL, l[j])
        s = sm[j]
        # zaman cikislari (mum acilisinda)
        if 1 in pos and s >= ((960 - 1020) % 1440) + 1: close(1, o[j], j, 'NY 16:00')
        if 2 in pos and s >= (1015 - 1020) % 1440: close(2, o[j], j, 'NY 16:55')
        if 3 in pos and tmin[j] - tmin[pos[3][4]] >= 180: close(3, o[j], j, '180 dk')
        # K1
        if nym[j] == 180: i03 = j
        if not done[1] and s >= 691:
            done[1] = True
            if s <= 706 and i03 >= 0 and nym[j - 1] == 270 and dn[j - 1] == cur:
                r = c[j - 1] / o[i03] - 1
                if abs(r) > 0.0005: open_(1, 1 if r > 0 else -1, o[j], o[j] * k1s, j)
        # K3
        if not done[3] and s >= (1110 - 1020) % 1440:
            done[3] = True
            if s <= 105: open_(3, 1, o[j], c[j - 1] * k3s, j)
        # K2 (mum ici: ilk dokunus)
        if wil and not done[2] and s <= (990 - 1020) % 1440:
            up = dayOpen + 0.25 * R; dw = dayOpen - 0.25 * R
            path = (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])
            for p in path:
                if p > up: wdir = 1; break
                if p < dw: wdir = -1; break
            if wdir != 0:
                done[2] = True
                if wil_next_open:
                    if j + 1 < i1: open_(2, wdir, o[j + 1], k2x * R, j + 1)
                else:
                    px = max(o[j], up) if wdir > 0 else min(o[j], dw)
                    open_(2, wdir, px, k2x * R, j)
        # stoplar (dakika ici yol)
        for k in list(pos):
            d, e, slp, lot, em, cost = pos[k]
            if em == j and k != 2: pass
            path = (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])
            if em == j: path = path[1:]
            for q, p in enumerate(path):
                if (d > 0 and p <= slp) or (d < 0 and p >= slp):
                    close(k, p if (q == 0 and em != j) else slp, j, 'stop'); break
        # seans sonu (surum 65): 30 dk'dan uzun bosluktan (gunluk mola, hafta sonu) onceki son mumda acik islem kapanir
        if seans_kapat and pos and j + 1 < n and tmin[j + 1] - tmin[j] >= 30:
            for k in list(pos): close(k, c[j], j, 'seans sonu')
    for k in list(pos): close(k, c[i1 - 1], i1 - 1, 'veri sonu')
    T = pd.DataFrame(trades, columns=['kenar', 'giris', 'cikis', 'yon', 'giris_fiyat', 'cikis_fiyat', 'lot', 'kar', 'neden', 'gun'])
    return bal, mdd, T, pd.Series(dayp)


def izgara():
    """risk % x en kucuk lot risk siniri x kenar secimi; 6 aylik pencereler, her ay basi (Oca 2022 - Haz 2026), 200 $.
    SECIM: 2024-07 oncesi baslangiclar (30); sonrasi (24) kontrol."""
    starts = pd.date_range('2022-01-01', '2026-06-01', freq='MS')
    rows = []
    for rk in (0.01, 0.02, 0.03):
        for mm in (0.10, 0.15, 0.25, 0.40):
            for use in ((1, 2, 3), (2, 3), (1, 3), (1, 2)):
                name = f'r{rk*100:.0f} mm{mm*100:.0f} K{"".join(map(str, use))}'
                for s in starts:
                    e = min(s + pd.DateOffset(months=6), pd.Timestamp('2026-12-11'))
                    bal, mdd, T, dp = tekrar(str(s.date()), str(e.date()), risk=rk, maxmin=mm, use=use)
                    rows.append((name, rk, mm, ''.join(map(str, use)), s, bal, mdd, len(T)))
    return pd.DataFrame(rows, columns=['ayar', 'risk', 'en_kucuk_lot_risk', 'kenarlar', 'baslangic', 'son', 'en_buyuk_dusus', 'islem'])


if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    out = []
    def yaz(s=''):
        print(s); out.append(s)
    yaz(__doc__.split('\n')[0])
    yaz('Spread: zor = fiyatin %0.01 (4 000 $ altinda 0.40 $). Varsayilan (surum 64): risk %1, en kucuk lot riski en fazla %10, gun +300 $.')
    yaz('')
    yaz('A) Sabit 0.01 lot, yil toplam $ (arastirma altin_pro_portfoy: 323 / 428 / 695 / 1202 / 2126):')
    for y in (2022, 2023, 2024, 2025, 2026):
        bal, mdd, T, dp = tekrar(f'{y}-01-01', f'{y+1}-01-01', risk=0.0, start=1e6, H=1e9, maxmin=1.0)
        g = T.groupby('kenar').kar.sum()
        yaz(f'  {y}: toplam {T.kar.sum():8.0f} $  K1 {g.get(1, 0):6.0f}  K2 {g.get(2, 0):6.0f}  K3 {g.get(3, 0):6.0f}  islem {len(T)}')
    yaz('')
    yaz('B) Izgara (--izgara; altin_64_ea_izgara.csv): 200 $, 6 aylik pencereler, ay basi baslangic. Secim 2022-01..2024-06 (30), kontrol 2024-07..2026-06 (24).')
    f = os.path.join(base, 'altin_64_ea_izgara.csv')
    if '--izgara' in sys.argv or not os.path.exists(f):
        izgara().to_csv(f, index=False, float_format='%.4f')
    G = pd.read_csv(f, parse_dates=['baslangic'])
    G['donem'] = np.where(G.baslangic < '2024-07-01', 'secim', 'kontrol')
    S = G.groupby(['ayar', 'donem']).agg(ortanca=('son', 'median'), ust200=('son', lambda x: (x > 200).mean()),
                                          alt100=('son', lambda x: (x < 100).mean()), dusus=('en_buyuk_dusus', 'median')).unstack()
    S = S.sort_values([('ortanca', 'secim'), ('ust200', 'secim')], ascending=False)
    yaz('  ayar (risk, en kucuk lot riski, kenarlar)  | secim: ortanca son, >200 orani, <100 orani | kontrol: ayni')
    for a, r in S.head(12).iterrows():
        yaz(f'  {a:15s} | {r[("ortanca", "secim")]:6.0f} {r[("ust200", "secim")]:.2f} {r[("alt100", "secim")]:.2f} | '
            f'{r[("ortanca", "kontrol")]:6.0f} {r[("ust200", "kontrol")]:.2f} {r[("alt100", "kontrol")]:.2f}')
    yaz('  Secim donemi: risk %1 > %2 > %3 ve uc kenar birlikte (K123) acik ara iyi. En kucuk lot siniri %10 / %15 / %25 / %40 secimde')
    yaz('  ayirt edilemedi (ortanca 409 / 418 / 418 / 418 $, hicbiri 100 $ altinda bitmedi). Siniri "patlamamak" icin en sikisi %10 sectim;')
    yaz('  kontrol donemi de onu destekliyor (100 $ alti %12, %25 ile %33) ama bu secim kontrol donemini gordukten sonra yapildi,')
    yaz('  o yuzden bu tek ayar icin kontrol temiz bir dis-ornek testi degildir. Varsayilan: r1 mm10 K123.')
    yaz('')
    yaz('C) Varsayilan ayarla tam donemler (200 $):')
    for (pn, a, b) in (('2022-24', '2022-01-01', '2025-01-01'), ('2025 - 10 Ara 2026', '2025-01-01', '2026-12-11'),
                       ('1 Oca - 10 Ara 2026', '2026-01-01', '2026-12-11'), ('1 Tem - 10 Ara 2026', '2026-07-01', '2026-12-11'),
                       ('1-10 Ara 2026', '2026-12-01', '2026-12-11')):
        for kw, nm in ((dict(risk=0.01, maxmin=0.10), 'risk %1, sinir %10'), (dict(risk=0.02, maxmin=0.25), 'risk %2, sinir %25')):
            bal, mdd, T, dp = tekrar(a, b, **kw)
            yaz(f'  {pn:20s} {nm:18s}: 200 -> {bal:7.0f} $  en buyuk dusus %{mdd*100:3.0f}  islem {len(T):5d}  +300 gun {int((dp >= 300).sum()):2d}  '
                f'kazanan gun %{(dp > 0).mean()*100:4.1f}')
    yaz('')
    yaz('D) Baslangic parasi (varsayilan ayar, 6 aylik pencereler):')
    starts = pd.date_range('2022-01-01', '2026-06-01', freq='MS')
    for st in (200, 500, 1000, 2000):
        res = []
        for s in starts:
            e = min(s + pd.DateOffset(months=6), pd.Timestamp('2026-12-11'))
            bal, mdd, T, dp = tekrar(str(s.date()), str(e.date()), risk=0.01, maxmin=0.10, start=float(st))
            res.append((s, bal, mdd, (bal - st) / len(pd.bdate_range(s, e)), int((dp >= 300).sum())))
        R = pd.DataFrame(res, columns=['s', 'bal', 'mdd', 'pd', 'g300'])
        for nm, m in (('2022-01..2024-06', R.s < '2024-07-01'), ('2024-07..2026-06', R.s >= '2024-07-01')):
            x = R[m]
            yaz(f'  {st:5d} $ {nm}: ortanca son {x.bal.median():6.0f} $  kazancli %{(x.bal > st).mean()*100:3.0f}  '
                f'yarisindan azi %{(x.bal < st / 2).mean()*100:3.0f}  is gunu basina {x.pd.mean():+5.2f} $  dusus ort %{x.mdd.mean()*100:3.0f}  '
                f'+300 gun / 6 ay {x.g300.mean():.1f}')
    yaz('')
    bal, mdd, T, dp = tekrar('2026-01-01', '2026-12-11', risk=0.01, maxmin=0.10)
    T['ay'] = pd.to_datetime(T.giris).dt.to_period('M').astype(str)
    yaz('E) 1 Oca 2026 baslangic, varsayilan, ay ay:')
    b0 = 200.0
    for ay, g in T.groupby('ay'):
        b0 += g.kar.sum()
        yaz(f'  {ay}: {g.kar.sum():+8.1f} $  bakiye {b0:8.1f} $  islem {len(g)}')
    T.to_csv(os.path.join(base, 'altin_64_ea_tekrar_2026.csv'), index=False, float_format='%.2f')
    yaz('')
    yaz('F) K2 giris: dokundugu fiyat (EA) yerine bir sonraki mum acilisi (arastirma), 0.01 sabit, yil toplam K2 $:')
    for y in (2022, 2023, 2024, 2025, 2026):
        _, _, T1, _ = tekrar(f'{y}-01-01', f'{y+1}-01-01', risk=0.0, start=1e6, H=1e9, maxmin=1.0)
        _, _, T2, _ = tekrar(f'{y}-01-01', f'{y+1}-01-01', risk=0.0, start=1e6, H=1e9, maxmin=1.0, wil_next_open=True)
        yaz(f'  {y}: EA (dokunus) {T1[T1.kenar == 2].kar.sum():7.0f} $   sonraki acilis {T2[T2.kenar == 2].kar.sum():7.0f} $')
    open(os.path.join(base, 'altin_64_ea_tekrar.txt'), 'w').write('\n'.join(out) + '\n')
