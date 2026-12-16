"""SURUM 69: "HESAP SIFIRLANIYOR BOYLE" TESTI (16 Aralik 2026). Veri: saati duzeltilmis 1 dk altin (altin_veri_utc.py).
Sorun: surum 67/68 200 $ hesapta 1 lot, stop -180 $: tek kayip hesabin %90'i. Soru: islem basina kac $ riske edilirse hesap
sifirlanmaz ve gunde en cok ne kazanilir?
Yon: surum 66-68 ile ayni (gun acilisi +- 0.25 x dunku aralik, ilk gecilen yon; TR 10:00'da takilinca kirilim olduysa hemen o yonde).
Islem: gunde tek islem. Stop fiyatta s $ (net, spread dahil), hedef m x s (m = 0: hedef yok, NY 16:55'te kapanir).
Lot = bakiye x f / (100 x s) (0.01'e asagi yuvarli; 0.01 lot bakiyenin %50'sinden (son bolumde %25-%50) fazlasini riske ediyorsa o gun islem yok;
1:2000 teminatin %90'ini gecmez). Gunluk akis (kullanicinin plani): her gun TR 10:00'da takil, gun sonunda bakiye 200 $'i
gecerse fazlasi cekilir; zararda para eklenmez. 22 islem gunluk pencereler (her gun bir pencere baslar).
Sifirlandi = bakiye 20 $'in altina dustu. Kazanc/gun = (cekilen + son bakiye - 200) / 22.
Secim yalniz A (2022-24) ile; B 2025 ve C 2026 dogrulama. Spread: panel (fiyat x 0.0054% = 0.20 $) ve zor (%0.01 = 0.37 $).
  BTC1M=<duzeltilmis pkl> python3 -I altin_69_koruma.py   -> altin_69_koruma.txt"""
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
T_ATT = (2 * 60 - 1020) % 1440                        # NY 02:00 = TR 10:00 kis
WIN = 22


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
    """giristen sonraki fiyat noktalari (dakika ici yol), acilis mi, dakika; son cikis fiyati (saat / seans / gun sonu)."""
    P_, F_, M_ = [], [], []
    j = j0
    while j < b:
        if j > j0 and sm[j] >= EXIT_S: return np.array(P_), np.array(F_, bool), np.array(M_), o[j], tmin[j] - tmin[j0]
        pts = path(j)
        for q in range(q0 + 1 if j == j0 else 0, 4):
            P_.append(pts[q]); F_.append(q == 0); M_.append(tmin[j] - tmin[j0])
        if j + 1 >= n or tmin[j + 1] - tmin[j] >= 30: return np.array(P_), np.array(F_, bool), np.array(M_), c[j], tmin[j] - tmin[j0]
        j += 1
    return np.array(P_), np.array(F_, bool), np.array(M_), c[b - 1], tmin[b - 1] - tmin[j0]


days = []                                             # (gun, e, d, P, F, M, Xend, Mend)
starts = np.r_[0, np.nonzero(np.diff(dn))[0] + 1]
ends = np.r_[starts[1:], n]
for i in range(1, len(starts)):
    a, b = starts[i], ends[i]; pa, pb = starts[i - 1], ends[i - 1]
    if b - a < 60 or pb - pa < 60: continue
    if pd.Timestamp(t[a]) < pd.Timestamp('2022-01-01') or pd.Timestamp(t[a]) >= pd.Timestamp('2026-12-11'): continue
    R = h[pa:pb].max() - l[pa:pb].min()
    if R <= 0: continue
    up = o[a] + K * R; dw = o[a] - K * R
    jx, qx, d = first_cross(a, b, up, dw)
    if d == 0: continue
    jT = a + int(np.searchsorted(sm[a:b], T_ATT))
    if jx < jT:
        if jT >= b or sm[jT] > LAST_S: continue
        j0, q0, e = jT, 0, o[jT]
    else:
        j0, q0 = jx, qx
        e = (o[jx] if qx == 0 else (up if d > 0 else dw))
    Pp, Ff, Mm, Xe, Me = trade_path(j0, q0, b)
    days.append((pd.Timestamp(t[a]), e, d, Pp, Ff, Mm, Xe, Me, R))

