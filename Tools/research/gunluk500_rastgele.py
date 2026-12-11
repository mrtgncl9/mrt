"""Kontrol: ayni 'her sabah 200 $' duzeni, ayni siklikta RASTGELE girislerle (ayni stop/cikis kurallari). 2025-09..2026-11."""
import os, sys, io, contextlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import gunluk500 as G
C = G.C; real = G.T_ALL
for L in [0.40, 0.80]:
    nets = []
    for seed in range(8):
        rng = np.random.default_rng(seed); n = len(C.c)
        def rs(sig):
            p = (sig != 0).mean(); return np.where(rng.random(n) < p, rng.choice([-1, 1], n), 0).astype(np.int64)
        G.T_ALL = sorted(G.trades(rs(C.SIG_A), 3.0, 6.0, 0) + G.trades(rs(C.SIG_B), 2.0, 0.0, 4))
        nets.append(G.sim(L, '2025-09-01', '2026-12-01')['net'])
    G.T_ALL = real
    print(f'lot {L:.2f}: rastgele NET ort {np.mean(nets):+.0f}$ (en iyi {max(nets):+.0f}, en kotu {min(nets):+.0f})  <->  surum 7 {G.sim(L, "2025-09-01", "2026-12-01")["net"]:+.0f}$')
