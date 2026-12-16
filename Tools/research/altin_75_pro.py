"""SURUM 75: PROFESYONEL TEST (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py), 2022-01 .. 2026-12-10.
Soru: testlerde artida kalan tek kural (Williams kirilimi, Surum 70/74) gercekten saglam mi, gelistirilebilir mi, hesap nasil yonetilmeli?
Yontem (secim yalniz A = 2022-24 ile; B = 2025 ve C = 2026 secimde hic kullanilmadi, D = son 30 gun):
 1. Temel kuralin istatistigi (0.01 lot, gunluk $ ve t degeri; t > 2 = yuzde 95 guvenle sans degil).
 2. 9 600 kirilim ayari + 1 920 seans acilis araligi kirilimi (Asya, Tokyo, Londra, NY 08:20, NY 09:30) taramasi.
 3. Ileri yuruyen secim (walk-forward): her yil yalniz onceki yillarla en iyi ayari sec, o yili gor. Sabit kuralla karsilastir.
 4. Ayarlarin A'daki ortalama etkisi (tek bir zirve yerine genis bolge) -> aday; B, C, D'de dogrulama, iki spread.
 5. Takilma saati, basabas / iz suren stop, aylik tutarlilik.
 6. Para yonetimi: Kelly orani (bakiyeyi en hizli buyuten risk), %25-33 riskin etkisi.
 7. 200 $ gunluk duzen (her gun 200 ustu cekilir) ve cekmeden yil yil katlama (200 / 1 000 / 2 000 / 5 000 $, risk %25 / 10 / 5 / 3).
Hesap: 0.01 lot = 1 ons, 1 $ fiyat = 1 $. Kucuk bakiyede 0.01 lotun stop zarari bakiyenin %33'unu asarsa stop o mesafeye kisalir (S70/S74 gibi).
Bitme olcusu: bakiyenin 50 $'a (200 $'in %75 kaybi) inmesi. (Surum 70 testinde bakiye 30 $ altinda islem acmadigi icin "sifir" sayilmiyordu.)
  BTC1M=<duzeltilmis pkl> python3 -I altin_75_pro.py   -> altin_75_pro.txt"""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P
import altin_75_motor as M

D, o, h, l, c, sm, tmin, G = M.load_days()
DA = G.a.values.astype(np.int64); DB = G.b.values.astype(np.int64); DR = G.R.values; DO = G.O.values
ND = len(G); ok = np.ones(ND, bool); yr = G.yil.values; bas = G.bas.values; px = DO
TRD = G.TR.values; DYD = G.DY.values
PER = (('A 2022-24', (yr <= 2024) & bas), ('B 2025', yr == 2025), ('C 2026', yr == 2026), ('D son 30 gun', G.son30.values))
out = []


def yaz(x=''):
    print(x); out.append(x)


def s1(K, sf, m, fs, sp=P.SP, be=0., ta=0., td=0., dmul=1, capd=0.):
    return M.s1_run(o, h, l, c, tmin, sm, DA, DB, DR, DO, ok, K, sf, float(m), be, ta, td, fs, M.LAST_S, sp, dmul, 0., capd)


def tval(x):
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0.0


def satir(ad, r):
    s = M.summary(G, r)
    return (f'  {ad:40s} | {s["A_usd"]:+5.2f} (t {s["A_t"]:+4.2f}) | {s["B_usd"]:+5.2f} (t {s["B_t"]:+4.2f}) | {s["C_usd"]:+5.2f} (t {s["C_t"]:+4.2f}) '
            f'| {s["D_usd"]:+6.2f} | {s["T_t"]:+4.2f} | ' + ' '.join(f'{s[f"y{y}"]:+5.1f}' for y in range(2022, 2027)) + f' | %{s["T_n"]*100:3.0f}')


