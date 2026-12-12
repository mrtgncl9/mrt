"""Istek (12 Aralik 2026): "BTC'de de gunluk sinirsiz islem acsin". Surum 29'da BTC grafigi de en fazla 9 pozisyon
(9 kolun hepsi; surum 18'in kurallarinda gunluk islem siniri yok, sinir ayni anda acik pozisyon). 200 $ ve 140 $
TEK hesap, 57 ay basi baslangic (coklu_hesap.py ile ayni, IYIMSER). BTC spread %0.0136, ETH %0.03 / %0.05."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coklu_hesap import trades, combo, report, acct

if __name__ == '__main__':
    T2 = {s: trades(s, 2) for s in ('BTCUSDT', 'ETHUSDT')}; T9 = {s: trades(s, 9) for s in ('BTCUSDT', 'ETHUSDT')}
    for ec in (0.0003, 0.0005):
        c = {'BTCUSDT': 0.000136, 'ETHUSDT': ec}
        print(f'\n=== ETH spread %{ec * 100:.2f} ===')
        for name, T, n in (('surum 29: BTC 470/2 + ETH 150/9', {'BTCUSDT': T2['BTCUSDT'], 'ETHUSDT': T9['ETHUSDT']}, {'BTCUSDT': 470, 'ETHUSDT': 150}),
                           ('BTC 470/9 + ETH 150/9', T9, {'BTCUSDT': 470, 'ETHUSDT': 150}),
                           ('sadece BTC 470/9', T9, {'BTCUSDT': 470})):
            x = combo(T, n, c); report(name, x)
            fin, dead = acct(x, 140.0)
            print(f'    140 $ ile: biten {dead}/57, son medyan {np.median(fin):.0f} $, 140 alti {(fin < 140).sum()}/57', flush=True)