GUN = pd.DatetimeIndex([x[0] for x in days]); E = np.array([x[1] for x in days]); RR = np.array([x[8] for x in days])
S_LIST = (1.0, 2.0, 3.0, 5.0, 8.0, 12.0, 20.0, -0.25, -0.5)     # eksi: dunku araligin payi (-0.5 = 0.5 x R, surum 66 stopu)


def s_arr(s):
    return RR * (-s) if s < 0 else np.full(len(days), s)
M_LIST = (1.0, 1.5, 2.0, 3.0, 4.0, 0.0)
F_LIST = (0.05, 0.10, 0.15, 0.20, 0.25, 0.33, 0.50)


def outcome(dd_sign, s, m, spf):
    """her gun icin lot basina net kar (fiyat $), neden (1 hedef, -1 stop, 0 saat), dakika."""
    res = np.empty(len(days)); why = np.empty(len(days), np.int64); mins = np.empty(len(days))
    sa = s if isinstance(s, np.ndarray) else s_arr(s)
    for k, (g, e, d, Pp, Ff, Mm, Xe, Me, _) in enumerate(days):
        s = sa[k]
        dd = d * dd_sign; cost = e * spf
        fav = (Pp - e) * dd
        TPL = (m * s if m > 0 else 0) + cost if m > 0 else np.inf
        SLL = s - cost
        it = np.argmax(fav >= TPL) if (m > 0 and len(fav) and (fav >= TPL).any()) else 10**9
        is_ = np.argmax(fav <= -SLL) if (len(fav) and (fav <= -SLL).any()) else 10**9
        if it == 10**9 and is_ == 10**9:
            res[k] = (Xe - e) * dd - cost; why[k] = 0; mins[k] = Me
        elif it < is_:
            res[k] = (fav[it] if Ff[it] else TPL) - cost; why[k] = 1; mins[k] = Mm[it]
        else:
            res[k] = (fav[is_] if Ff[is_] else -SLL) - cost; why[k] = -1; mins[k] = Mm[is_]
    return res, why, mins


@njit(cache=True)
def windows(res, E, idx, f, s, fixlot, win, cap=0.5):
    """idx: donemdeki gunlerin sirasi. Her baslangic icin 22 gun: lot, kar, 200 ustu cekilir. Donus: kazanc/gun, sifirlandi, +200 gun."""
    nw = len(idx) - win + 1
    out = np.empty(nw); wiped = np.zeros(nw); g200 = np.zeros(nw); traded = np.zeros(nw)
    for w in range(nw):
        B = 200.0; wd = 0.0; dead = False
        for k in range(win):
            i = idx[w + k]
            if dead: continue
            if fixlot > 0:
                L = fixlot
            else:
                L = np.floor(B * f / (100.0 * s[i]) / 0.01 + 1e-9) * 0.01
                if L < 0.01:
                    if 0.01 * 100.0 * s[i] <= cap * B: L = 0.01
                    else: continue
            Lm = np.floor(0.9 * B * 2000.0 / (100.0 * E[i]) / 0.01 + 1e-9) * 0.01
            if L > Lm: L = Lm
            if L < 0.01:
                dead = True; continue
            pnl = res[i] * 100.0 * L
            if pnl < -B: pnl = -B
            B += pnl; traded[w] += 1
            if pnl >= 199.0: g200[w] += 1
            if B > 200.0:
                wd += B - 200.0; B = 200.0
            if B < 20.0: dead = True
        out[w] = (wd + B - 200.0) / win
        wiped[w] = 1.0 if dead else 0.0
    return out, wiped, g200, traded


PER = (('A 2022-24', '2022-01-01', '2025-01-01'), ('B 2025', '2025-01-01', '2026-01-01'), ('C 2026', '2026-01-01', '2026-12-11'),
       ('D son 30 gun', '2026-11-10', '2026-12-11'))
IDX = {pn: np.nonzero((GUN >= a0) & (GUN < b0))[0] for pn, a0, b0 in PER}