BASLIK = ('  kural                                    | A 2022-24 $/gun  | B 2025 $/gun     | C 2026 $/gun     | D 30 gun | t 22-26 '
          '| yil bp/gun 2022..2026        | islem gun')
yaz(__doc__.split('\n')[0]); yaz(f'{bas.sum()} islem gunu (2022-01-03 .. 2026-12-10).'); yaz('')

# 1. Temel kural
yaz('1) TEMEL KURAL (0.01 lot, panel spread 0.20 $): gun acilisi +- 0.25 x dunku aralik, ilk kirilan yon, stop 0.5 x aralik, hedef 2 x stop.')
yaz(BASLIK)
yaz(satir('S70/S74 gun basindan (TR 01:00)', s1(0.25, 0.5, 2, 0)[0]))
yaz(satir('ayni kural ters yon', s1(0.25, 0.5, 2, 0, dmul=-1)[0]))
yaz(satir('S70/S74 TR 10:00\'dan itibaren', s1(0.25, 0.5, 2, M.ny2sm(2))[0]))
yaz('  t degeri 2\'nin altinda: 5 yillik veride kazanc sans eseri olabilir duzeyde kucuk.')
yaz('')

# 2. Tarama
S1P = list(itertools.product([0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.7], [0.25, 0.5, 0.75, 1.0, 1.5], [0, 1, 1.5, 2, 3],
                             [0, M.ny2sm(2), M.ny2sm(5), M.ny2sm(8)]))
S1R = np.zeros((len(S1P), ND), np.float32); S1D = np.zeros((len(S1P), ND), np.int8)
for i, (K, sf, m, fs) in enumerate(S1P):
    r, d, e, s, cd, jj = s1(K, sf, m, fs)
    S1R[i] = r; S1D[i] = d
FILT = {'hep': np.ones(ND, bool), 'NR7': G.NR7.values.astype(bool), 'dar': (G.R < G.R20).values, 'genis': (G.R >= G.R20).values}
X1 = []; N1 = []
for fn, fm in FILT.items():
    for dirf in ('her', 'trend', 'dun'):
        X = S1R.copy()
        if dirf == 'trend': X[S1D != TRD[None, :]] = np.nan
        elif dirf == 'dun': X[S1D != DYD[None, :]] = np.nan
        X[:, ~fm] = np.nan
        X1.append(X); N1 += [p + (fn, dirf) for p in S1P]
X1 = np.vstack(X1)
SES = {'Asya NY18:00': 60, 'Tokyo NY20:00': 180, 'Londra NY03:00': 600, 'NY 08:20': 920, 'NY 09:30': 990}
ORP = list(itertools.product(SES.items(), [15, 30, 60, 120], ['3s', 'son'], [0.5, 1.0, 1.5], [0, 1, 2, 3], [1, -1], ['gun', '4s']))
X2 = np.zeros((len(ORP), ND), np.float32)
for i, ((sn, T0), L, cutm, f, m, dm, ex) in enumerate(ORP):
    tcut = min(T0 + L + 180, M.LAST_S) if cutm == '3s' else M.LAST_S
    exs = M.EXIT_S if ex == 'gun' else min(T0 + L + 240, M.EXIT_S)
    X2[i] = M.orb_run(o, h, l, c, tmin, sm, DA, DB, ok, T0, L, tcut, f, float(m), 0., 0., 0., exs, P.SP, dm, 0.0005)[0]


def bpm(X):
    B = X / px[None, :] * 1e4
    return np.where(np.isnan(B), 0, B).astype(np.float32)


B1 = bpm(X1); B2 = bpm(X2)


def tmat(B, mask):
    x = B[:, mask]
    return x.mean(1) / (x.std(1, ddof=1) / np.sqrt(mask.sum()) + 1e-12)


