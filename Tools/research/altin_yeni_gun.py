"""15 Aralik 2026: kullanici surum 56'yi Strategy Tester'da 1-14 Ara 2026 calistirdi: "RISK BITTI, kasa +370.20 $ korundu", bakiye 355.17 $,
"yeni gunde islem acmiyor". Surum 47'den beri: turun 200 $ risk parasi bitince bot kasaya dokunmamak icin tamamen durur (BASLAT = sifirdan;
Strategy Tester'da panel dugmeleri calismaz). HESAP TESTI, dis para yok, 200 $ ile baslar: mode 0 = risk bitince dur (surum 56),
mode 1 = ertesi gun TR 08:00'de kasadan yeni 200 $ ile kendi baslar (surum 57), mode 2 = hemen kasadan yeni tur. Sepet surum 56
(5 x 0.03, RSI 72/28, en gec 15 dk sonra RSI tarafi) ve 3 x 0.03; spread panel 0.20 $. 22 islem gunluk pencereler + 1-10 Ara 2026 (veri 10 Aralik'ta bitiyor).
  python3 -I altin_yeni_gun.py  (sonuc: altin_yeni_gun.csv, ozet altin_yeni_gun.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run15(o, h, l, c, sig, sigb, wrelax, win, dstart, nxt, mode, k0, k_stop, oz, narr, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake):
    """run14 + HESAP: dis para yok. 200 $ (turun risk parasi) bitince: mode 0 = bot tamamen durur (surum 56, kasa korunur);
    mode 1 = ertesi gun basinda kasadan yeni 200 $ (kasa < 200 ise kasanin hepsi) ile yeni tur (surum 57); mode 2 = hemen kasadan yeni tur.
    Donus: hesap sonu (bakiye), batma, sepet, durdu (1 = bot risk bitti ile durdu / hesap bitti), islem, sureler."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; t0 = k0; nw = 0; nb = 0; ntr = 0; cnt = 0; k_open = 0; durs = np.empty(n, np.int64); nd = 0; m = 0; last = 0.0; deep = 0; isdeep = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
            if not op: t0 = k
        if op:
            wp = l[k] if d == 1 else h[k]; bp = h[k] if d == 1 else l[k]
            po = q * d * (o[k] - e) - cost
            added = False
            if step > 0.0:
                while cnt < m:
                    nx = last - d * step
                    if (d == 1 and wp <= nx) or (d == -1 and wp >= nx):
                        px = nx
                        if (d == 1 and o[k] < nx) or (d == -1 and o[k] > nx): px = o[k]
                        e = (e * q + px * oz) / (q + oz); q += oz; cost += oz * px * sp; cnt += 1; ntr += 1; last = px; added = True
                    else:
                        break
            worst = min(po, q * d * (wp - e) - cost); best = q * d * (bp - e) - cost
            if worst <= -0.5 * E and not isdeep:
                isdeep = True; deep += 1
            if E + worst <= 0.0:
                op = False; nw += 1; peak = 0.0
                durs[nd] = -(k - k_open + 1); nd += 1
                if mode == 0 or out < 1.0:
                    return E + worst + out, nw, nb, 1, ntr, durs[:nd]
                if out >= stake:
                    out -= stake; E = stake
                else:
                    E = out; out = 0.0
                if mode == 1:
                    wait = nxt[k]; t0 = wait
                else:
                    wait = k + 1; t0 = k + 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                E += (lv - P) if po > lv - P else po
                op = False; nb += 1
                durs[nd] = k - k_open + 1; nd += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1; t0 = k + 1
                continue
            btp = btp_fix if btp_fix > 0.0 else tpt * cnt
            r = 0.0; done = False
            fc = q * d * (c[k] - e) - cost
            if added:
                if fc >= btp: r = fc; done = True
            elif po >= btp: r = po; done = True
            elif best >= btp: r = btp; done = True
            if not done and dreal + fc >= target: r = fc; done = True
            if done:
                E += r; dreal += r; op = False; nb += 1; t0 = k
                durs[nd] = k - k_open + 1; nd += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E + out, nw, nb, 0, ntr, durs[:nd]
        s = sig[k]
        if s == 0 and k - t0 >= wrelax: s = sigb[k]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and s != 0 and k + 1 < n:
            e = o[k + 1]; d = s; m = narr[k]
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > 8: m = 8
            cnt = m if first == 0 else min(first, m)
            q = oz * cnt; cost = q * e * sp; op = True; last = e; isdeep = False; ntr += cnt; k_open = k + 1
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out, nw, nb, 0, ntr, durs[:nd]


if __name__ == '__main__':
    M = A.M; cs = M.c
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    sa = np.where(rsi > 72, -1, np.where(rsi < 28, 1, 0)).astype(np.int64); sb = np.where(rsi >= 50, -1, 1).astype(np.int64)
    n = len(c); ds = np.flatnonzero(T.dstart >= 0); nxt = np.full(n, n - 1, np.int64)
    j = np.searchsorted(ds, np.arange(n), side='right'); ok = j < len(ds); nxt[ok] = ds[j[ok]]
    sizes = {'5 x 0.03': np.full(n, 5, np.int64), '3 x 0.03': np.full(n, 3, np.int64)}
    modes = {'risk bitince dur (surum 56)': 0, 'ertesi gun kasadan 200 $ (surum 57)': 1, 'hemen kasadan 200 $': 2}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []
    for (zn, narr), (mn, md) in itertools.product(sizes.items(), modes.items()):
        res = np.empty((len(starts), 4))
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            bal, nw, nb, stop, ntr, du = run15(o, h, l, c, sa, sb, 15, T.win, T.dstart, nxt, md, A.D0[d0], A.D1[d1], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, 0.000054, 300.0, 0.75, 100.0, 200.0)
            res[i] = (bal, nw, nb, stop)
        bal, nw, nb, stop = res.T
        rd = run15(o, h, l, c, sa, sb, 15, T.win, T.dstart, nxt, md, A.D0[dv[0]], A.D1[dv[-1]], 3.0, narr, 0.0, 0, 0.0, 20.0, 0.0, 0.000054, 300.0, 0.75, 100.0, 200.0)
        for per, m in (('2022-24', wa), ('2025-26', wb)):
            b = bal[m]
            rows.append(dict(boy=zn, risk_bitince=mn, donem=per, son_ort=b.mean(), son_medyan=np.median(b), arti_pay=(b > 200).mean(),
                             yarisi_gitti=(b < 100).mean(), bitti=(b < 20).mean(), risk_bitti=nw[m].mean(), sepet=nb[m].mean()))
        rows.append(dict(boy=zn, risk_bitince=mn, donem='1-10 Ara 2026', son_ort=rd[0], son_medyan=rd[0], arti_pay=float(rd[0] > 200),
                         yarisi_gitti=float(rd[0] < 100), bitti=float(rd[0] < 20), risk_bitti=rd[1], sepet=rd[2]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_yeni_gun.csv'), index=False, float_format='%.4f')
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 100)
    print(df.round(2).to_string())
