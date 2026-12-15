"""15 Aralik 2026: "Amac zaten bir mumda hemen 20 dolar kar toplamak, boyle dakikalarca degil; her mum asagi dik de inmez."
HIZLI SEPET: sepet kac islemle ayni anda acilirsa +20 $ kac dakikada gelir, kac sepet kazanir, 200 $ ne siklikla gider?
Ayni anda 1/2/4/6/8 islem (0.03 lot) ve 4 ile acip 3 / 6 $ terste 8'e kadar ekleme; yon RSI geri donus, 5 dk 2 $ geri donus, uyum4, rastgele;
hedef toplam +20 $. Akis altin_kademeli.py ile ayni (200 $, kilit %75 / 100 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $).
sure_medyan: sepetin acilistan kapanisa medyan dakikasi; 5dk_ici: 5 dakikada kapanan sepet payi; kazanan: hedefle / kilitle kapanan sepet payi.
  python3 -I altin_hizli_sepet.py  (sonuc: altin_hizli_sepet.csv, ozet altin_hizli_sepet.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run11(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nmax, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake):
    """Stopsuz sepet + KADEMELI EKLEME: sepet 'first' islemle acilir (0 = hepsi), fiyat her 'step' $ ters gidince 1 islem eklenir
    (en fazla m = E // ptb). Hedef: btp_fix > 0 ise toplam sabit, degilse islem basina tpt. Akis run8 ile ayni (kilitte kar cekilir,
    200 $ biterse yeniden 200 $). Donus: net, batma, sepet, derin (en kotu anda bakiyenin %50'si eksi olan sepet)."""
    n = len(c); E = stake; out = 0.0; dep = stake; op = False; e = 0.0; d = 0; cost = 0.0; dreal = 0.0; ddone = False; q = 0.0
    peak = 0.0; wait = 0; nw = 0; nb = 0; ntr = 0; cnt = 0; k_open = 0; durs = np.empty(n, np.int64); nd = 0; m = 0; last = 0.0; deep = 0; isdeep = False
    for k in range(k0, n):
        if dstart[k] >= 0:
            dreal = 0.0; ddone = False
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
                op = False; nw += 1; dep += stake; E = stake; peak = 0.0; wait = k + 1
                durs[nd] = -(k - k_open + 1); nd += 1
                continue
            P = E - stake
            if lockf > 0.0 and peak >= lockmin and P + worst <= lockf * peak:
                lv = lockf * peak
                E += (lv - P) if po > lv - P else po
                op = False; nb += 1
                durs[nd] = k - k_open + 1; nd += 1
                if E > stake: out += E - stake; E = stake
                peak = 0.0; wait = k + 1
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
                E += r; dreal += r; op = False; nb += 1
                durs[nd] = k - k_open + 1; nd += 1
                if E - stake > peak: peak = E - stake
                if dreal >= target: ddone = True
        if (not op) and k >= k_stop:
            return E + out - dep, nw, nb, deep, ntr, durs[:nd]
        if (not op) and k >= wait and k < k_stop and win[k] and (not ddone) and sig[k] != 0 and k + 1 < n:
            e = o[k + 1]; d = sig[k]; m = nmax
            if ptb > 0.0:
                m = int(E // ptb)
                if m < 1: m = 1
                if m > nmax: m = nmax
            cnt = m if first == 0 else min(first, m)
            q = oz * cnt; cost = q * e * sp; op = True; last = e; isdeep = False; ntr += cnt; k_open = k + 1
    if op: E += q * d * (c[n - 1] - e) - cost
    return E + out - dep, nw, nb, deep, ntr, durs[:nd]

if __name__ == '__main__':
    S = YY.signals()
    yonler = ['rsi_asiri_geri', 'geri_don_5dk_2$', 'uyum4', 'rastgele']
    acilis = {'1 islem': (1, 0, 0.0), '2 islem': (2, 0, 0.0), '4 islem': (4, 0, 0.0), '6 islem': (6, 0, 0.0), '8 islem': (8, 0, 0.0),
              '4 + her 3 $ 8e kadar': (8, 4, 3.0), '4 + her 6 $ 8e kadar': (8, 4, 6.0)}
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for yn, an in itertools.product(yonler, acilis):
        sig = S[yn]; nmax, fi, st = acilis[an]
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run11(o, h, l, c, sig, T.win, T.dstart, A.D0[d0], A.D1[d1], 3.0, nmax, 0.0, fi, st, 20.0, 0.0, 0.0001, 300.0, 0.75, 100.0, 200.0)
            res[i] = r; D.append(du)
        *rd, dd = run11(o, h, l, c, sig, T.win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nmax, 0.0, fi, st, 20.0, 0.0, 0.0001, 300.0, 0.75, 100.0, 200.0)
        D = np.concatenate(D); win = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(yon=yn, acilis=an, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22, arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(),
                         batma_a=nw[wa].mean(), batma_b=nw[wb].mean(), kazanan=len(win) / max(len(D), 1), sure_medyan=float(np.median(win)) if len(win) else 0.0,
                         dk5_ici=(win <= 5).sum() / max(len(win), 1), sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22,
                         batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_hizli_sepet.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