PM = {'A': (yr <= 2024) & bas, 'B': yr == 2025, 'C': yr == 2026}
yaz('2) TARAMA: kac ayar ucu donemde de artida? (kural yoksa beklenen yaklasik %12.5)')
for ad, B in (('kirilim, 9 600 ayar (K, stop, hedef, baslama saati, dar/genis gun, trend/dun yonu filtresi)', B1),
              ('seans acilis araligi kirilimi, 1 920 ayar (5 seans, 15-120 dk aralik, iki yon)', B2)):
    T = {p: tmat(B, m) for p, m in PM.items()}
    allp = ((T['A'] > 0) & (T['B'] > 0) & (T['C'] > 0)).mean()
    yaz(f'  {ad}: ucunde de arti %{allp*100:4.1f}; A\'da t > 2 olan {int((T["A"] > 2).sum())}, bunlardan B ve C\'de de arti '
        f'{int(((T["A"] > 2) & (T["B"] > 0) & (T["C"] > 0)).sum())}')
yaz('  Sonuc: kirilim etkisi gercek ama kucuk; seans acilis kirilimlarinda sanstan farkli bir sey yok.')
yaz('')

# 3. Walk-forward
yaz('3) ILERI YURUYEN SECIM: her yil yalniz onceki yillara bakip en yuksek t\'li ayar(lar) secilir, o yil oynanir (gunluk bp, 1 ons).')
base_i = N1.index((0.25, 0.5, 2, 0, 'hep', 'her'))


def wf(B, top):
    oos = np.zeros(ND)
    for Y in (2023, 2024, 2025, 2026):
        t = tmat(B, bas & (yr < Y))
        idx = np.argsort(-t)[:top]
        oos[yr == Y] = B[idx][:, yr == Y].mean(0)
    return oos


def wfline(ad, x):
    parts = [f'{Y} {x[yr == Y].mean():+5.2f} (t {tval(x[yr == Y]):+4.2f})' for Y in (2023, 2024, 2025, 2026)]
    m = yr >= 2023
    return f'  {ad:30s} | ' + ' | '.join(parts) + f' | 2023-26 t {tval(x[m]):+4.2f}'


yaz(wfline('sabit S70 kurali', B1[base_i]))
BB = np.vstack([B1, B2])
for top in (1, 10, 50):
    yaz(wfline(f'kirilim en iyi {top}', wf(B1, top)))
    yaz(wfline(f'seans kirilimi en iyi {top}', wf(B2, top)))
    yaz(wfline(f'hepsinden en iyi {top}', wf(BB, top)))
yaz('  Sonuc: gecmise gore "en iyi ayari secmek" gelecekte sabit basit kuraldan iyi degil -> ayar avciligi (asiri uydurma) yok, basit kural kalir.')
yaz('')

# 4. A marjinalleri
yaz('4) AYARLARIN ORTALAMA ETKISI (9 600 ayarin ortalamasi, t degeri). Secim yalniz A satirina gore; B ve C kontrol.')
df = pd.DataFrame(N1, columns=['K', 'stop', 'hedef', 'baslama', 'gun_filtresi', 'yon_filtresi'])
df['baslama'] = df.baslama.map({0: 'TR01', M.ny2sm(2): 'TR10', M.ny2sm(5): 'TR13', M.ny2sm(8): 'TR16'})
for p, m in PM.items():
    df['t' + p] = tmat(B1, m)
for col in ['baslama', 'stop', 'hedef', 'K', 'gun_filtresi', 'yon_filtresi']:
    g = df.groupby(col)[['tA', 'tB', 'tC']].mean().T
    g.index = ['A 2022-24', 'B 2025', 'C 2026']
    yaz(f'  {col} (stop = x dunku aralik, hedef = x stop, 0 = hedef yok, gun sonu kapanir)')
    for ln in g.round(2).to_string().split('\n'):
        yaz('    ' + ln)
yaz('  A\'ya gore: baslama TR 10:00 veya sonrasi, stop 0.75-1.0 x aralik, hedef yok, K 0.25-0.4, filtre yok.')
yaz('  B ve C ayni yonu gosteriyor (baslama, genis stop, hedefsiz). Filtreler donemden doneme yer degistiriyor: kullanilmadi.')
yaz('')

