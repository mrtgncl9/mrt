"""15 Aralik 2026: "Ver daha iyi surum olarak" (surum 51: ayni anda 8 islem, +20 $ medyan 2 dk, ama her ~11 sepette 200 $ gidiyor).
Kullanicinin sozu: "her mum asagi dik de inmez". Hesabi bitiren sepetler altin sert oynarken aciliyor mu? HIZLI SEPET + SAKIN PIYASA FILTRESI:
sepet sadece son 60 dk (ya da 15 dk) fiyat araligi esigin altindayken acilir. Esik $ olarak ve fiyatin %'si olarak (altin 1800 -> 3700).
Yon RSI geri donus / 5 dk geri donus / uyum4 / rastgele, ayni anda 8 / 6 / 4 islem, saat tum gun / TR 08-15. Akis altin_hizli_sepet.py ile ayni.
  python3 -I altin_sakin_piyasa.py  (sonuc: altin_sakin_piyasa.csv, ozet altin_sakin_piyasa.txt)"""
import sys, os, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import altin_en_iyi_yon as YY
from altin_hizli_sepet import run11
T = YY.T; A = YY.A; o, h, l, c = T.o, T.h, T.l, T.c

if __name__ == '__main__':
    S = YY.signals()
    M = A.M
    r60 = ((M.h.rolling(60).max() - M.l.rolling(60).min()) / M.c * 100).values     # son 60 dk araligi, fiyatin %'si
    r15 = ((M.h.rolling(15).max() - M.l.rolling(15).min()) / M.c * 100).values
    hr = M.index.hour.values
    vidx = np.flatnonzero(T.valid & ~A.dec); starts = list(range(0, len(vidx) - 22, 11))
    yrw = np.array([A.yrs[vidx[s]] for s in starts]); wa = yrw <= 2024; wb = yrw >= 2025
    dv = np.flatnonzero(T.valid & A.dec)
    di = np.searchsorted(A.D0, np.arange(len(c)), side='right') - 1
    yr_bar = np.where(di >= 0, A.yrs[np.clip(di, 0, None)], 0)
    a_mask = T.win & (yr_bar <= 2024)
    filtre = {'yok': np.ones(len(c), bool)}
    for nm, arr in (('60dk', r60), ('15dk', r15)):
        for qq in (0.2, 0.35, 0.5, 0.7):
            thr = np.nanquantile(arr[a_mask], qq)                 # esik sadece 2022-24'ten
            filtre[f'{nm} aralik < %{100 * qq:.0f}lik ({thr:.3f}%)'] = np.nan_to_num(arr, nan=9.0) < thr
    saat = {'tum gun': T.win, 'TR 08-15': T.win & (hr >= 5) & (hr < 12)}
    yonler = ['rsi_asiri_geri', 'geri_don_5dk_2$', 'uyum4', 'rastgele']
    rows = []; t0 = time.time()
    for yn, fn, sn, nmax in itertools.product(yonler, filtre, saat, (8, 6, 4)):
        sig = S[yn]; win = saat[sn] & filtre[fn]
        res = np.empty((len(starts), 5)); D = []
        for i, s0 in enumerate(starts):
            d0, d1 = vidx[s0], vidx[s0 + 21]
            *r, du = run11(o, h, l, c, sig, win, T.dstart, A.D0[d0], A.D1[d1], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, 0.0001, 300.0, 0.75, 100.0, 200.0)
            res[i] = r; D.append(du)
        *rd, dd = run11(o, h, l, c, sig, win, T.dstart, A.D0[dv[0]], A.D1[dv[-1]], 3.0, nmax, 0.0, 0, 0.0, 20.0, 0.0, 0.0001, 300.0, 0.75, 100.0, 200.0)
        D = np.concatenate(D); wn = D[D > 0]
        net, nw, nb, dp, ntr = res.T
        rows.append(dict(yon=yn, filtre=fn, saat=sn, islem=nmax, gun_a=net[wa].mean() / 22, gun_b=net[wb].mean() / 22,
                         arti_a=(net[wa] > 0).mean(), arti_b=(net[wb] > 0).mean(), batma_a=nw[wa].mean(), batma_b=nw[wb].mean(),
                         kazanan=len(wn) / max(len(D), 1), sure_medyan=float(np.median(wn)) if len(wn) else 0.0,
                         batma_sonrasi_sepet=len(D) / max(nw.sum(), 1), sepet_gun=nb.mean() / 22, islem_gun=ntr.mean() / 22,
                         aralik=rd[0], aralik_batma=rd[1]))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'altin_sakin_piyasa.csv'), index=False, float_format='%.4f')
    print(f'{len(df)} ayar, {time.time() - t0:.0f} sn', flush=True)
