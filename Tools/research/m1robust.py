"""En iyi M1 adaylarinin dayaniklilik testi."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1search as M
from engine import run, stats
o, h, l, c, idx, A, TR = M.o, M.h, M.l, M.c, M.idx, M.A, M.TR
P = M.P

def donch(N, ksl, trail, trend='h1bb', sp=0.0001):
    hh = np.roll(M.roll_max(h, N), 1); ll = np.roll(M.roll_min(l, N), 1)
    base = np.where(c > hh, 1, np.where(c < ll, -1, 0))
    sig = np.nan_to_num(M.filt(base, trend)).astype(np.int64)
    return run(o, h, l, c, sig, np.zeros(len(c), np.int64), ksl * A, trail, A, 0.0, 0, sp, M.HOLD_BAR)

def emax(f_, s_, ksl, trend='h1bb', sp=0.0001):
    ef, es = M.ema(c, f_), M.ema(c, s_)
    up = (ef > es) & (np.roll(ef, 1) <= np.roll(es, 1)); dn = (ef < es) & (np.roll(ef, 1) >= np.roll(es, 1))
    base = np.where(up, 1, np.where(dn, -1, 0)); exm = (np.where(dn, 1, 0) + np.where(up, -1, 0)).astype(np.int64)
    sig = np.nan_to_num(M.filt(base, trend)).astype(np.int64)
    return run(o, h, l, c, sig, exm, ksl * A, 0.0, A, 0.0, 0, sp, M.HOLD_BAR)

def pfs(tr): return '/'.join('%.2f' % stats(tr, idx, a, b)['pf'] for _, a, b in P)

print('DONCHIAN (h1bb) komsu ayarlar, spread %0.01  [PF egitim/dogrulama/sinav]')
for N in [20, 30, 45, 60]:
    print('  N=%d ' % N + '  '.join('k%.0f/t%.0f:%s' % (k, t, pfs(donch(N, k, t))) for k, t in [(3, 3), (4, 4), (5, 5), (4, 6), (6, 6)]))
print('\nEMA KESISIM (h1bb) komsu ayarlar, spread %0.01')
for f_, s_ in [(10, 30), (15, 40), (20, 50), (30, 80)]:
    print('  %d/%d ' % (f_, s_) + '  '.join('k%.0f:%s' % (k, pfs(emax(f_, s_, k))) for k in [1.5, 2, 3, 4]))
print('\nSPREAD DUYARLILIGI (tum donem PF, gunluk islem)')
for sp in [0.00005, 0.0001, 0.00013, 0.00015, 0.0002]:
    a = donch(30, 4, 4, sp=sp); b = emax(20, 50, 2, sp=sp)
    sa = stats(a, idx, '2022-01-01', '2027-01-01'); sb = stats(b, idx, '2022-01-01', '2027-01-01')
    print('  spread %%%.3f: donchian PF %.2f (%d islem)  |  ema PF %.2f (%d islem)' % (sp * 100, sa['pf'], sa['n'], sb['pf'], sb['n']))
print('\nYILLIK (spread %0.01)')
a = donch(30, 4, 4); b = emax(20, 50, 2)
for y in range(2022, 2027):
    sa = stats(a, idx, f'{y}-01-01', f'{y+1}-01-01'); sb = stats(b, idx, f'{y}-01-01', f'{y+1}-01-01')
    print('  %d donchian PF %.2f totR %6.1f ddR %5.1f n %d | ema PF %.2f totR %6.1f ddR %5.1f n %d' %
          (y, sa['pf'], sa['totR'], sa['ddR'], sa['n'], sb['pf'], sb['totR'], sb['ddR'], sb['n']))
print('\nTrend filtresi olmadan (spread %0.01):', 'donchian', pfs(donch(30, 4, 4, 'none')), ' ema', pfs(emax(20, 50, 2, 'none')))