# 5. Aday ve komsulari
yaz('5) ADAY: K 0.3, stop 0.75 x dunku aralik, hedef yok (TR 00:55 kapanir), islem TR 10:00 - 00:30. Komsu ayarlar ve iki spread:')
yaz(BASLIK)
for spn, sp in (('panel', P.SP), ('zor', P.SP2)):
    for (K, sf, m, fs) in [(0.25, 0.5, 2, 0), (0.25, 0.5, 2, 540), (0.3, 0.75, 0, 540), (0.25, 0.75, 0, 540), (0.4, 0.75, 0, 540), (0.3, 0.5, 0, 540),
                           (0.3, 1.0, 0, 540), (0.3, 0.75, 3, 540), (0.3, 0.75, 2, 540), (0.3, 0.75, 0, 720)]:
        ad = f'{spn} K{K} stop{sf} hedef{m} {"TR01" if fs == 0 else ("TR10" if fs == 540 else "TR13")}'
        yaz(satir(ad, s1(K, sf, m, fs, sp)[0]))
    yaz('')
CAND = (0.3, 0.75, 0)
yaz('  Takilma saati (bot TR 10:00\'dan once takilirsa TR 10:00\'i bekler; sonra takilirsa o andan baslar):')
for hh in (2, 3, 4, 6, 8, 10):
    yaz(satir(f'aday, baslama TR {hh + 8:02d}:00', s1(*CAND, M.ny2sm(hh))[0]))
yaz('  Basabas / iz suren stop (aday uzerinde):')
for be, ta, td, ad in [(0, 0, 0, 'yok'), (1, 0, 0, 'basabas 1R'), (0.5, 0, 0, 'basabas 0.5R'), (0, 1, 1, 'iz 1R/1R'), (0, 1.5, 1, 'iz 1.5R/1R'),
                       (0, 0.5, 0.75, 'iz 0.5R/0.75R')]:
    yaz(satir(f'aday + {ad}', s1(*CAND, M.ny2sm(2), be=be, ta=ta, td=td)[0]))
yaz('  Sonuc: basabas ve iz suren stop her donemde iyilestirmiyor: kullanilmadi.')
yaz('')
rS74 = s1(0.25, 0.5, 2, 0)[0]; rC = s1(*CAND, M.ny2sm(2))[0]
yaz('  Aylik tutarlilik (0.01 lot): arti ay orani, en kotu ay, en uzun zararli gun serisi, en kotu gun')
for ad, r in (('S74 gun basindan', rS74), ('aday', rC)):
    s = pd.Series(np.where(np.isnan(r), 0, r), index=G.gun)[bas]
    mo = s.resample('ME').sum(); tr = pd.Series(r, index=G.gun)[bas].dropna()
    ls = (tr < 0).astype(int); streak = (ls.groupby((ls != ls.shift()).cumsum()).cumsum()).max()
    yaz(f'    {ad:18s}: arti ay %{(mo > 0).mean()*100:3.0f} ({len(mo)} ay), en kotu ay {mo.min():+6.1f} $, en iyi ay {mo.max():+6.1f} $, '
        f'en uzun zarar serisi {streak} islem, en kotu gun {tr.min():+6.1f} $')
yaz('')

