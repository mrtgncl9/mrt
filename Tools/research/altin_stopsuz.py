"""Istek (14 Aralik 2026): "Stop koymadan ver surum".
Surum 43 sepeti STOPSUZ: sepet bosken 8 x 0.03 lot (24 ons) AYNI ANDA, 8 islemin toplam kari (spread dahil) +20 $ olunca hepsi
kapanir. Islem stopu YOK, sepet stopu YOK, gunluk zarar siniri YOK. Yeni sepet sadece 05:00-20:45 UTC (TR 08:00-23:45), hafta ici;
gunluk hedef +300 $ (kapanan + acik) olunca o gun yeni sepet yok.
  a) gun sonu kapat : acik sepet 20:45'te (TR 23:45) ne durumdaysa kapanir (zararla da)
  b) hedefe kadar tut: acik sepet KAPANMAZ; gece / hafta sonu dahil +20 $ olana kadar beklenir (swap hesaba katilmadi)
Hesap: Exness stop out ~%0 -> varlik (bakiye + acik zarar) 0'a inerse hesap biter. Acik zarar mum icindeki en kotu fiyatla.
M1 yon yontemleri altin_m1_yon.py ile ayni. XAUUSD 1 dk 2022-02 .. 2026-12-10, spread %0.01.
SECIM 2022-24; TEST 2025-26; gorulmemis 1-10 Aralik 2026.
  python3 -I altin_stopsuz.py"""
import os, sys
import numpy as np, pandas as pd
from numba import njit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_m1_yon as Mx

o, h, l, c = A.o1, A.h1, A.l1, A.c1
OZ = 3.0; N8 = 8; BTP = 20.0; SP = 0.0001; DAY_T = 300.0
ND = len(A.days)
valid = np.array([A.D1[i] - A.D0[i] >= 60 for i in range(ND)])
win = np.zeros(len(c), np.bool_); dstart = np.full(len(c), -1, np.int64); dend = np.zeros(len(c), np.bool_)
for i in range(ND):
    if not valid[i]: continue
    win[A.D0[i]:A.D1[i] - 1] = True; dstart[A.D0[i]] = i; dend[A.D1[i] - 1] = True


@njit(cache=True)
def baskets(o, h, l, c, sig, win, dstart, dend, oz, nmax, btp, sp, target, carry, k0):
    n = len(c); cap = n // 5
    K_in = np.zeros(cap, np.int64); K_out = np.zeros(cap, np.int64); D_in = np.zeros(cap, np.int64); D_out = np.zeros(cap, np.int64)
    RES = np.zeros(cap); MAE = np.zeros(cap); m = 0
    op = False; e = 0.0; d = 0; cost = 0.0; mae = 0.0; kin = 0; din = 0
    day = -1; dreal = 0.0; ddone = False
    q = oz * nmax
    for k in range(k0, n):
        if dstart[k] >= 0:
            day = dstart[k]; dreal = 0.0; ddone = False
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = q * d * (wp - e) - cost; best = q * d * (bp - e) - cost
            if po < mae: mae = po
            if worst < mae: mae = worst
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if day >= 0 and dreal + fc >= target: r = fc; done = True
                elif (not carry) and dend[k]: r = fc; done = True
            if done:
                K_in[m] = kin; K_out[m] = k; D_in[m] = din; D_out[m] = day; RES[m] = r; MAE[m] = mae; m += 1
                op = False; dreal += r
                if dreal >= target: ddone = True
        if (not op) and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; cost = q * e * sp; mae = -cost; kin = k + 1; din = day; op = True
    if op:
        K_in[m] = kin; K_out[m] = n - 1; D_in[m] = din; D_out[m] = day; RES[m] = q * d * (c[n - 1] - e) - cost; MAE[m] = mae; m += 1
    return K_in[:m], K_out[:m], D_in[:m], D_out[:m], RES[:m], MAE[:m]


@njit(cache=True)
def account_run(o, h, l, c, sig, win, dstart, dend, oz, nmax, btp, sp, target, carry, k0, k_stop, E0):
    """Bot k0'da (gun basi) hesaba E0 ile eklenir; k_stop'tan sonra yeni sepet acmaz ama acik sepet kapanana kadar tutulur.
    Varlik (bakiye + mum icindeki en kotu acik zarar) 0'a inerse hesap biter. Donus: son bakiye, bitti mi, sepet sayisi."""
    n = len(c); E = E0; q = oz * nmax
    op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; nb = 0
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
        if op:
            po = q * d * (o[k] - e) - cost
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if E + worst <= 0.0:
                return 0.0, True, nb
            r = 0.0; done = False
            if po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            else:
                fc = q * d * (c[k] - e) - cost
                if dreal + fc >= target: r = fc; done = True
                elif (not carry) and dend[k]: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E, False, nb
        if (not op) and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; cost = q * e * sp; op = True
    if op:
        E += q * d * (c[n - 1] - e) - cost
    return E, E <= 0.0, nb


