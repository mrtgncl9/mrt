"""'Bekliyor bos bos': surum 12'ye testi gecen ve daha sik islem acan ek kurallar.
A: surum 12 trend (degismez). B: hizli hareket K=3 (surum 12) ya da K=2.5.
C (yeni aday): M15 Bollinger(50, k) kirilimi, kapanmis H1 EMA50 yonunde; stop 1.5 x ATR; kapanis orta banda donunce cik.
0.01 lot $, donemler, yillar, gunde islem, maliyet stresi, 200 $ gercek hesap simulasyonu (%1 risk, cap %8)."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo2 as K
import mtfsearch as S
C = K.C; o, h, l, c, A, idx = C.o, C.h, C.l, C.c, C.A, C.idx; run = C.run; HB = C.HOLD * 15 / 1440
def legB_k(cost, k):
    pc = np.roll(c, 1); pc[0] = c[0]; r = np.log(c / pc); sd = pd.Series(r).rolling(30 * 96).std().values
    sig = np.nan_to_num(np.where(r > k * sd, 1, np.where(r < -k * sd, -1, 0))).astype(np.int64); sig[:31 * 96] = 0
    t = run(o, h, l, c, sig, C.Z, np.nan_to_num(2 * A), 0.0, A, 0.0, 4, cost, HB); e = t[:, 0].astype(int)
    return pd.DataFrame({'t': idx[e], 'usd': t[:, 3] * 2 * A[e - 1] * 0.01, 'risk': 2 * A[e - 1] * 0.01, 'leg': 'B'})
def legC(cost, n=50, k=2.5, ksl=1.5):
    m = pd.Series(c).rolling(n).mean().values; s = pd.Series(c).rolling(n).std(ddof=0).values
    base = np.where(c > m + k * s, 1, np.where(c < m - k * s, -1, 0))
    sig = np.nan_to_num(S.filt(base, C.T['h1ema'])).astype(np.int64)
    ex = (np.where(c < m, 1, 0) + np.where(c > m, -1, 0)).astype(np.int64)
    t = run(o, h, l, c, sig, ex, np.nan_to_num(ksl * A), 0.0, A, 0.0, 0, cost, HB); e = t[:, 0].astype(int)
    return pd.DataFrame({'t': idx[e], 'usd': t[:, 3] * ksl * A[e - 1] * 0.01, 'risk': ksl * A[e - 1] * 0.01, 'leg': 'C'})
def show(name, d):
    yrs = ' '.join(f'{d[(d.t >= f"{y}-01-01") & (d.t < f"{y+1}-01-01")].usd.sum():+5.0f}' for y in range(2022, 2027))
    print(f'  {name:30s} gunde {len(d)/1795:4.1f} | ' + ' | '.join(C.line(d, s, e) for _, s, e in C.P) + f' | yillar {yrs}')
for cost in [0.000136, 0.0003]:
    print(f'\nmaliyet %{cost*100:.4f} (0.01 lot $)')
    a = K.legA(cost, False, 0); b3 = K.legB(cost); b25 = legB_k(cost, 2.5)
    for k in [2.0, 2.5, 3.0]: show(f'C bollinger k={k}', legC(cost, 50, k))
    show('B hizli K=2.5', b25)
    show('SURUM 12 = A + B(K3)', pd.concat([a, b3]))
    show('A + B(K3) + C(k2.5)', pd.concat([a, b3, legC(cost, 50, 2.5)]))
    show('A + B(K2.5) + C(k2.5)', pd.concat([a, b25, legC(cost, 50, 2.5)]))
    show('A + B(K3) + C(k2.0)', pd.concat([a, b3, legC(cost, 50, 2.0)]))
import gecerli as G
print('\n200 $ GERCEK HESAP (%1 risk, cap %8, maliyet %0.0136): son bakiye / en buyuk dusus')
starts = G.starts; print('  ' + ' ' * 24 + '  '.join(s[:7] for s in starts))
a = K.legA(0.000136, False, 0); b3 = K.legB(0.000136)
for name, d in [('surum 12 (A+B)', pd.concat([a, b3])), ('A+B+C(k2.5)', pd.concat([a, b3, legC(0.000136, 50, 2.5)])),
                ('A+B+C(k2.0)', pd.concat([a, b3, legC(0.000136, 50, 2.0)])), ('A+B(K2.5)+C(k2.5)', pd.concat([a, legB_k(0.000136, 2.5), legC(0.000136, 50, 2.5)]))]:
    G.d = d.sort_values('t').reset_index(drop=True)
    print(f'  {name:22s}  ' + '  '.join(f'{b:5.0f}$/%{m*100:.0f}' for b, m, lo, n in [G.acct(s, 200.0, 0.01, 0.08, 0) for s in starts]))

print('\nC k=3.0 ile birlesim:')
for cost in [0.000136, 0.0003]:
    a = K.legA(cost, False, 0); b3 = K.legB(cost)
    show(f'A + B(K3) + C(k3.0) %{cost*100:.4f}', pd.concat([a, b3, legC(cost, 50, 3.0)]))
a = K.legA(0.000136, False, 0); b3 = K.legB(0.000136)
for name, d in [('A+B+C(k3.0) cap%8', pd.concat([a, b3, legC(0.000136, 50, 3.0)]))]:
    G.d = d.sort_values('t').reset_index(drop=True)
    for cap in [0.08, 0.05]:
        print(f'  {name:18s} cap%{cap*100:.0f}  ' + '  '.join(f'{b:5.0f}$/%{m*100:.0f}' for b, m, lo, n in [G.acct(s, 200.0, 0.01, cap, 0) for s in starts]))
# C komsulari (n, ksl) k=3
print('\nC k=3 komsulari (maliyet %0.0136):')
for n in [30, 50, 80]:
    for ksl in [1.0, 1.5, 2.5]:
        show(f'C n={n} k=3 stop {ksl}', legC(0.000136, n, 3.0, ksl))
