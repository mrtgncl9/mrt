"""Surum 26 (Altin 10 Islem) BTCUSDT'de: kullanici 12 Aralik 2026 cumartesi (altin kapali) botu BTCUSDTm M1'e takti.
Ayni kurallar (altin_10.py): islem +T / -R $, stop fiyatin %0.20'si, ilk islem sinyal ya da 3 saat sonra H1 trend,
sonrakiler hemen H1 trend; gun 05:00-20:45 UTC, +200 / -200 $ ya da islem siniri. Spread %0.0136 (6.40 $ / 47 000 $).
Gunler: hafta ici (altin testiyle ayni) ve hafta sonu dahil. Veri: BTC1M = BTCUSDT 1 dk pkl (2022-01 .. 2026-12-10)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10 as Z

def set_days(weekend):
    days = [d for d in pd.date_range('2022-02-01', '2026-12-10', freq='D') if weekend or d.dayofweek < 5]
    A.days = days
    A.D0 = np.array([np.searchsorted(A.t1, (d + pd.Timedelta(hours=5)).value) for d in days])
    A.D1 = np.array([np.searchsorted(A.t1, (d + pd.Timedelta(hours=20, minutes=45)).value) for d in days])
    A.yrs = np.array([d.year for d in days]); A.dec = np.array([d >= pd.Timestamp('2026-12-01') for d in days])

if __name__ == '__main__':
    SP = 0.000136
    Z.MINQ = 0.01                                   # BTC en kucuk lot 0.01 BTC
    for wk in (True, False):
        set_days(wk); print('hafta sonu dahil' if wk else 'hafta ici', len(A.days), 'gun', flush=True)
        for T, cap in ((20.0, 10), (40.0, 10), (20.0, 20)):
            for mode in ('hemen', 'rastgele_h'):
                Z.show(Z.run(T, 1, 0.002, SP, mode, cap))
        sat = np.array([d.dayofweek >= 5 for d in A.days])
        if wk:
            rng = np.random.default_rng(1)
            g = np.array([x[0] if (x := Z.day(di, 20.0, 20.0, 0.002, SP, 'hemen', 10, rng=rng)) else np.nan for di in range(len(A.days))])
            print(f"  kar 20 / risk 20, en fazla 10: hafta sonu gunleri ortalama {np.nanmean(g[sat]):+.1f} $, hafta ici {np.nanmean(g[~sat]):+.1f} $; "
                  f"+200 gun %{100 * np.nanmean(g >= 199):.1f}", flush=True)
