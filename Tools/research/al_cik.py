"""Soru (13 Aralik 2026, ekran: surum 35 SELL 0.02 @ 47 799, SL 48 034, TP 47 545): "bu kadar kisa mesafe yuksek lot girip
al cik yapsa ne olacakti?" Yuksek sabit lot, kisa TP / stop (fiyat $), H1 trend yonunde ve rastgele yonde, durmadan
tekrar; gun +300 $ ya da -200 $ (kasa) olunca durur. Gun TR 08:00 - 23:45. Spread %0.0136 (47 800 $'da ~6.5 $ / 1 lot).
BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import btc_10
from altin_kisa import walk2

SP = 0.000136


def day(di, lot, tp_usd, sl_usd, mode, rng, cap=200.0, target=300.0):
    j, jend = A.D0[di], A.D1[di]
    if jend - j < 60: return None
    g = 0.0; n = 0; w = 0
    while j < jend - 1 and -cap < g < target:
        if mode == 'trend':
            kk = max(0, np.searchsorted(A.i15, A.t1[j], 'right') - 1); pos = int(A.tr15[kk]) or 1
        else: pos = 1 if rng.random() < 0.5 else -1
        ep = A.o1[j]; sp = ep * SP
        # alis ask'tan, cikis bid'den: TP/stop fiyat mesafesi giris fiyatindan, spread her islemde bir kez
        xp, res, kx = walk2(A.o1, A.h1, A.l1, j, jend, pos, ep - pos * sl_usd, ep + pos * (tp_usd + sp))
        pnl = lot * (pos * (xp - ep) - sp)
        g += pnl; n += 1; w += pnl > 0; j = kx + 1
    return max(g, -cap), n, w


if __name__ == '__main__':
    btc_10.set_days(True)
    rng = np.random.default_rng(3)
    print(f'{"lot":>4} {"TP $":>5} {"stop $":>6} {"yon":>9} | islem/gun | kazanan islem % | ort gun 2022-24 / 2025-26 | -200 gun % | +300 gun %')
    for lot in (0.5, 1.0):
        for tp, sl in ((20.0, 20.0), (20.0, 50.0), (50.0, 50.0)):
            for mode in ('trend', 'rastgele'):
                R = np.array([(di, *x) for di in range(len(A.days)) if not A.dec[di] and (x := day(di, lot, tp, sl, mode, rng)) is not None])
                di = R[:, 0].astype(int); g = R[:, 1]; n = R[:, 2]; w = R[:, 3]; a = A.yrs[di] <= 2024
                print(f'{lot:4.1f} {tp:5.0f} {sl:6.0f} {mode:>9} | {n.mean():9.1f} | %{100 * w.sum() / n.sum():5.1f} | {g[a].mean():+7.1f} / {g[~a].mean():+7.1f} $ | '
                      f'%{100 * (g <= -199).mean():4.1f} | %{100 * (g >= 299).mean():4.1f}', flush=True)
