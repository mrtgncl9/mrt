"""'Gecerli bot': surum 7 kurallari, 200 $ GERCEK hesap (para eklenmez/cekilmez, bilesik buyume).
Risk %r, min lot (0.01) riski cap'i asarsa islem atlanir, gunluk zarar siniri (gun basi bakiyenin %dl'i; 0 = yok).
Baslangic tarihleri 2022..2026; son bakiye, en buyuk dusus, en dusuk bakiye. Maliyet %0.0136."""
import os, sys, io, contextlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import combo2 as K
d = pd.concat([K.legA(0.000136, False, 0), K.legB(0.000136)]).sort_values('t').reset_index(drop=True)
def acct(start, bal0=200.0, risk=0.01, cap=0.08, dl=0.0):
    x = d[d.t >= start]; bal = bal0; peak = bal0; mdd = 0; low = bal0; day = None; dstart = bal0; n = sk = 0
    for t, u, rk in zip(x.t.values, x.usd.values, x.risk.values):
        dd_ = pd.Timestamp(t).normalize()
        if dd_ != day: day = dd_; dstart = bal
        if dl > 0 and bal < dstart * (1 - dl): sk += 1; continue
        units = np.floor(bal * risk / rk) if rk > 0 else 0
        if units < 1:
            if rk / bal > cap: sk += 1; continue
            units = 1
        bal += u * units; n += 1; peak = max(peak, bal); mdd = max(mdd, 1 - bal / peak); low = min(low, bal)
        if bal <= 0: return 0.0, 1.0, 0.0, n
    return bal, mdd, low, n
starts = ['2022-02-01', '2023-01-01', '2024-01-01', '2025-01-01', '2025-09-01', '2026-01-01', '2026-06-01']
print('baslangic ->  ' + '  '.join(s[:7] for s in starts))
for risk, cap, dl in [(0.01, 0.08, 0), (0.01, 0.05, 0), (0.01, 0.04, 0), (0.01, 0.08, 0.10), (0.01, 0.05, 0.10), (0.02, 0.08, 0), (0.005, 0.08, 0)]:
    rs = [acct(s, 200.0, risk, cap, dl) for s in starts]
    print(f'risk %{risk*100:.1f} cap %{cap*100:.0f} gunluk sinir %{dl*100:.0f}: ' +
          '  '.join(f'{b:5.0f}$/DD%{m*100:.0f}' for b, m, lo, n in rs))

print('\ncap komsulari (risk %1, gunluk sinir yok):')
for cap in [0.03, 0.035, 0.04, 0.045, 0.05]:
    rs = [acct(s, 200.0, 0.01, cap, 0) for s in starts]
    print(f'cap %{cap*100:.1f}: ' + '  '.join(f'{b:5.0f}$/DD%{m*100:.0f}' for b, m, lo, n in rs) + f'   islem {rs[0][3]}')
print('\n124.82 $ ile (cap %4):  ' + '  '.join(f'{b:5.0f}$/DD%{m*100:.0f}' for b, m, lo, n in [acct(s, 124.82, 0.01, 0.04, 0) for s in starts]))
