"""14 Aralik 2026: kullanici ekran goruntusu - surum 43 AL sepeti 3687.7'de (8 $'lik yukselisin tepesinde) acildi, -60 $ gunluk
siniri 3684'te kapatti, sonra altin 3700'e cikti. Surum 44 (stopsuz) icin: tepeden almamak, geri cekilmede trend yonunde
girmek hesabin sifirlanmasini azaltir mi? altin_stopsuz.py ile ayni test (8 x 0.03 lot ayni anda, +20 $ sepet, stop yok).
  python3 -I altin_stopsuz_geri.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ['x', 'kutuphane']
import numpy as np, pandas as pd
import altin_stopsuz as T
import altin_m1_yon as Mx
A = T.A
S = Mx.signals()
c_s = A.M.c; h_s = A.M.h; l_s = A.M.l
def sg(x): return np.sign(np.nan_to_num(np.asarray(x, float))).astype(np.int64)
son = {k: S[f'son{k}'] for k in (5, 15, 30, 60)}
V = {}
V['uyum4 (surum 44)'] = S['uyum4']
V['trend_geri (EMA100 + 3dk geri)'] = S['trend_geri']
tr2 = np.where(son[30] == son[60], son[60], 0)
for m in (3, 5):
    mm = sg(c_s - c_s.shift(m))
    V[f'30+60 dk ayni, son {m} dk geri'] = np.where((tr2 != 0) & (mm == -tr2), tr2, 0).astype(np.int64)
for X in (1.0, 2.0, 3.0):
    hi = h_s.rolling(15).max().values; lo = l_s.rolling(15).min().values; cc = c_s.values
    up = (son[60] == 1) & (son[30] == 1) & (cc <= hi - X); dn = (son[60] == -1) & (son[30] == -1) & (cc >= lo + X)
    V[f'30+60 dk ayni, 15 dk tepeden/dipten {X:.0f} $ geri'] = np.where(up, 1, np.where(dn, -1, 0)).astype(np.int64)
e20 = c_s.ewm(span=20, adjust=False).mean().values
for X in (1.5, 3.0):
    ext = np.abs(c_s.values - e20) <= X
    V[f'uyum4, EMA20den en fazla {X} $ uzak'] = np.where(ext, S['uyum4'], 0).astype(np.int64)
V['rastgele'] = S['rastgele']
for name, sig in V.items():
    act = (sig != 0).mean()
    for carry in (1, 0):
        s, _ = T.analyse(sig, carry)
        print(f'{name:>44} {"tut" if carry else "23:45 kapat"} | aktif %{100*act:3.0f} | sepet/gun {s["sepet_gun"]:4.1f} kazanan %{100*s["kazanan"]:5.1f} | '
              f'acik zarar %99 {s["mae99"]:+6.0f} en kotu {s["mae_min"]:+7.0f} | 200$ biten {s["bitti_200_a"]}/{s["pencere_a"]}+{s["bitti_200_b"]}/{s["pencere_b"]} '
              f'| 500$ {s["bitti_500_a"]}+{s["bitti_500_b"]} | 1000$ {s["bitti_1000_a"]}+{s["bitti_1000_b"]} {s["gun_1000_a"]:+6.2f}/{s["gun_1000_b"]:+6.2f} $/gun | Ara 200$->{s["aralik_200"]:.0f}', flush=True)
