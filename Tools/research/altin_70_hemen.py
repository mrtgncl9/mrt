"""SURUM 70: "GENE ISLEM BULMUYOR, COK BEKLIYOR" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Surum 69 iki nedenle beklir: (1) bugun kirilim (gun acilisi +- 0.25 x dunku aralik) henuz olmadiysa onu bekler, (2) 0.01 lot bile
bakiyenin %40'indan fazla risk ise (stop 0.5 x aralik > 80 $ fiyat) o gun hic girmez.
Denenen cozum: takilinca kirilim yoksa HEMEN bir yon secip gir; stop = en cok 0.01 lotun bakiyenin %40'ini riske ettigi mesafe
(200 $'da 80 $ fiyat), yani her gun islem. Kirilim olduysa surum 69 gibi ilk kirilim yonunde hemen.
Kirilim yokken yon kurallari: acilis = fiyat gun acilisinin ustundeyse AL, altindaysa SAT; son60 = son 60 dk yonu; dun = dunku gunun yonu;
ters_acilis = acilisin tersi. Rastgele = iki yonun ortalamasi.
Takilma saatleri TR 10:00 / 12:00 / 14:00 / 16:00 / 18:00 (NY 02-10, kis). Hedef m x stop (m 1 / 2), NY 16:55'te kapanir.
Hesap akisi surum 69 ile ayni: her gun takil, 200 $ ustu cekilir, zararda para eklenmez, 22 islem gunluk pencereler, risk %25,
0.01 lot %25'i asarsa 0.01. Stop siniri bakiyeye gore (bakiye x %40 / 1 $). Secim yalniz A (2022-24) ile.
  BTC1M=<duzeltilmis pkl> python3 -I altin_70_hemen.py   -> altin_70_hemen.txt"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import pro_lib as P

D = P.load()
o, h, l, c = D['o'], D['h'], D['l'], D['c']
t = D['t']; nym = D['nym']; dn = D['dn']; n = len(c)
sm = (nym - 1020) % 1440
tmin = t.values.astype('datetime64[m]').astype(np.int64)
K = 0.25
EXIT_S = (1015 - 1020) % 1440
LAST_S = (990 - 1020) % 1440
WIN = 22
RISK, CAP = 0.25, 0.40
CAPS = np.arange(10.0, 81.0, 5.0)                     # stop siniri (fiyat $) = bakiye x %40 (0.01 lotta 1 $ fiyat = 1 $)
ATT = (('TR 10:00', 2), ('TR 12:00', 4), ('TR 14:00', 6), ('TR 16:00', 8), ('TR 18:00', 10))


def path(j):
    return (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])


def first_cross(a, b, up, dw):
    j = a
    while j < b and sm[j] <= LAST_S:
        pts = path(j)
        for q in range(4):
            if pts[q] > up: return j, q, 1
            if pts[q] < dw: return j, q, -1
        j += 1
    return -1, -1, 0


def trade_path(j0, q0, b):
    P_, F_ = [], []
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return np.array(P_), np.array(F_, bool), o[j]
        pts = path(j)
        for q in range(q0 + 1 if j == j0 else 0, 4):
            P_.append(pts[q]); F_.append(q == 0)
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return np.array(P_), np.array(F_, bool), c[j]
        j += 1
    return np.array(P_), np.array(F_, bool), c[b - 1]


def result(Pp, Ff, Xe, e, dd, s, m, cost):
    fav = (Pp - e) * dd
    TPL = m * s + cost; SLL = s - cost
    ht = fav >= TPL; hs = fav <= -SLL
    it = np.argmax(ht) if ht.any() else 10**9
    is_ = np.argmax(hs) if hs.any() else 10**9
    if it == 10**9 and is_ == 10**9: return (Xe - e) * dd - cost, 0
    if it < is_: return (fav[it] if Ff[it] else TPL) - cost, 1
    return (fav[is_] if Ff[is_] else -SLL) - cost, -1


starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
info = []                                                  # gun bilgisi
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, qx, d = first_cross(a, b, up, dw)
    info.append((pd.Timestamp(t[a]), a, b, R, up, dw, jx, qx, d, int(np.sign(c[pb - 1] - o[pa])) or 1))
GUN = pd.DatetimeIndex([x[0] for x in info]); ND = len(info)
PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'))
IDX = {pn: np.nonzero((GUN >= a0) & (GUN < b0))[0] for pn, a0, b0 in PER}


def build(att_ny, rule, m, spf):
    """her gun ve her stop siniri icin lot basina net kar (fiyat $); stop mesafesi; giris var mi; bekleme dk; neden."""
    T = (att_ny * 60 - 1020) % 1440
    res = np.zeros((ND, len(CAPS))); sd = np.zeros((ND, len(CAPS))); has = np.zeros(ND, np.bool_)
    wait = np.full(ND, np.nan); why = np.zeros((ND, len(CAPS)), np.int64); E = np.zeros(ND); sgn = np.zeros(ND)
    for k, (g, a, b, R, up, dw, jx, qx, d, ddun) in enumerate(info):
        jT = a + int(np.searchsorted(sm[a:b], T))
        if jT >= b or sm[jT] > LAST_S: continue
        if jx >= 0 and jx < jT:
            j0, q0, e, dd, w = jT, 0, o[jT], d, 0.0
        elif rule in ('bekle', 'bekle_cap'):               # surum 69: kirilimi bekle
            if jx < 0: continue
            j0, q0, dd, w = jx, qx, d, float(tmin[jx] - tmin[jT])
            e = o[jx] if qx == 0 else (up if d > 0 else dw)
        else:
            j0, q0, e, w = jT, 0, o[jT], 0.0
            if rule == 'acilis': dd = 1 if o[jT] >= o[a] else -1
            elif rule == 'ters_acilis': dd = -1 if o[jT] >= o[a] else 1
            elif rule == 'son60': dd = 1 if o[jT] >= o[max(a, jT - 60)] else -1
            else: dd = ddun
        Pp, Ff, Xe = trade_path(j0, q0, b)
        has[k] = True; wait[k] = w; E[k] = e; sgn[k] = dd
        cost = e * spf
        for ci, cap in enumerate(CAPS):
            s = min(0.5 * R, cap) if rule != 'bekle' else 0.5 * R     # bekle = surum 69 (genis gunde yok), digerleri stop sinirli
            sd[k, ci] = s
            res[k, ci], why[k, ci] = result(Pp, Ff, Xe, e, dd, s, m, cost)
    return res, sd, has, wait, why, E


@njit(cache=True)
def windows(res, sd, has, E, idx, win, capped, capfrac=0.40):
    nw = len(idx) - win + 1
    out = np.empty(nw); wiped = np.zeros(nw); traded = np.zeros(nw)
    for w in range(nw):
        B = 200.0; wd = 0.0; dead = False
        for k in range(win):
            i = idx[w + k]
            if dead or not has[i]: continue
            lim = capfrac * B
            if capped:                                      # stop siniri: bakiye x %40 (en yakin alt kademe)
                ci = int((lim - 10.0) // 5.0)
                if ci < 0: continue
                if ci > 14: ci = 14
            else:
                ci = 14
                if sd[i, ci] > lim: continue                # surum 69: 0.01 lot %40'i asarsa o gun yok
            s = sd[i, ci]
            L = np.floor(B * 0.25 / (100.0 * s) / 0.01 + 1e-9) * 0.01
            if L < 0.01: L = 0.01
            Lm = np.floor(0.9 * B * 2000.0 / (100.0 * E[i]) / 0.01 + 1e-9) * 0.01
            if L > Lm: L = Lm
            if L < 0.01:
                dead = True; continue
            pnl = res[i, ci] * 100.0 * L
            if pnl < -B: pnl = -B
            B += pnl; traded[w] += 1
            if B > 200.0:
                wd += B - 200.0; B = 200.0
            if B < 20.0: dead = True
        out[w] = (wd + B - 200.0) / win
        wiped[w] = 1.0 if dead else 0.0
    return out, wiped, traded


out = []
def yaz(x=''):
    print(x); out.append(x)

yaz(__doc__.split('\n')[0]); yaz(f'{ND} islem gunu.'); yaz('')
RULES = ('bekle', 'bekle_cap', 'acilis', 'son60', 'dun', 'ters_acilis')
rows = []
for att, ah in ATT:
    for m in (2.0, 1.0):
        for rule in RULES:
            for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
                res, sd, has, wait, why, E = build(ah, rule, m, spf)
                for pn, _, _ in PER:
                    idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
                    x, wp, tr = windows(res, sd, has, E, idx, wl, rule != 'bekle')
                    ci = len(CAPS) - 1
                    rows.append((att, m, rule, sname, pn, x.mean(), np.median(x) * wl, wp.mean(), tr.mean(), np.nanmedian(wait[idx][has[idx]]),
                                 has[idx].mean(), (why[idx, ci][has[idx]] == 1).mean(), (why[idx, ci][has[idx]] == -1).mean()))
Rd = pd.DataFrame(rows, columns=['takil', 'm', 'kural', 'spread', 'donem', 'gun', 'top22', 'sifir', 'islem22', 'bekle_dk', 'islemli_gun',
                                 'hedef', 'stop'])

yaz('Takilinca kirilim olmus gun orani ve olmayan gunlerde kirilima ortanca bekleme (surum 69):')
for att, ah in ATT:
    T = (ah * 60 - 1020) % 1440
    for pn, _, _ in PER:
        br, wt, none = [], [], 0
        for k in IDX[pn]:
            g, a, b, R, up, dw, jx, qx, d, ddun = info[k]
            jT = a + int(np.searchsorted(sm[a:b], T))
            if jT >= b: continue
            if jx >= 0 and jx < jT: br.append(1)
            else:
                br.append(0)
                if jx >= 0: wt.append(tmin[jx] - tmin[jT])
                else: none += 1
        yaz(f'  {att} {pn:13s}: kirilim olmus %{np.mean(br)*100:4.1f}; olmayan gunlerin %{(1 - len(wt) / max(1, len(br) - sum(br)))*100:4.1f}\'inde hic olmaz, '
            f'olursa ortanca {np.median(wt) if wt else 0:4.0f} dk')
yaz('')
yaz('Her takilma saatinde: surum 69 (kirilimi bekle) ve hemen gir kurallari, hedef 2 x stop, panel spread.')
yaz('  takil    | kural        | donem         | gunde $ | 22 gun ortanca | sifir % | 22 gunde islem | ilk isleme ortanca dk | islemli gun %')
for att, _ in ATT:
    for rule in RULES:
        for pn, _, _ in PER:
            q = Rd[(Rd.takil == att) & (Rd.m == 2.0) & (Rd.kural == rule) & (Rd.spread == 'panel') & (Rd.donem == pn)].iloc[0]
            yaz(f'  {att} | {rule:12s} | {pn:13s} | {q.gun:+6.2f}  | {q.top22:+7.1f} $      | {q.sifir*100:5.1f}  | {q.islem22:5.1f}          '
                f'| {q.bekle_dk:6.0f}              | {q.islemli_gun*100:5.1f}')
        yaz('')

yaz('A (2022-24) ortalamasi, butun takilma saatleri, panel / zor spread (secim buradan):')
A = Rd[Rd.donem == 'A 2022-24'].groupby(['m', 'kural', 'spread']).gun.mean().unstack('spread')
yaz(A.round(2).to_string())
yaz('')
for pn, _, _ in PER[1:]:
    B_ = Rd[Rd.donem == pn].groupby(['m', 'kural', 'spread']).gun.mean().unstack('spread')
    yaz(f'{pn} ortalamasi:'); yaz(B_.round(2).to_string()); yaz('')
yaz('KIRILIMI BEKLE, GENIS GUNDE STOP SINIRLI (bekle_cap), hedef 2 x stop: stop siniri bakiyenin %25 / %33 / %40\'i (0.01 lotta):')
yaz('  takil    | sinir | spread | A 2022-24 gunde $ / sifir % / islem | B 2025 | C 2026 | D son 30 gun')
for att, ah in ATT:
    for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
        res, sd, has, wait, why, E = build(ah, 'bekle_cap', 2.0, spf)
        for cf in (0.25, 0.33, 0.40):
            line = f'  {att} | %{cf*100:3.0f}  | {sname:5s} '
            for pn, _, _ in PER:
                idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
                x, wp, tr = windows(res, sd, has, E, idx, wl, True, cf)
                line += f'| {x.mean():+6.2f} / %{wp.mean()*100:4.1f} / {tr.mean():4.1f} '
            yaz(line)
    yaz('')
yaz('OZET (5 takilma saatinin ortalamasi, hedef 2 x stop): surum 69 / surum 70 kirilimi bekle / surum 70 hemen gir (acilis), en cok zarar %33:')
yaz('  donem         | spread | surum 69: gunde $ / sifir % / islem | S70 bekle | S70 hemen')
SUM = {}
for vname, rule, capped, cf in (('S69', 'bekle', False, 0.40), ('S70 bekle', 'bekle_cap', True, 0.33), ('S70 hemen', 'acilis', True, 0.33)):
    for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
        acc = {pn: [] for pn, _, _ in PER}
        for att, ah in ATT:
            res, sd, has, wait, why, E = build(ah, rule, 2.0, spf)
            for pn, _, _ in PER:
                idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
                x, wp, tr = windows(res, sd, has, E, idx, wl, capped, cf)
                acc[pn].append((x.mean(), wp.mean(), tr.mean()))
        for pn in acc: SUM[(vname, sname, pn)] = np.mean(acc[pn], axis=0)
for pn, _, _ in PER:
    for sname in ('panel', 'zor'):
        line = f'  {pn:13s} | {sname:5s} '
        for vname in ('S69', 'S70 bekle', 'S70 hemen'):
            g, w, tr = SUM[(vname, sname, pn)]
            line += f'| {g:+6.2f} / %{w*100:4.1f} / {tr:4.1f} '
        yaz(line)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_70_hemen.txt'), 'w').write('\n'.join(out) + '\n')
