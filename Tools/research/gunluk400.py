"""Istek: 200 $ ile 1 gunde en az +400 $. Her gun ayri deneme (sabah 200 $), varlik 600 $'a ulasinca hepsi kapanir.
Surum 7 islemleri ve ayni siklikta RASTGELE girisler; 2022-01 .. 2026-11 tum gunler. Mum ici stop out dahil."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gunluk500 as G
C = G.C; real = G.T_ALL; ST, EN = '2022-01-01', '2026-12-01'
print('Teori (adil oyun, maliyetsiz): 200 $ -> 600 $ olma sansi en fazla 200/600 = %33; olmazsa genelde 200 $ gider.')
print(f'{"lot":>5} | {"+400 $ olan gun":>15} | {"200 $ giden gun":>14} | arada kalan | rastgele giris: +400 / 200 giden')
for L in [0.20, 0.40, 0.80, 1.50, 3.00]:
    r = G.sim(L, ST, EN, 400.0, 400.0)
    rb = []; rw = []
    for seed in range(4):
        rng = np.random.default_rng(seed); n = len(C.c)
        def rs(sig):
            p = (sig != 0).mean(); return np.where(rng.random(n) < p, rng.choice([-1, 1], n), 0).astype(np.int64)
        G.T_ALL = sorted(G.trades(rs(C.SIG_A), 3.0, 6.0, 0) + G.trades(rs(C.SIG_B), 2.0, 0.0, 4))
        q = G.sim(L, ST, EN, 400.0, 400.0); rb.append(q['big'] / q['days']); rw.append(q['blown'] / q['days'])
    G.T_ALL = real
    w, b = r['big'] / r['days'], r['blown'] / r['days']
    print(f'{L:5.2f} | {100*w:14.1f}% | {100*b:13.1f}% | {100*(1-w-b):10.0f}% | %{100*np.mean(rb):.1f} / %{100*np.mean(rw):.1f}')
