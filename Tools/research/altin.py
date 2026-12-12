"""Istek (12 Aralik 2026): "Altinda dene". XAUUSD (spot altin) 15 dk: 2022-01 .. 2026-11-11 1 dk spot veri
(github parshant65-lang/gold-xauusd-1m-2020-2025-historical-data; yil sonu fiyatlari 1824 / 2063 / 2625 gercekle ayni),
2026-11-11 .. 12-10 Binance XAUUSDT vadeli (hafta sonu cikarildi; spot ile 15 dk getiri korelasyonu 0.98).
Kurallar AYARSIZ: v18 (surum 18/21 rejim + 9 kol) ve v20 (VolatilitySystem M15, 2 ATR stop).
Exness altin spreadi bilinmiyor: %0.005 / %0.01 / %0.02 (3650 $'da ~0.18 / 0.37 / 0.73 $) denenir.
Altinda 0.01 lot = 1 ons (~1800-4300 $ pozisyon): BTC 0.01 lotun (~470 $) 4-9 kati; 200 $ hesap testi bu yuzden 0.01 lot ile."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import semboller as SB, coklu_hesap as C
D = SB.D; END = pd.Timestamp('2026-12-01')
COSTS = [0.00005, 0.0001, 0.0002]
g = pd.read_pickle(f'{D}/XAUUSD.pkl')
days = pd.date_range('2022-03-01', '2026-11-30', freq='D')

def summary(name, dl, dec, ntr=None):
    dl = dl.reindex(days, fill_value=0.0)
    eq = dl.cumsum(); dd = (eq.cummax() - eq).max(); avg = dl.mean()
    yrs = ' '.join(f'{dl[dl.index.year == y].sum():+6.0f}' for y in range(2022, 2027))
    gec = all(dl[dl.index.year == y].sum() > 0 for y in (2022, 2023, 2024))
    print(f'{name:30s} {"GECER" if gec else "     "} | {yrs} | ort gun {avg:+5.2f} | dusus {dd:5.0f} | 200$/gun icin '
          f'{200 * dd / avg / 1000 if avg > 0 else np.inf:6.0f} bin $ | 1-10 Ara {dec:+5.0f}' + (f' | {ntr:.1f} islem/gun' if ntr else ''))
    return dl

print('=== 1000 $ pozisyon basina yillik $ (2022..2026), gecer = 2022-24 her yil arti ===')
T = C.trades('XAUUSD', 99); T2 = C.trades('XAUUSD', 2)
TB = C.trades('BTCUSDT', 99)
res = {}
for cost in COSTS:
    x = T - cost * 1000.0
    res[('v18', cost)] = summary(f'v18 altin %{cost * 100:.3f}', x[x.index < END].resample('D').sum(), x[x.index >= END].sum(), len(x[x.index < END]) / len(days))
for cost in COSTS:
    eq, ntr = SB.v20(g, cost)
    e = eq[eq.index >= '2022-03-01'].resample('D').last().ffill().diff().dropna()
    res[('v20', cost)] = summary(f'v20 altin %{cost * 100:.3f}', e[e.index < END], e[e.index >= END].sum(), ntr / len(eq) * 96 * 5 / 7)
b18 = (TB - 0.000136 * 1000)
b18 = b18[b18.index < END].resample('D').sum().reindex(days, fill_value=0.0)
print('\nGunluk korelasyon v18 altin - v18 BTC:', round(np.corrcoef(res[('v18', 0.0001)], b18)[0, 1], 2))

# 200 $ hesap: altin 0.01 lot = 1 ons -> islem basina pozisyon = o anki fiyat
px = g.c
def scale_lot(x, lot_oz):
    p = px.reindex(x.index, method='ffill').values
    return x * p * lot_oz / 1000.0
print('\n=== 200 $ tek hesap, grafik basina en fazla 2 pozisyon (OTO), 57 baslangic, iyimser (mum ici zarar yok) ===')
for cost in COSTS:
    xg = scale_lot(T2 - cost * 1000.0, 1.0)
    C.report(f'altin 0.01 lot, %{cost * 100:.3f}', xg)
TB2 = C.trades('BTCUSDT', 2)
xb = (TB2 - 0.000136 * 1000) * 0.47
C.report('BTC 0.01 lot (karsilastirma)', xb)
C.report('BTC 0.01 + altin 0.01, %0.010', pd.concat([xb, scale_lot(T2 - 0.0001 * 1000.0, 1.0)]).sort_index())

print('\n=== Gunluk 200 $: altin v18, 9 kol, yeterli sermaye, spread %0.01 ===')
for lot in (0.01, 0.05, 0.10, 0.20, 0.50):
    x = scale_lot(T - 0.0001 * 1000.0, lot * 100)
    dl = x[x.index < END].resample('D').sum().reindex(days, fill_value=0.0)
    eq = dl.cumsum(); dd = (eq.cummax() - eq).max()
    print(f'{lot:.2f} lot | +200 gun %{100 * (dl >= 200).mean():4.1f} | -200 gun %{100 * (dl <= -200).mean():4.1f} | ort gun {dl.mean():+7.1f} $ '
          f'| en kotu gun {dl.min():7.0f} $ | en buyuk dusus {dd:7.0f} $')