# 6. Kelly
yaz('6) PARA YONETIMI: islem sonucu R cinsinden (stop = -1). Kelly = bakiyeyi uzun vadede en hizli buyuten risk orani.')
yaz('   Islem basina bakiye buyumesi (log): Kelly riskinde / %25 / %33 risk. Eksi = kazanan kuralla bile bakiye erir.')
for ad, (K, sf, m, fs) in (('S74 gun basindan', (0.25, 0.5, 2, 0)), ('S74 TR 10:00', (0.25, 0.5, 2, 540)), ('aday', (0.3, 0.75, 0, 540))):
    r, d, e, s, cd, jj = s1(K, sf, m, fs)
    x = r / np.where(s > 0, s, np.nan)
    line = f'  {ad:16s}'
    for pn, msk in (('A', (yr <= 2024) & bas), ('B', yr == 2025), ('C', yr == 2026), ('hepsi', bas)):
        xx = x[msk & ~np.isnan(x)]
        fs_ = np.linspace(0.001, 0.6, 600); gg = np.array([np.mean(np.log1p(f * xx)) for f in fs_])
        line += (f' | {pn}: ort {xx.mean():+.3f}R Kelly %{fs_[gg.argmax()]*100:4.1f}, buyume {gg.max()*100:+.2f} / '
                 f'{np.mean(np.log1p(0.25 * xx))*100:+.2f} / {np.mean(np.log1p(0.33 * xx))*100:+.2f} %')
    yaz(line)
yaz('  Sonuc: Kelly %5-9; S70/S74\'un %25-33 riski Kelly\'nin 3-5 kati -> kar cekilmezse bakiye kazanan kuralla bile erir.')
yaz('  Profesyonel risk: yarim Kelly civari, islem basina %3-5. 200 $\'da 0.01 lot bile %10-33 risk oldugu icin bu mumkun degil.')
yaz('')

# 7. Hesap
CAPS = np.arange(5.0, 301.0, 5.0)


def grid(K, sf, m, fs, sp=P.SP):
    RES = np.full((ND, len(CAPS) + 1), np.nan); SS = np.zeros((ND, len(CAPS) + 1))
    for i, cp in enumerate(list(CAPS) + [0.0]):
        r, d, e, s, cd, jj = s1(K, sf, m, fs, sp, capd=cp)
        RES[:, i] = r; SS[:, i] = s
    return RES, SS


