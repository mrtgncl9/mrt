"""Istek (12 Aralik 2026): "Daha cok islem olmalı, boyle ne kazanacagiz gunluk".
Testte kazanan tek kural seti surum 18 (rejim + 9 kol). Islem sayisini artirmanin yollari, 200 $ TEK hesapta
(coklu_hesap.py ile ayni yaklasim: kapanan islemlerle bakiye, IYIMSER), surum 21 ayarlariyla yapilabilir:
grafik basina en fazla pozisyon (InpMaxOpen) ve pozisyon $ (InpNotionalUSD), ek semboller (surum 21 testinde
2022-2024 arti olan ETH, BNB, TRX). Spread: BTC %0.0136, digerleri %0.03 (ayrica %0.05; Exness'te bilinmiyor).
SECIM (onceden): 57 baslangictan en fazla 3'u biten ayarlar icinde gunde en cok islem acan."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coklu_hesap import trades, combo, report

if __name__ == '__main__':
    S = ('BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'TRXUSDT')
    T2 = {s: trades(s, 2) for s in S}; T9 = {s: trades(s, 9) for s in S}
    for alt in (0.0003, 0.0005):
        c = {'BTCUSDT': 0.000136, 'ETHUSDT': alt, 'BNBUSDT': alt, 'TRXUSDT': alt}
        print(f'\n=== ETH / BNB / TRX spread %{alt * 100:.2f} ===')
        def R(name, parts):
            x = combo({s: (T9 if mo == 9 else T2)[s] for s, (n, mo) in parts.items()}, {s: n for s, (n, mo) in parts.items()}, c)
            report(name, x)
        R('BTC 470/2 (surum 18)', {'BTCUSDT': (470, 2)})
        R('BTC 470/9', {'BTCUSDT': (470, 9)})
        R('BTC 470/2 + ETH 235/2 (surum 21)', {'BTCUSDT': (470, 2), 'ETHUSDT': (235, 2)})
        R('BTC 470/2 + ETH 235/9', {'BTCUSDT': (470, 2), 'ETHUSDT': (235, 9)})
        R('BTC 470/2 + ETH 150/9', {'BTCUSDT': (470, 2), 'ETHUSDT': (150, 9)})
        R('BTC 470/2 + ETH 150/9 + BNB 150/9', {'BTCUSDT': (470, 2), 'ETHUSDT': (150, 9), 'BNBUSDT': (150, 9)})
        R('BTC 470/2 + ETH/BNB/TRX 150/9', {'BTCUSDT': (470, 2), 'ETHUSDT': (150, 9), 'BNBUSDT': (150, 9), 'TRXUSDT': (150, 9)})
        R('BTC 470/2 + ETH/BNB/TRX 100/9', {'BTCUSDT': (470, 2), 'ETHUSDT': (100, 9), 'BNBUSDT': (100, 9), 'TRXUSDT': (100, 9)})
        R('BTC 470/9 + ETH/BNB/TRX 150/9', {'BTCUSDT': (470, 9), 'ETHUSDT': (150, 9), 'BNBUSDT': (150, 9), 'TRXUSDT': (150, 9)})
