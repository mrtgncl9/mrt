"""Surum 21, gunluk 200 $ tablosu: BTC + ETH (OTO oran 470 : 235 $), grafik basina 9 kol (yeterli sermaye, limit yok),
buyukluk carpani k ile. Kapanan islemlerin gunluk toplami (mum ici dalgalanma dahil degil). ETH spread %0.03 varsayim."""
import numpy as np, pandas as pd
import coklu_hesap as C
T = {s: C.trades(s, 9) for s in ('BTCUSDT', 'ETHUSDT')}
days = pd.date_range('2022-03-01', '2026-11-30', freq='D')
for k in (1, 10, 20, 40, 60):
    x = C.combo(T, {'BTCUSDT': 470 * k, 'ETHUSDT': 235 * k}, {'BTCUSDT': 0.000136, 'ETHUSDT': 0.0003})
    dl = x[x.index < C.END].resample('D').sum().reindex(days, fill_value=0.0)
    eq = dl.cumsum(); dd = (eq.cummax() - eq).max()
    print(f'k={k:2d}: BTC {0.01 * k:.2f} lot + ETH {235 * k:6.0f} $ | +200 gun %{100 * (dl >= 200).mean():4.1f} | -200 gun %{100 * (dl <= -200).mean():4.1f} '
          f'| ort gun {dl.mean():+7.1f} $ | en kotu gun {dl.min():7.0f} $ | en buyuk dusus {dd:7.0f} $')