@njit(cache=True)
def acct(RES, SS, E, idx, B0, risk, maxloss, wd_mode, caps, ruin):
    B = B0; wd = 0.0; dead = False; n200 = 0; ntr = 0; peak = B0; mdd = 0.0; lowest = B0
    nc = len(caps)
    for k in range(len(idx)):
        i = idx[k]
        if np.isnan(RES[i, nc]): continue
        s = SS[i, nc]; col = nc
        lim = maxloss * B
        if s > lim:
            ci = int(lim // 5.0) - 1
            if ci < 0: continue
            if ci > nc - 1: ci = nc - 1
            col = ci; s = SS[i, col]
            if np.isnan(RES[i, col]): continue
        L = np.floor(B * risk / (s * 100.0) / 0.01 + 1e-9) * 0.01
        if L < 0.01: L = 0.01
        Lm = np.floor(0.9 * B * 2000.0 / (100.0 * E[i]) / 0.01 + 1e-9) * 0.01
        if L > Lm: L = Lm
        if L < 0.01: break
        pnl = RES[i, col] * 100.0 * L
        if pnl < -B: pnl = -B
        B += pnl; ntr += 1
        if pnl >= 200.0: n200 += 1
        if B < lowest: lowest = B
        if B <= ruin: dead = True
        if wd_mode and B > B0:
            wd += B - B0; B = B0
        if B > peak: peak = B
        dd = 1.0 - B / peak
        if dd > mdd: mdd = dd
        if B < 10.0: break
    return B, wd, dead, n200, ntr, mdd


KUR = {'S74 gun basindan takili': (0.25, 0.5, 2, 0), 'S74 TR 10:00 takili': (0.25, 0.5, 2, 540), 'S75 (aday)': (0.3, 0.75, 0, 540)}
GR = {(nm, spn): grid(*p, sp=sp) for nm, p in KUR.items() for spn, sp in (('panel', P.SP), ('zor', P.SP2))}
yaz('7a) 200 $ GUNLUK DUZEN: her gun 200 $ ile baslar, 200 ustu cekilir, zararda para eklenmez; 22 islem gunluk pencereler, risk %25,')
yaz('    zarar siniri %33. Gunde $ = (cekilen + son bakiye - 200) / 22. Bitme = bakiye 50 $\'a indi. 200 alti = pencere sonunda kazanc yok.')
yaz('  kural                     spread | A 2022-24: $/gun, bitme %, 200 alti % | B 2025 | C 2026 | D son 30 gun')
for nm in KUR:
    for spn in ('panel', 'zor'):
        RES, SS = GR[(nm, spn)]
        line = f'  {nm:24s} {spn:5s}'
        for pn, msk in PER:
            idx = np.nonzero(msk)[0]; W = 22 if not pn.startswith('D') else len(idx)
            v = []; dd_ = []; lo = []
            for w in range(len(idx) - W + 1):
                Bf, wd, dead, n200, ntr, mdd = acct(RES, SS, DO, idx[w:w + W], 200.0, 0.25, 0.33, True, CAPS, 50.0)
                v.append((wd + Bf - 200) / W); dd_.append(dead); lo.append(wd + Bf < 200)
            line += f' | {np.mean(v):+5.2f}, %{np.mean(dd_)*100:4.1f}, %{np.mean(lo)*100:4.1f}'
        yaz(line)
yaz('  +200 $\'lik gun: hicbirinde yok (200 $ ile 0.01-0.03 lot; en iyi gun 0.01 lotta ~+100 $).')
yaz('')
yaz('7b) CEKMEDEN KATLAMA: her yil 1 Ocak\'ta baslar, yil sonu bakiye (2026 = 10 Aralik). Bitme = baslangicin %75 kaybi. Panel spread.')
yaz('  kural                     baslangic risk |    2022     2023     2024     2025     2026 | biten yil | ort. en buyuk dusus')
for nm in KUR:
    RES, SS = GR[(nm, 'panel')]
    for B0 in (200.0, 1000.0, 2000.0, 5000.0):
        for rk in (0.25, 0.10, 0.05, 0.03):
            ends = []; deads = 0; mdds = []
            for Y in range(2022, 2027):
                idx = np.nonzero((yr == Y) & bas)[0]
                Bf, wd, dead, n200, ntr, mdd = acct(RES, SS, DO, idx, B0, rk, 0.33, False, CAPS, 0.25 * B0)
                ends.append(Bf); deads += dead; mdds.append(mdd)
            yaz(f'  {nm:24s} {B0:6.0f} $  %{rk*100:2.0f} | ' + ' '.join(f'{x:8.0f}' for x in ends) + f' | {deads}/5       | %{np.mean(mdds)*100:3.0f}')
    yaz('')
yaz('8) GUNDE ORTALAMA 200 $ ICIN GEREKEN (aday, 0.01 lot gunluk ortalama $ ile, panel spread):')
sC = M.summary(G, rC)
for pn, key in (('2022-24', 'A_usd'), ('2025', 'B_usd'), ('2026', 'C_usd')):
    lot = 200.0 / sC[key] * 0.01 if sC[key] > 0 else np.nan
    r_, d_, e_, s_, cd_, jj_ = s1(*CAND, M.ny2sm(2))
    msk = {'2022-24': (yr <= 2024) & bas, '2025': yr == 2025, '2026': yr == 2026}[pn]
    st = np.nanmedian(np.where(s_[msk] > 0, s_[msk], np.nan))
    yaz(f'  {pn}: {lot:5.2f} lot gerekir; ortanca stop {st:5.1f} $ fiyat -> islem riski {lot * 100 * st:8.0f} $; %5 riskle sermaye {lot * 100 * st / 0.05:9.0f} $, '
        f'%25 riskle {lot * 100 * st / 0.25:8.0f} $')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_75_pro.txt'), 'w').write('\n'.join(out) + '\n')