out = []
def yaz(x=''):
    print(x); out.append(x)

yaz(__doc__.split('\n')[0]); yaz(f'{len(days)} islem gunu.'); yaz('')

rows = []
cache = {}
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    for s in S_LIST:
        for m in M_LIST:
            res, why, mins = outcome(1, s, m, spf)
            cache[(sname, s, m)] = (res, why, mins)
            for f in F_LIST:
                for pn, _, _ in PER:
                    idx = IDX[pn]
                    if pn.startswith('D'):
                        x, wp, g2, tr = windows(res, E, idx, f, s_arr(s), 0.0, len(idx))
                    else:
                        x, wp, g2, tr = windows(res, E, idx, f, s_arr(s), 0.0, WIN)
                    rows.append((sname, s, m, f, pn, x.mean(), np.median(x), wp.mean(), g2.sum() / tr.sum() if tr.sum() else 0,
                                 tr.mean(), (why[idx] == 1).mean(), (why[idx] == -1).mean(), np.median(mins[idx])))
R = pd.DataFrame(rows, columns=['spread', 's', 'm', 'f', 'donem', 'gun_ort', 'gun_med', 'sifir', 'g200', 'islem', 'hedef', 'stop', 'dk'])

# surum 67/68: 1 lot, hedef +200 $ / stop -180 $ (fiyatta 2.0 / 1.8 $)
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    L67 = np.minimum(1.0, np.floor(0.9 * 200 * 2000 / (100 * E) / 0.01 + 1e-9) * 0.01)    # surum 67: 1 lot, teminat yetmezse kisilir
    S67 = 1.8 / L67                                    # -180 $ ve +200 $ lot ne olursa olsun
    res, why, mins = outcome(1, S67, 2.0 / 1.8, spf)
    yaz(f'SURUM 67/68 (1 lot, +200 / -180 $), spread {sname}:')
    for pn, _, _ in PER:
        idx = IDX[pn]
        x, wp, g2, tr = windows(res, E, idx, 0, S67, 1.0, WIN if not pn.startswith('D') else len(idx))
        yaz(f'  {pn:13s}: gunde {x.mean():+7.2f} $ | 22 gunde sifirlanan hesap %{wp.mean()*100:5.1f} | +200 gun %{g2.sum()/max(tr.sum(),1)*100:4.1f} '
            f'| pencerede islem gunu ort. {tr.mean():4.1f}')
    yaz('')

A = R[(R.donem == 'A 2022-24') & (R.spread == 'panel')].copy()
yaz('A (2022-24) panel spreadi, sifirlanan hesap %5 veya az olan en iyi 15 ayar (s stop $, m hedef/stop, f risk/bakiye):')
yaz('   s     m     f   | donem         | gunde $ ort / ortanca | sifir % | +200 gun % | hedef % stop % | ortanca dk')
best = A[A.sifir <= 0.05].sort_values('gun_ort', ascending=False).head(15)
for _, r in best.iterrows():
    for pn, _, _ in PER:
        for sname in ('panel', 'zor'):
            q = R[(R.spread == sname) & (R.s == r.s) & (R.m == r.m) & (R.f == r.f) & (R.donem == pn)].iloc[0]
            yaz(f'  {r.s:4.1f} {r.m:4.1f} {r.f:5.2f} | {pn:13s} {sname:5s} | {q.gun_ort:+7.2f} / {q.gun_med:+7.2f} | {q.sifir*100:5.1f}  '
                f'| {q.g200*100:5.1f}      | {q.hedef*100:5.1f} {q.stop*100:5.1f}  | {q.dk:5.0f}')
    yaz('')

yaz('Risk (f) arttikca: her f icin A\'da en iyi (s, m) ve donem sonuclari (panel):')
for f in F_LIST:
    a = A[A.f == f].sort_values('gun_ort', ascending=False).iloc[0]
    line = f'  f {f:4.2f} s {a.s:4.1f} m {a.m:3.1f}:'
    for pn, _, _ in PER:
        q = R[(R.spread == 'panel') & (R.s == a.s) & (R.m == a.m) & (R.f == f) & (R.donem == pn)].iloc[0]
        line += f' | {pn[:6]} {q.gun_ort:+6.2f} $/gun sifir %{q.sifir*100:4.1f} +200 %{q.g200*100:4.1f}'
    yaz(line)
