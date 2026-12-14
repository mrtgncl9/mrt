"""14 Aralik 2026: "En iyi sekilde gunluk en cok kazanmak ayarlari dene, yon konusunda da gelistirme bak."
YON YARISI (stopsuz sepet): her yon yontemi icin sinyalden sonra fiyat once sepet hedefine mi (+20 $ + spread) gider, once 200 $ hesabi
bitiren ters harekete mi? 8 x 0.03 ve 4 x 0.03; 15 dk arayla ornek; 2022-24 ve 2025-26 ayri. Yeni yontemler: geri donus / devam
(N dk X $), RSI asiri uc, Bollinger, SMA240 uzaklik, trend + dusus, H1 EMA50. Diger dosyalar signals() kullanir.
  python3 -I altin_en_iyi_yon.py  (sonuc: altin_en_iyi_yon.txt)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x', 'kutuphane']
import numpy as np, pandas as pd
from numba import njit
import altin_stopsuz as T
import altin_m1_yon as Mx
A = T.A; o, h, l, c = T.o, T.h, T.l, T.c
cs = A.M.c
def sg(x): return np.sign(np.nan_to_num(np.asarray(x, float))).astype(np.int64)

def signals():
    S = Mx.signals()
    for N, X in ((5, 2.0), (5, 4.0), (15, 4.0), (15, 8.0), (30, 8.0), (60, 12.0)):
        mv = (cs - cs.shift(N)).values
        S[f'geri_don_{N}dk_{X:.0f}$'] = np.where(mv >= X, -1, np.where(mv <= -X, 1, 0)).astype(np.int64)
        S[f'devam_{N}dk_{X:.0f}$'] = -S[f'geri_don_{N}dk_{X:.0f}$']
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 - 100 / (1 + up / dn)).values
    S['rsi_asiri_geri'] = np.where(rsi > 75, -1, np.where(rsi < 25, 1, 0)).astype(np.int64)
    m = cs.rolling(20).mean(); sd = cs.rolling(20).std()
    S['bollinger_geri'] = np.where(cs > m + 2 * sd, -1, np.where(cs < m - 2 * sd, 1, 0)).astype(np.int64)
    S['bollinger_kirilim'] = -S['bollinger_geri']
    m240 = cs.rolling(240).mean()
    S['ort240_geri_5$'] = np.where(cs - m240 >= 5, -1, np.where(cs - m240 <= -5, 1, 0)).astype(np.int64)
    mv5 = (cs - cs.shift(5)).values; s60 = S['son60']
    S['trend60_dusus5_2$'] = np.where((s60 == 1) & (mv5 <= -2), 1, np.where((s60 == -1) & (mv5 >= 2), -1, 0)).astype(np.int64)
    h1 = A.M.c.resample('1h').last().ewm(span=50, adjust=False).mean().shift(1).reindex(A.M.index, method='ffill')
    S['h1_ema50_trend'] = sg(cs - h1)
    return S

@njit(cache=True)
def race(o, h, l, sig, win, step, q, E0, btp, sp, maxbars):
    n = len(o); ks = np.empty(n // step + 10, np.int64); rs = np.empty(n // step + 10, np.int64); m = 0; nxt = 0
    for k in range(n - 1):
        if k < nxt or sig[k] == 0 or not win[k]: continue
        e = o[k + 1]; d = sig[k]; need = btp / q + e * sp; ruin = E0 / q - e * sp
        res = -1
        for j in range(k + 1, min(n, k + 1 + maxbars)):
            adv = (e - l[j]) if d == 1 else (h[j] - e)
            fav = (h[j] - e) if d == 1 else (e - l[j])
            if adv >= ruin: res = 0; break
            if fav >= need: res = 1; break
        ks[m] = k; rs[m] = res; m += 1; nxt = k + step
    return ks[:m], rs[:m]

if __name__ == '__main__':
    S = signals()
    di = np.searchsorted(A.D0, np.arange(len(c)), side='right') - 1
    yr = np.where(di >= 0, A.yrs[np.clip(di, 0, None)], 0); dc = np.where(di >= 0, A.dec[np.clip(di, 0, None)], False)
    rows = []
    print('YON YARISI (stopsuz sepet): sinyalden sonra fiyat once hedefe mi (+20 $ + spread) gider, once 200 $ hesabi bitiren ters harekete mi?', flush=True)
    print('8 x 0.03 (24 ons): hedef ~1.2 $, batma ~8 $ -> basabas %90.9 | 4 x 0.03 (12 ons): hedef ~2.0 $, batma ~16 $ -> basabas %90.9; 15 dk arayla ornek', flush=True)
    for name, sig in S.items():
        r = dict(yon=name, aktif=(sig != 0).mean())
        for q, tag in ((24.0, '8'), (12.0, '4')):
            ks, rs = race(o, h, l, sig, T.win, 15, q, 200.0, 20.0, 0.0001, 4320)
            a = (yr[ks] <= 2024) & (rs >= 0); b = (yr[ks] >= 2025) & ~dc[ks] & (rs >= 0)
            r[f'k{tag}_a'] = rs[a].mean(); r[f'k{tag}_b'] = rs[b].mean(); r[f'n{tag}'] = int(a.sum() + b.sum())
        rows.append(r)
        print(f'{name:>22} | aktif %{100 * r["aktif"]:3.0f} | 8 islem: 22-24 %{100 * r["k8_a"]:5.2f}  25-26 %{100 * r["k8_b"]:5.2f} | 4 islem: 22-24 %{100 * r["k4_a"]:5.2f}  25-26 %{100 * r["k4_b"]:5.2f} | ornek {r["n8"]}', flush=True)
    df = pd.DataFrame(rows)
    rnd = df[df.yon == 'rastgele'].iloc[0]
    df['fark_a'] = df.k8_a - rnd.k8_a; df['fark_b'] = df.k8_b - rnd.k8_b
    print('\nrastgeleye gore fark (8 islem), 22-24 en iyi 10:')
    print(df.sort_values('fark_a', ascending=False).head(10)[['yon', 'aktif', 'k8_a', 'k8_b', 'fark_a', 'fark_b']].to_string(index=False))
