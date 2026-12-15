"""15 Aralik 2026: "Ver daha iyi surum olarak" (surum 51: ayni anda 8 islem, +20 $ medyan 2 dk; 200 $ her ~11 sepette gidiyor ve
kasaya gecmemis tur kari da gidiyor). HER SEPET KASAYA: her kazanan sepetin kari hemen kasaya gecer, riske hep sadece 200 $ girer
(bot icinde: her karli sepetten sonra yeni tur). Kar kilidi %75 / 100 $ (surum 51) ile karsilastirma; yon, ayni anda islem, sakin piyasa filtresi.
Akis altin_hizli_sepet.py ile ayni (200 $ biterse yeniden 200 $).
  python3 -I altin_her_sepet_kasa.py  (sonuc: altin_her_sepet_kasa.csv, ozet altin_her_sepet_kasa.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import altin_en_iyi_yon as YY
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

@njit(cache=True)
def run12(o, h, l, c, sig, win, dstart, k0, k_stop, oz, nmax, ptb, first, step, btp_fix, tpt, sp, target, lockf, lockmin, stake, bank):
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
                if bank and E > stake:
                    out += E - stake; E = stake; peak = 0.0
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
    M = A.M
    r60 = ((M.h.rolling(60).max() - M.l.rolling(60).min()) / M.c * 100).values
    di = np.searchsorted(A.D0, np.arange(len(c)), side='right') - 1
    yr_bar = np.where(di >= 0, A.yrs[np.clip(di, 0, None)], 0)
    a_mask = T.win & (yr_bar <= 2024)
    filtre = {'yok': np.ones(len(c), bool)}
    for qq in (0.35, 0.5):
        thr = np.nanquantile(r60[a_mask], qq)
        filtre[f'60dk aralik < %{100 * qq:.0f}lik ({thr:.3f}%)'] = np.nan_to_num(r60, nan=9.0) < thr
    kasa = {'kilit %75/100 (surum 51)': (0.75, 100.0, False), 'her sepet kasaya': (0.0, 0.0, True)}
    yonler = ['rsi_asiri_geri', 'geri_don_5dk_2$', 'uyum4', 'rastgele']
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    rows = []; t0 = time.time()
    for yn, kn, fn, nmax in itertools.product(yonler, kasa, filtre, (8, 6, 4, 2)):
        sig = S[yn]; win = T.win & filtre[fn]; lf, lm, bk = kasa[kn]
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run12(o, h, l, c, sig, win, T.dstart, A.D0[d0], A.D1[d1], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, 0.0001, 300.0, lf, lm, 200.0, bk)
            res[i] = r; D.append(du)
        *rd, dd = run12(o, h, l, c, sig, win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, 0.0001, 300.0, lf, lm, 200.0, bk)
        D = np.concatenate(D); wn = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(yon=yn, kasa=kn, filtre=fn, islem=nmax, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                         arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                         kazanan=len(wn) / max(len(D), 1), sure_medyan=float(np.median(wn)) if len(wn) else 0.0, dk5_ici=(wn <= 5).sum() / max(len(wn), 1),
                         batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22,
                         sepet_basi=net.sum() / max(nb.sum(), 1), aralik=rd[0], aralik_batma=rd[1], aralik_sepet=rd[2]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_her_sepet_kasa.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