yaz('')

# rastgele yon (secilen en iyi ayar)
r0 = best.iloc[0]
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    res1 = cache[(sname, r0.s, r0.m)][0]
    res2, _, _ = outcome(-1, r0.s, r0.m, spf)
    line = f'Secilen ayar (s {r0.s}, m {r0.m}, f {r0.f}) {sname}: kirilim yonu / rastgele (iki yonun ortalamasi) gunde $:'
    for pn, _, _ in PER:
        idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
        x1 = windows(res1, E, idx, r0.f, s_arr(r0.s), 0.0, wl)[0].mean()
        x2 = windows(res2, E, idx, r0.f, s_arr(r0.s), 0.0, wl)[0].mean()
        line += f' | {pn[:6]} {x1:+6.2f} / {(x1 + x2) / 2:+6.2f}'
    yaz(line)
yaz('')
yaz('Secilen ayar, 0.01 lot siniri (InpMaxMinLotRiskPct) degisince (panel): gunde $ / sifirlanan pencere % / pencerede islem gunu')
res1 = cache[('panel', r0.s, r0.m)][0]
for cap in (0.25, 0.33, 0.40, 0.50):
    line = f'  sinir %{cap*100:3.0f}:'
    for pn, _, _ in PER:
        idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
        x, wp, g2, tr = windows(res1, E, idx, r0.f, s_arr(r0.s), 0.0, wl, cap)
        line += f' | {pn[:6]} {x.mean():+6.2f} $ %{wp.mean()*100:4.1f} {tr.mean():4.1f} gun'
    yaz(line)
yaz('')
yaz('SURUM 69 AYARI (stop 0.5 x aralik, hedef 2 x stop, risk %25, 0.01 lot siniri %40; A\'da %40 ve %50 esit kazanc, %40 daha az sifirlama):')
for sname, spf in (('panel', P.SP), ('zor', P.SP2)):
    r1 = cache[(sname, r0.s, r0.m)][0]
    r2 = outcome(-1, r0.s, r0.m, spf)[0]
    for pn, _, _ in PER:
        idx = IDX[pn]; wl = WIN if not pn.startswith('D') else len(idx)
        x, wp, g2, tr = windows(r1, E, idx, r0.f, s_arr(r0.s), 0.0, wl, 0.40)
        x2 = windows(r2, E, idx, r0.f, s_arr(r0.s), 0.0, wl, 0.40)[0]
        yaz(f'  {sname:5s} {pn:13s}: gunde {x.mean():+6.2f} $ (ortanca {np.median(x):+6.2f}) | sifirlanan pencere %{wp.mean()*100:4.1f} | 22 gunde islem {tr.mean():4.1f} gun '
            f'| rastgele yon {(x.mean() + x2.mean()) / 2:+6.2f} $ | 22 gun sonunda toplam ortanca {np.median(x)*wl:+7.1f} $')
# tek islemde zararin bakiyeye orani (secilen ayar, 200 $ bakiyede)
sa = s_arr(r0.s)
for pn, _, _ in PER[:3]:
    idx = IDX[pn]
    L = np.floor(200 * r0.f / (100 * sa[idx]) / 0.01 + 1e-9) * 0.01
    risk = np.where(L >= 0.01, L * 100 * sa[idx], np.where(sa[idx] <= 80, sa[idx], np.nan))    # 0.01 lot siniri %40 = 80 $
    ok = ~np.isnan(risk)
    yaz(f'  {pn}: 200 $ bakiyede islem acilan gun %{ok.mean()*100:4.1f}; stop olursa zarar ortanca {np.nanmedian(risk):5.1f} $, '
        f'%25 (50 $) ustu olan gun %{(risk[ok] > 50.5).mean()*100:4.1f}, en cok {np.nanmax(risk):5.1f} $')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_69_koruma.txt'), 'w').write('\n'.join(out) + '\n')