def analyse(sig, carry):
    ki, ko, di, do, res, mae = baskets(o, h, l, c, sig, win, dstart, dend, OZ, N8, BTP, SP, DAY_T, carry, A.D0[0])
    hold = (ko - ki) / 60.0
    out = dict(sepet_gun=len(res) / valid.sum(), kazanan=(res > 0).mean(), mae50=np.percentile(mae, 50), mae99=np.percentile(mae, 1),
               mae_min=mae.min(), tut50=np.median(hold), tut99=np.percentile(hold, 99), tut_max=hold.max())
    vidx = np.flatnonzero(valid & ~A.dec)
    starts = list(range(0, len(vidx) - 22, 11))
    for E0 in (200.0, 500.0, 1000.0):
        fin = []; dead = []; yr = []
        for s0 in starts:
            d0, d1 = vidx[s0], vidx[s0 + 21]
            E, dd, nb = account_run(o, h, l, c, sig, win, dstart, dend, OZ, N8, BTP, SP, DAY_T, carry, A.D0[d0], A.D1[d1], E0)
            fin.append(E); dead.append(dd); yr.append(A.yrs[d0])
        fin = np.array(fin); dead = np.array(dead); yr = np.array(yr)
        a = yr <= 2024; b = yr >= 2025
        out[f'bitti_{int(E0)}_a'] = int(dead[a].sum()); out[f'bitti_{int(E0)}_b'] = int(dead[b].sum())
        out['pencere_a'] = int(a.sum()); out['pencere_b'] = int(b.sum())
        out[f'gun_{int(E0)}_a'] = (fin[a] - E0).mean() / 22; out[f'gun_{int(E0)}_b'] = (fin[b] - E0).mean() / 22
        out[f'medyan_{int(E0)}'] = np.median(fin)
    dv = np.flatnonzero(valid & A.dec)
    E, dd, nb = account_run(o, h, l, c, sig, win, dstart, dend, OZ, N8, BTP, SP, DAY_T, carry, A.D0[dv[0]], A.D1[dv[-1]], 200.0)
    out['aralik_200'] = E; out['aralik_bitti'] = dd; out['aralik_sepet'] = nb
    return out, (ki, ko, di, do, res, mae)


if __name__ == '__main__' and len(sys.argv) == 1:
    S = Mx.signals(); rows = []
    print('STOPSUZ SEPET: 8 x 0.03 lot ayni anda, toplam +20 $ olunca kapanir; islem / sepet / gunluk zarar stopu YOK', flush=True)
    print('Hesap testi: bot her pencerede (22 islem gunu, 11 gunde bir; 2022-24: pencere_a, 2025-26: pencere_b) yeni hesaba eklenir;', flush=True)
    print('varlik 0 olursa hesap biter. $/gun = (son bakiye - baslangic) / 22, biten hesaplar dahil.', flush=True)
    for name in ('uyum4', 'son15', 'son5', 'oylama_6', 'supertrend', 'rastgele'):
        for carry, cname in ((0, 'gun sonu kapat'), (1, 'hedefe kadar tut')):
            s, _ = analyse(S[name], carry); s.update(yon=name, mod=cname); rows.append(s)
            print(f'{name:>10} {cname:>16} | sepet/gun {s["sepet_gun"]:4.1f}, kazanan %{100 * s["kazanan"]:5.1f}, en buyuk acik zarar medyan {s["mae50"]:+4.0f} / %99 {s["mae99"]:+6.0f} / en kotu {s["mae_min"]:+7.0f} $, '
                  f'tutma %99 {s["tut99"]:5.0f} dk | 200 $ hesap: biten {s["bitti_200_a"]}/{s["pencere_a"]} + {s["bitti_200_b"]}/{s["pencere_b"]}, '
                  f'{s["gun_200_a"]:+6.2f} / {s["gun_200_b"]:+6.2f} $/gun, medyan son {s["medyan_200"]:5.0f} $ | 1000 $: biten {s["bitti_1000_a"]} + {s["bitti_1000_b"]}, '
                  f'{s["gun_1000_a"]:+6.2f} / {s["gun_1000_b"]:+6.2f} $/gun | 1-10 Ara 200 $ -> {s["aralik_200"]:4.0f} $ ({s["aralik_sepet"]} sepet{", BITTI" if s["aralik_bitti"] else ""})', flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_stopsuz.csv'), index=False, float_format='%.4f')
