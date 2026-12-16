"""SURUM 71: "GUNDE EN AZ 50 SAGLAM ISLEM KOVALAMALI" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Soru: gunde 50+ islem acan bir kural, 0.20 $ (panel) / 0.37 $ (zor) spread odeyerek arti kalabilir mi?
Kural: takilinca (TR 10:00 = NY 02:00 kis) ya da kirilim olunca, islemler arka arkaya: biri kapaninca sonraki mumun acilisinda yenisi.
Her islem: stop k $ (fiyat), hedef m x k $. NY 16:55'te ya da seans bitince durur. 0.01 lot: fiyatta 1 $ = 1 $.
Yon (her islem icin): kirilim = gunun ilk kirilim yonu (surum 66-70'in tek kenari); ters = tersi (rastgele karsilastirmasi icin
iki yonun ortalamasi); mom5 = son 5 dk yonu; geri5 = son 5 dk'nin tersi.
Gunluk zarar siniri L $ (0.01 lotta; 0 = yok): gun zarari L'ye ulasinca o gun durur. Spread her islemde bir kez.
Dakika ici yol: yukselen mumda acilis -> dip -> tepe -> kapanis, dusende acilis -> tepe -> dip -> kapanis (ayni mumda hem stop hem hedef
mumkunse yol belirler; k kucukse bu varsayim sonucu etkiler).
Secim yalniz A (2022-24) ile; B 2025, C 2026 dogrulama.
  BTC1M=<duzeltilmis pkl> python3 -I altin_71_elli.py   -> altin_71_elli.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = ((nym - 1020) % 1440).astype(np.int64)
tmin = t.values.astype('datetime64[m]').astype(np.int64)
K = 0.25
EXIT_S = (1015 - 1020) % 1440
LAST_S = (990 - 1020) % 1440
T_ATT = (2 * 60 - 1020) % 1440


@njit(cache=True)
def run_day(o, h, l, c, sm, tmin, j0, b, dday, mode, k, m, spf, lossL, exit_s, last_s):
    """j0: ilk giris mumu. Donus: islem sayisi, kazanan, gun kari (0.01 lot $)."""
    nn = len(c)
    j = j0; cnt = 0; win = 0; tot = 0.0
    pts = np.empty(4)
    while j < b and sm[j] <= last_s:
        if mode == 0: d = dday
        elif mode == 1: d = -dday
        elif mode == 2: d = 1 if o[j] >= o[max(j - 5, 0)] else -1
        else: d = -1 if o[j] >= o[max(j - 5, 0)] else 1
        e = o[j]; cost = e * spf
        tpp = e + d * (m * k + cost); slp = e - d * (k - cost)   # net: hedef +m x k $, stop -k $ (spread dahil)
        done = False; x = 0.0; jj = j
        while jj < b:
            if jj > j and sm[jj] >= exit_s:
                x = o[jj]; done = True; break
            pts[0] = o[jj]
            if c[jj] >= o[jj]:
                pts[1] = l[jj]; pts[2] = h[jj]
            else:
                pts[1] = h[jj]; pts[2] = l[jj]
            pts[3] = c[jj]
            hit = False
            for q in range(1 if jj == j else 0, 4):
                p = pts[q]
                if (d > 0 and p <= slp) or (d < 0 and p >= slp):
                    x = p if q == 0 else slp; hit = True; break
                if (d > 0 and p >= tpp) or (d < 0 and p <= tpp):
                    x = p if q == 0 else tpp; hit = True; break
            if hit: break
            if jj + 1 >= nn or tmin[jj + 1] - tmin[jj] >= 30:
                x = c[jj]; done = True; break
            jj += 1
        if jj >= b: x = c[b - 1]; done = True; jj = b - 1
        pnl = ((x - e) * d - cost) * 1.0                    # 0.01 lot: fiyatta 1 $ = 1 $
        cnt += 1; tot += pnl
        if pnl > 0: win += 1
        if done: break
        if lossL > 0 and tot <= -lossL: break
        j = jj + 1
        if j < nn and j < b and tmin[j] - tmin[jj] >= 30: break
    return cnt, win, tot


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
days = []
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, d = -1, 0
    for j in range(a, b):
        if sm[j] > LAST_S: break
        if h[j] > up and l[j] < dw: d = -1 if c[j] >= o[j] else 1; jx = j; break
        if h[j] > up: d = 1; jx = j; break
        if l[j] < dw: d = -1; jx = j; break
    jT = a + int(np.searchsorted(sm[a:b], T_ATT))
    days.append((pd.Timestamp(t[a]), a, b, jx, d, jT, R))
GUN = pd.DatetimeIndex([x[0] for x in days])
PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'))
MODES = ('kirilim', 'ters', 'mom5', 'geri5')
KS = (0.5, 1.0, 1.5, 2.0, 3.0, 5.0, -10.0, -15.0, -20.0, -30.0)    # eksi: k = dunku aralik / |deger| (fiyata gore olcekli)
MS = (1.0, 0.5, 2.0)
LOSS = (0.0, 20.0, 66.0)

out = []
def yaz(x=''):
    print(x); out.append(x)

yaz(__doc__.split('\n')[0]); yaz(f'{len(days)} islem gunu. Baslangic: TR 10:00 (kirilim olduysa) ya da kirilim ani; kirilim yoksa o gun islem yok.'); yaz('')
rows = []
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    for mi, mode in enumerate(MODES):
        for k in KS:
            for m in MS:
                for L in LOSS:
                    res = np.zeros((len(days), 3))
                    for i, (g, a, b, jx, d, jT, R) in enumerate(days):
                        if d == 0: continue
                        kk = R / -k if k < 0 else k
                        j0 = max(jx + 1, jT)
                        if j0 >= b or sm[j0] > LAST_S: continue
                        res[i] = run_day(o, h, l, c, sm, tmin, j0, b, d, mi, kk, m, spf, L, EXIT_S, LAST_S)
                    for pn, a0, b0 in PER:
                        sel = (GUN >= a0) & (GUN < b0)
                        r = res[sel]
                        rows.append((sname, mode, k, m, L, pn, r[:, 0].mean(), r[:, 1].sum() / max(1, r[:, 0].sum()), r[:, 2].mean(),
                                     (r[:, 2] < 0).mean(), (r[:, 0] >= 50).mean(), r[:, 2].sum() / max(1, r[:, 0].sum())))
X = pd.DataFrame(rows, columns=['spread', 'yon', 'k', 'm', 'L', 'donem', 'islem', 'kazanan', 'gun', 'eksi_gun', 'gun50', 'islem_basina'])

yaz('Gunde 50+ islem acan ayarlar (A\'da ortalama >= 50), 0.01 lot, gunde $ (panel spread), gunluk zarar siniri yok:')
yaz('  yon      k    m   | A: islem/gun  kazanan %  gunde $  eksi gun % | B 2025 gunde $ | C 2026 gunde $ | D son 30 gun | zor spread A / B / C')
A = X[(X.donem == 'A 2022-24') & (X.spread == 'panel') & (X.L == 0)]
for _, r in A[A.islem >= 50].sort_values('gun', ascending=False).iterrows():
    def g(pn, sp='panel'):
        return X[(X.spread == sp) & (X.yon == r.yon) & (X.k == r.k) & (X.m == r.m) & (X.L == 0) & (X.donem == pn)].iloc[0]
    yaz(f'  {r.yon:7s} {r.k:4.1f} {r.m:4.1f} | {r.islem:6.1f}       %{r.kazanan*100:4.1f}   {r.gun:+7.2f}   %{r.eksi_gun*100:4.1f}    '
        f'| {g("B 2025").gun:+7.2f}        | {g("C 2026").gun:+7.2f}        | {g("D son 30 gun").gun:+7.2f}      '
        f'| {g("A 2022-24", "zor").gun:+6.2f} / {g("B 2025", "zor").gun:+6.2f} / {g("C 2026", "zor").gun:+6.2f}')
yaz('')
yaz('Butun ayarlar: islem sayisi ve gunde $ (A, panel, sinir yok); yon basina en iyi 3:')
for mode in MODES:
    q = A[A.yon == mode].sort_values('gun', ascending=False).head(3)
    for _, r in q.iterrows():
        yaz(f'  {mode:7s} k {r.k:3.1f} m {r.m:3.1f}: {r.islem:5.1f} islem/gun, kazanan %{r.kazanan*100:4.1f}, gunde {r.gun:+6.2f} $, islem basina {r.islem_basina:+5.3f} $')
yaz('')
yaz('Islem sayisi arttikca (A, panel, kirilim yonu, m 1, sinir yok): k -> islem/gun, islem basina $, gunde $; rastgele (kirilim+ters)/2:')
for k in KS:
    r = A[(A.yon == 'kirilim') & (A.k == k) & (A.m == 1.0)].iloc[0]
    r2 = A[(A.yon == 'ters') & (A.k == k) & (A.m == 1.0)].iloc[0]
    yaz(f'  k {k:3.1f} $: {r.islem:5.1f} islem/gun, islem basina {r.islem_basina:+6.3f} $, gunde {r.gun:+7.2f} $ | rastgele gunde {(r.gun + r2.gun) / 2:+7.2f} $')
yaz('')
yaz('Gunluk zarar siniri 66 $ (0.01 lotta), en cok islem acan 50+ ayarlar, donemler (panel):')
Z = X[(X.spread == 'panel') & (X.L == 66.0)]
ZA = Z[(Z.donem == 'A 2022-24') & (Z.islem >= 50)].sort_values('gun', ascending=False).head(6)
for _, r in ZA.iterrows():
    line = f'  {r.yon:7s} k {r.k:3.1f} m {r.m:3.1f}:'
    for pn, _, _ in PER:
        q = Z[(Z.yon == r.yon) & (Z.k == r.k) & (Z.m == r.m) & (Z.donem == pn)].iloc[0]
        line += f' | {pn[:6]} {q.islem:5.1f} islem {q.gun:+6.2f} $ eksi gun %{q.eksi_gun*100:3.0f}'
    yaz(line)
yaz('')
yaz('Stop fiyata gore olcekli (k = dunku aralik / N), m 1, panel spread: islem/gun ve gunde $ (0.01 lot); gunluk zarar siniri yok / 20 $ / 66 $:')
for mode in ('kirilim', 'ters', 'geri5'):
    for k in (-10.0, -15.0, -20.0, -30.0):
        for L in LOSS:
            line = f'  {mode:7s} aralik/{-k:2.0f} sinir {L:3.0f}:'
            for pn, _, _ in PER:
                q = X[(X.spread == 'panel') & (X.yon == mode) & (X.k == k) & (X.m == 1.0) & (X.L == L) & (X.donem == pn)].iloc[0]
                line += f' | {pn[:6]} {q.islem:5.1f} islem {q.gun:+6.2f} $ eksi %{q.eksi_gun*100:3.0f}'
            yaz(line)
    yaz('')
yaz('Olcekli, m 0.5 / 2 (kirilim yonu, sinir yok, panel):')
for k in (-10.0, -15.0, -20.0):
    for m in (0.5, 2.0):
        line = f'  aralik/{-k:2.0f} m {m}:'
        for pn, _, _ in PER:
            q = X[(X.spread == 'panel') & (X.yon == 'kirilim') & (X.k == k) & (X.m == m) & (X.L == 0) & (X.donem == pn)].iloc[0]
            line += f' | {pn[:6]} {q.islem:5.1f} islem {q.gun:+6.2f} $ kazanan %{q.kazanan*100:3.0f}'
        yaz(line)
yaz('')
yaz('SURUM 71 AYARI: kirilim yonu, stop = dunku aralik / 20, hedef 2 x stop, 0.01 lot; gunluk zarar siniri 0 / 20 / 30 / 66 $:')
for L in (0.0, 20.0, 30.0, 66.0):
    for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
        res = np.zeros((len(days), 3))
        for i, (g, a, b, jx, d, jT, R) in enumerate(days):
            if d == 0: continue
            j0 = max(jx + 1, jT)
            if j0 >= b or sm[j0] > LAST_S: continue
            res[i] = run_day(o, h, l, c, sm, tmin, j0, b, d, 0, R / 20.0, 2.0, spf, L, EXIT_S, LAST_S)
        line = f'  sinir {L:3.0f} {sname:5s}:'
        for pn, a0, b0 in PER:
            r = res[(GUN >= a0) & (GUN < b0)]
            line += (f' | {pn[:6]} {r[:, 0].mean():5.1f} islem (50+ gun %{(r[:, 0] >= 50).mean()*100:3.0f}) {r[:, 2].mean():+6.2f} $/gun '
                     f'eksi %{(r[:, 2] < 0).mean()*100:3.0f} en kotu {r[:, 2].min():+6.1f}')
        yaz(line)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_71_elli.txt'), 'w').write('\n'.join(out) + '\n')
