"""Istek (12 Aralik 2026): "Kazanacak sekilde" (gunde 1000+ islem acan BTC botu kazansin).
Basa bas icin gereken dogru yon orani ve dakika verisinde filtreli kurallar: onceki 1 dk mumu buyukse (|getiri| >= son
1 gunun q yuzdeligi) ayni yone (devam) ya da ters yone gir, h dakika tut (ust uste binen pozisyonlar serbest).
SECIM (onceden): 2022-2024 islem basi net getirisi en yuksek; 2025-2026 ve 1-10 Aralik test. Spread %0.0136."""
import os
import numpy as np, pandas as pd
M = pd.read_pickle(os.environ['BTC1M'])
o, c = M.o.values, M.c.values
SP = 0.000136; PX = 47000.0
r1 = (c - o) / o
print(f"1 dk mum ortalama |hareket| %{100 * np.abs(r1).mean():.4f}; spread %{100 * SP:.4f} -> basa bas icin dogru yon ~%{50 + 50 * SP / np.abs(r1).mean():.1f}")
day = (M.index - pd.Timedelta(hours=5)).normalize(); nd = day.nunique()
yrs = day.year.values; A = yrs <= 2024; B = (yrs >= 2025) & (day < pd.Timestamp('2026-12-01')); C = day >= pd.Timestamp('2026-12-01')
prev = np.r_[0.0, r1[:-1]]
thr = pd.Series(np.abs(prev)).rolling(1440, min_periods=500).quantile  # yuzdelik esigi (gecmis 1 gun)
rows = []
for q in (0.0, 0.5, 0.8, 0.9, 0.95, 0.99):
    t = thr(q).values if q > 0 else np.zeros(len(prev))
    big = (np.abs(prev) >= t) & (prev != 0)
    for h in (1, 5, 15, 60):
        fut = np.r_[(c[h - 1:] - o[:len(o) - h + 1]) / o[:len(o) - h + 1], np.zeros(h - 1)]   # o[t] -> c[t+h-1]
        for mode, sgn in (('devam', 1), ('ters', -1)):
            pos = sgn * np.sign(prev) * big
            net = pos * fut - np.abs(pos) * SP
            m = pos != 0
            def st(mask):
                k = m & mask; n = k.sum()
                return (net[k].mean() * 1e4 if n else np.nan), n / max(1, pd.Index(day[mask]).nunique())
            a, na = st(A); b, nb = st(B); cc = 0.01 * PX * net[m & C].sum()
            rows.append(dict(q=q, h=h, yon=mode, bp_a=a, islem_a=na, bp_b=b, islem_b=nb, gun_b=0.01 * PX * b / 1e4 * nb, dec=cc,
                             dogru=100 * (pos[m] * fut[m] > 0).mean()))
            x = rows[-1]
            print(f"q {q:.2f} tut {h:2d} dk {mode:5s} | gunde {na:6.0f} islem | islem basi net 22-24 {a:+.2f} bp, 25-26 {b:+.2f} bp | "
                  f"dogru %{x['dogru']:.1f} | 0.01 lot ortalama gun 25-26 {x['gun_b']:+7.1f} $ | 1-10 Ara {cc:+7.0f} $", flush=True)
df = pd.DataFrame(rows); df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'btc_1000_kazan.csv'), index=False)
b = df.sort_values('bp_a', ascending=False).iloc[0]
print('SECILEN (2022-24 islem basi en iyi):', dict(b))
print('gunde 1000+ islem acanlar icinde en iyi:', dict(df[df.islem_a >= 1000].sort_values('bp_a', ascending=False).iloc[0]))
