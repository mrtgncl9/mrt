"""SURUM 76: "KAR SONRASI 4 DK BEKLESIN, ADAM AKILLI ISLEME GIRSIN" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin.
Taban: surum 75 (TR 10:00 = NY 02:00'dan sonra fiyat gun acilisi + 0.3 x dunku araligin ustundeyse AL, alti SAT; stop 0.75 x dunku aralik;
TR 00:30 son giris, TR 00:55 kapanis). Surum 75'te hedef yok, islem gun sonuna kadar acik: kar sonrasi yeniden giris icin hedef gerekir.
Denenen: hedef m x stop (m 0.5 / 1 / 1.5 / 2 / 3); hedef gelince W dk (4; 0 / 1 / 10 / 30 karsilastirma) bekle, sonra yeniden gir:
  ayni_seviye = ayni yonde, fiyat o seviyenin hala otesindeyse (degilse geri gelince); her_iki = hangi seviyenin otesindeyse o yon;
  hemen_ayni = bekleme bitince kosulsuz ayni yon. Zararla (stop) kapaninca o gun yeni islem yok. Gunde en cok N islem (1 / 3 / 5 / 10 / 50).
Secim yalniz A (2022-24); B 2025, C 2026, D son 30 gun kontrol. 0.01 lot (1 $ fiyat = 1 $), panel spread (zor spread ayrica).
Hesap: 200 $, her gun 200 ustu cekilir, para eklenmez, 22 islem gunluk pencereler, 0.01 lot; stop 0.01 lotun gun basi bakiyenin %33'unu
kaybettigi mesafeye kisalir (surum 75 gibi). Bitme = bakiyenin bir ara 50 $'a inmesi.
  BTC1M=<duzeltilmis pkl> python3 -I altin_76_kar_sonrasi.py   -> altin_76_kar_sonrasi.txt"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P
import altin_75_motor as M

D, o, h, l, c, sm, tmin, G = M.load_days()
DA = G.a.values.astype(np.int64); DB = G.b.values.astype(np.int64); DR = G.R.values; DO = G.O.values
ND = len(G); yr = G.yil.values; bas = G.bas.values
FS = M.ny2sm(2); K = 0.3; SF = 0.75
PER = (('A 2022-24', (yr <= 2024) & bas), ('B 2025', yr == 2025), ('C 2026', yr == 2026), ('D son 30 gun', G.son30.values))
out = []


def yaz(x=''):
    print(x); out.append(x)


@njit(cache=True)
def multi(o, h, l, c, tmin, sm, DA, DB, DR, DO, K, sf, m, W, mode, nmax, sp, capd, fs, last_s, exit_s):
    """Gun gun: ilk giris surum 75; hedefle kapaninca W dk sonra yeniden giris (mode 0 ayni_seviye, 1 her_iki, 2 hemen_ayni);
    stopla ya da gun sonuyla kapaninca o gun biter. Donus: gun toplami (net $), islem sayisi, hedef sayisi, ilk islem sonucu, en kotu islem."""
    nd = len(DA)
    tot = np.zeros(nd); cnt = np.zeros(nd, np.int64); ntp = np.zeros(nd, np.int64); first = np.full(nd, np.nan); worst = np.zeros(nd)
    for k in range(nd):
        a = DA[k]; b = DB[k]; R = DR[k]
        up = DO[k] + K * R; dw = DO[k] - K * R
        s = sf * R
        if capd > 0 and s > capd: s = capd
        j, q, d, e = M.cross(o, h, l, c, sm, a, b, up, dw, fs, last_s)
        if j < 0: continue
        n = 0
        while True:
            cost = e * sp
            r, code, x = M.walk(o, h, l, c, tmin, sm, j, q, e, d, s, m, cost, 0.0, 0.0, 0.0, exit_s)
            tot[k] += r; n += 1
            if n == 1: first[k] = r
            if r < worst[k]: worst[k] = r
            if code != 1 or n >= nmax: break
            ntp[k] += 1
            # W dk bekle
            jn = x + 1
            while jn < b and tmin[jn] < tmin[x] + (W if W > 0 else 1): jn += 1
            if jn >= b or sm[jn] > last_s or sm[jn] >= exit_s: break
            if mode == 2:
                j = jn; q = 0; e = o[jn]
            elif mode == 0:
                if d > 0: j, q, d2, e = M.cross(o, h, l, c, sm, jn, b, up, -1e18, 0, last_s)
                else: j, q, d2, e = M.cross(o, h, l, c, sm, jn, b, 1e18, dw, 0, last_s)
                if j < 0: break
            else:
                j, q, d2, e = M.cross(o, h, l, c, sm, jn, b, up, dw, 0, last_s)
                if j < 0: break
                d = d2
        cnt[k] = n
    return tot, cnt, ntp, first, worst


def run(m, W, mode, nmax, sp=P.SP, capd=0.0):
    return multi(o, h, l, c, tmin, sm, DA, DB, DR, DO, K, SF, float(m), W, mode, nmax, sp, capd, FS, M.LAST_S, M.EXIT_S)


def per_stats(tot, cnt):
    res = {}
    bp = tot / DO * 1e4
    for pn, msk in PER:
        x = tot[msk]; b_ = bp[msk]
        res[pn] = (x.mean(), b_.mean() / (b_.std(ddof=1) / np.sqrt(len(b_))), cnt[msk].mean(), (x > 0).mean())
    m = bas
    b_ = bp[m]
    res['t'] = b_.mean() / (b_.std(ddof=1) / np.sqrt(len(b_)))
    return res


MODES = {0: 'ayni_seviye', 1: 'her_iki', 2: 'hemen_ayni'}
yaz(__doc__.split('\n')[0]); yaz(f'{bas.sum()} islem gunu.'); yaz('')
base = M.s1_run(o, h, l, c, tmin, sm, DA, DB, DR, DO, np.ones(ND, bool), K, SF, 0.0, 0., 0., 0., FS, M.LAST_S, P.SP, 1, 0.)[0]
base = np.where(np.isnan(base), 0.0, base)
yaz('Surum 75 (hedef yok, gunde 1 islem), 0.01 lot gunde $: ' + ' | '.join(f'{pn} {base[msk].mean():+5.2f}' for pn, msk in PER))
yaz('')

rows = []
for m, W, mode, nmax in itertools.product([0.5, 1.0, 1.5, 2.0, 3.0], [0, 1, 4, 10, 30], [0, 1, 2], [1, 3, 5, 10, 50]):
    if nmax == 1 and (W != 4 or mode != 0): continue
    tot, cnt, ntp, first, worst = run(m, W, mode, nmax)
    st = per_stats(tot, cnt)
    rows.append(dict(m=m, W=W, kural=MODES[mode], N=nmax, **{f'{pn[0]}_usd': st[pn][0] for pn, _ in PER},
                     **{f'{pn[0]}_t': st[pn][1] for pn, _ in PER}, **{f'{pn[0]}_n': st[pn][2] for pn, _ in PER}, t=st['t']))
R = pd.DataFrame(rows)

yaz('1) BEKLEME 4 DK, ayni_seviye (kirilim hala gecerliyse ayni yonde), hedef ve gunluk islem siniri (0.01 lot, gunde $ / islem):')
yaz('  hedef | N  | A 2022-24 $ (islem) | B 2025       | C 2026       | D son 30     | t 22-26')
for m in (0.5, 1.0, 1.5, 2.0, 3.0):
    for nmax in (1, 3, 5, 10, 50):
        q = R[(R.m == m) & (R.W == 4) & (R.kural == 'ayni_seviye') & (R.N == nmax)].iloc[0]
        yaz(f'  {m:3.1f}   | {nmax:2d} | {q.A_usd:+5.2f} ({q.A_n:4.2f})       | {q.B_usd:+5.2f} ({q.B_n:4.2f}) | {q.C_usd:+5.2f} ({q.C_n:4.2f}) '
            f'| {q.D_usd:+6.2f} ({q.D_n:4.2f}) | {q.t:+4.2f}')
    yaz('')
yaz('2) YENIDEN GIRIS KURALI (bekleme 4 dk, gunde en cok 10 islem): ortalama 5 hedef boyu uzerinden gunde $')
g = R[(R.W == 4) & (R.N == 10)].groupby('kural')[['A_usd', 'B_usd', 'C_usd', 'D_usd', 'A_n']].mean()
for ln in g.round(2).to_string().split('\n'): yaz('  ' + ln)
yaz('')
yaz('3) BEKLEME SURESI (ayni_seviye, gunde en cok 10 islem, 5 hedef boyunun ortalamasi):')
g = R[(R.kural == 'ayni_seviye') & (R.N == 10)].groupby('W')[['A_usd', 'B_usd', 'C_usd', 'D_usd', 'A_n']].mean()
for ln in g.round(2).to_string().split('\n'): yaz('  ' + ln)
yaz('')

# secim: W = 4 (kullanici istegi), A'da en iyi
S = R[(R.W == 4)].sort_values('A_usd', ascending=False)
yaz('4) BEKLEME 4 DK ICINDE A (2022-24) GUNDE $ SIRASI, ilk 12 (B, C, D secimde kullanilmadi):')
yaz('  hedef | kural        | N  | A $   | B $   | C $   | D $    | A islem | t 22-26')
for _, q in S.head(12).iterrows():
    yaz(f'  {q.m:3.1f}   | {q.kural:12s} | {q.N:2d} | {q.A_usd:+5.2f} | {q.B_usd:+5.2f} | {q.C_usd:+5.2f} | {q.D_usd:+6.2f} | {q.A_n:4.2f}    | {q.t:+4.2f}')
yaz('')
best = R[(R.W == 4) & (R.m == S.iloc[0].m) & (R.kural == 'ayni_seviye') & (R.N == 5)].iloc[0]
yaz(f'A\'ya gore en iyi hedef boyu {best.m} x stop. Kurallar ve N arasinda A farki 0.01 $\'dan az: en temkinli kural ayni_seviye (kirilim hala gecerliyse ayni yon), N 5 secildi.')
yaz('')

# hesap testi
CAPS = np.arange(5.0, 301.0, 5.0)


@njit(cache=True)
def acct(DAY, idx, caps, B0, maxloss, ruin):
    """DAY[i, ci]: o gun 0.01 lotla toplam (stop siniri caps[ci]); son sutun sinirsiz. Gun basi bakiyeye gore sutun."""
    B = B0; wd = 0.0; dead = False; nc = len(caps)
    for k in range(len(idx)):
        i = idx[k]
        lim = maxloss * B
        ci = int(lim // 5.0) - 1
        if ci < 0: continue
        col = nc if ci >= nc else ci
        pnl = DAY[i, col] * 1.0
        B += pnl
        if B <= ruin: dead = True
        if B > B0:
            wd += B - B0; B = B0
        if B < 10.0: break
    return (wd + B - B0) / len(idx), dead, wd + B < B0


def acct_table(m, W, mode, nmax, sp=P.SP):
    DAY = np.zeros((ND, len(CAPS) + 1))
    for ci, cp in enumerate(list(CAPS) + [0.0]):
        DAY[:, ci] = run(m, W, mode, nmax, sp, cp)[0]
    res = {}
    for pn, msk in PER:
        idx = np.nonzero(msk)[0]; Wn = 22 if not pn.startswith('D') else len(idx)
        v = []; dd = []; lo = []
        for w in range(len(idx) - Wn + 1):
            x, dead, low = acct(DAY, idx[w:w + Wn], CAPS, 200.0, 0.33, 50.0)
            v.append(x); dd.append(dead); lo.append(low)
        res[pn] = (np.mean(v), np.mean(dd), np.mean(lo))
    return res


yaz('5) 200 $ GUNLUK DUZEN (22 islem gunu, 200 ustu her gun cekilir; gunde $, bakiyenin 50 $\'a indigi pencere %, kazancsiz biten pencere %):')
yaz('  kural                                   spread | A 2022-24             | B 2025                | C 2026                | D son 30')
CANDS = [('Surum 75 (hedef yok, 1 islem)', 0.0, 4, 0, 1), (f'SECILEN hedef {best.m} ayni_seviye N5', best.m, 4, 0, 5)]
for _, q in S.head(3).iterrows():
    CANDS.append((f'hedef {q.m} {q.kural} N{q.N}', q.m, 4, {'ayni_seviye': 0, 'her_iki': 1, 'hemen_ayni': 2}[q.kural], int(q.N)))
CANDS += [('hedef 1.0 ayni_seviye N10', 1.0, 4, 0, 10), ('hedef 2.0 ayni_seviye N10', 2.0, 4, 0, 10), ('hedef 0.5 ayni_seviye N50', 0.5, 4, 0, 50)]
seen = set()
for nm, m, W, mode, nmax in CANDS:
    if (m, mode, nmax) in seen: continue
    seen.add((m, mode, nmax))
    for spn, sp in (('panel', P.SP), ('zor', P.SP2)):
        r = acct_table(m, W, mode, nmax, sp)
        yaz(f'  {nm:38s} {spn:5s} | ' + ' | '.join(f'{r[pn][0]:+5.2f}, %{r[pn][1]*100:4.1f}, %{r[pn][2]*100:4.1f}' for pn, _ in PER))
yaz('')
tot, cnt, ntp, first, worst = run(best.m, 4, 0, 5, P.SP, 66.0)
yaz(f'6) SECILEN AYAR, 200 $ (stop en cok 66 $), 0.01 lot gun dagilimi 2022-26: islemli gun %{(cnt[bas] > 0).mean()*100:.0f}, gunde ortalama islem '
    f'{cnt[bas].mean():.2f} (islemli gunde {cnt[bas][cnt[bas] > 0].mean():.2f}), hedefe ulasan islem gunde {ntp[bas].mean():.2f}, '
    f'en kotu gun {tot[bas].min():+.1f} $, en iyi gun {tot[bas].max():+.1f} $, +200 $ gun {(tot[bas] >= 200).sum()}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_76_kar_sonrasi.txt'), 'w').write('\n'.join(out) + '\n')
