"""tahmin.py devami: AYARLAR 2024 dogrulamasina gore KILITLENDI: H=12 (1 saat), 200 agac, q=0.20 (ust/alt %20).
TEST (hic gorulmemis): 2025 -> 2022-2024 ile egitilmis model; 2026 -> 2022-2025 ile egitilmis model.
Esikler (q dilimleri) her modelin kendi egitim tahminlerinden. Komsu ayarlar da gosterilir (secim degil, saglamlik)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tahmin as T

def walk(X, y, idx, o, H, rounds, q, cost, folds):
    sig = np.zeros(len(o), dtype=np.int64); thr = {}
    for tr_end, a, b in folds:
        gap = pd.Timestamp(tr_end) - pd.Timedelta(minutes=5 * (H + 2))
        trm = (idx >= '2022-01-03') & (idx < gap)
        mdl = T.fit(X, y, trm, rounds)
        p = mdl.predict(X.values)
        hi, lo = np.quantile(p[trm], 1 - q), np.quantile(p[trm], q)
        m = (idx >= a) & (idx < b)
        sig[m] = np.where(p[m] >= hi, 1, np.where(p[m] <= lo, -1, 0))
        thr[a] = (hi, lo, mdl)
    return sig, thr

FOLDS = [('2025-01-01', '2025-01-01', '2026-01-01'), ('2026-01-01', '2026-01-01', '2026-12-01')]

if __name__ == '__main__':
    m5 = T.load_m5(); X, vol = T.features(m5); o = m5.o.values; idx = m5.index
    print('KILITLI AYAR: H=12, 200 agac, q=0.20. TEST 2025-01..2026-11 (0.01 lot $, BTC 47 000 $ olcekli)')
    rows = []
    for H, rounds, q in [(12, 200, 0.20), (12, 200, 0.10), (12, 200, 0.30), (12, 500, 0.20), (24, 200, 0.20), (6, 200, 0.20)]:
        y = T.target(o, vol, H)
        sig, thr = walk(X, y, idx, o, H, rounds, q, T.COST, FOLDS)
        for cost in [T.COST, 0.0003]:
            trd = T.sim(o, sig, H, cost, T.SWAP_BAR)
            e25 = T.evaluate(trd, idx, '2025-01-01', '2026-01-01'); e26 = T.evaluate(trd, idx, '2026-01-01', '2026-12-01')
            rows.append(dict(H=H, rounds=rounds, q=q, cost=cost, tpd25=e25['tpd'], usd25=e25['usd001'], win25=e25['win'],
                             pf25=e25['pf'], tpd26=e26['tpd'], usd26=e26['usd001'], win26=e26['win'], pf26=e26['pf']))
            if (H, rounds, q) == (12, 200, 0.20):
                t = idx[trd[:, 0].astype(int)]
                s = pd.Series(trd[:, 3] * 47000 * 0.01, index=t)
                s = s[(s.index >= '2025-01-01')]
                mo = s.resample('MS').sum()
                print(f'\n  aylik (sp %{cost*100:.4f}):', ' '.join(f'{d:%y-%m}:{v:+.0f}' for d, v in mo.items()))
                print(f'  artida ay: {(mo > 0).sum()}/{len(mo)}')
                dy = s.resample('D').sum()
                print(f'  gunluk: artida gun %{100*(dy>0).mean():.0f}, ort {dy.mean():+.2f} $, std {dy.std():.2f} $, en kotu {dy.min():+.0f} $')
                if cost == T.COST:
                    np.save('/tmp/claude-0/s/906187380471/scratchpad/tahmin_trd.npy', trd)
    pd.set_option('display.width', 200)
    print(pd.DataFrame(rows).to_string())
