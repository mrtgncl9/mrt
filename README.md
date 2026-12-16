# MT5 Expert Advisors

Three MetaTrader 5 (MQL5) Expert Advisors:

- **MA Cross EA** — a fast/slow Moving Average crossover trend-follower.
- **Scalper Multi-Entry EA** — a momentum-burst scalper that opens a
  batch of several small trades at once with a staggered take-profit
  ladder.
- **Grid Martingale EA** — a single-direction grid that adds
  progressively larger positions as price moves against it, closing the
  whole basket together on a profit target. **High risk — read its
  section below before using it.**

## Files

- `Experts/MA_Cross_EA.mq5` — MA crossover trend-following EA.
- `Experts/Scalper_MultiEntry_EA.mq5` — multi-entry momentum scalper EA.
- `Experts/Grid_Martingale_EA.mq5` — single-direction grid/martingale EA.

## Installation

1. Copy the `.mq5` file(s) you want to use into your MetaTrader 5 data
   folder, under `MQL5/Experts/` (in MetaEditor: `File → Open Data
   Folder → MQL5 → Experts`).
2. Open each file in MetaEditor and press **Compile** (F7). It should
   compile with 0 errors and 0 warnings.
3. In MetaTrader 5, open the **Navigator** panel (Ctrl+N), find the EA
   under **Expert Advisors**, and drag it onto any chart.

## Key design points

- **Magic number** (`InpMagicNumber`): every position the EA opens is
  tagged with this number, and the EA only ever looks at, modifies, or
  closes positions that both match this magic number *and* the chart's
  symbol. This lets it coexist safely with other EAs or manual trades on
  the same account.
- **Works on any symbol/timeframe**: no pip size, digits, minimum stop
  distance, or lot step is hard-coded — everything is read live from the
  broker via `SymbolInfoDouble`/`SymbolInfoInteger`, so the EA can be
  attached to any instrument.
- **Restart-safe**: the EA never trusts an in-memory variable to know
  "am I in a position?" — it always asks the trade server directly
  (`PositionGetTicket`/`PositionGetInteger`). The timestamp of the last
  bar it processed is also persisted with `GlobalVariableSet`/
  `GlobalVariableGet`, which MetaTrader saves to disk, so a terminal
  restart does not cause the EA to re-evaluate (and potentially
  re-trade) a bar it already handled.
- **Optimizer-friendly**: every parameter that defines the strategy is a
  plain `input` (no arrays, no complex structures), so all of them can be
  optimized directly in the Strategy Tester.

## v2 additions (loss-reduction / risk-management)

- Optional trend filter MA, minimum crossover-distance filter, and max
  spread filter — fewer, higher-quality signals.
- Optional ATR-based (volatility-adaptive) stop loss / take profit,
  falling back to fixed points.
- Optional percent-of-balance position sizing, falling back to a fixed
  lot size.
- Break-even stop move and a trailing stop, so open profit is protected
  instead of being given back.
- Daily profit target and daily max-loss "circuit breakers" that stop new
  trades for the rest of the day once hit — computed live from the
  account's own trade history (`HistorySelect`/`HistoryDealGet*`), so
  there is nothing to restore after a restart.

**No EA can guarantee a fixed daily dollar profit.** The daily
target/loss inputs are a ceiling and a floor, not a promise — size them,
and `InpRiskPercent`, to match your real account balance and risk
tolerance.

See the extensive inline comments in `MA_Cross_EA.mq5` for a line-by-line
explanation of how the code works.

## Scalper Multi-Entry EA

`Experts/Scalper_MultiEntry_EA.mq5` — on a momentum-burst signal (recent
price move over N bars beyond a threshold, confirmed by a short RSI), it
opens a **batch of `InpTradesCount` (default 10) trades at
`InpLotPerTrade` (default 0.02) lots each**, all in the same direction.
Each trade in the batch gets its own take-profit, spaced further away
than the previous one (`InpBaseTakeProfitPoints` +
`InpTakeProfitStepPoints` per trade) — a "ladder" that banks a small
profit fast on the first trade while later trades aim further. Once any
trade in the batch has closed in profit, every remaining trade's stop
loss is moved to break-even. Any trade still open after
`InpMaxHoldSeconds` is force-closed, and a daily max-loss limit
(`InpDailyMaxLossUSD`) stops new batches (and optionally closes
everything) once hit.

**Requires a hedging-enabled MT5 account.** Holding several separate
positions on one symbol at once is only possible in hedging mode; on a
netting account a second order on the same symbol just resizes the
existing position instead of opening a new one. The EA checks this in
`OnInit()` and refuses to start otherwise.

**No strategy is objectively "the best," and scalping is unusually
sensitive to spread/commission/slippage** — those costs can exceed a
small scalp target on some symbols/brokers. Backtest in "every tick
based on real ticks" mode, verify the take-profit ladder clears your
broker's real spread + commission, and forward-test on demo before
using real funds.

## Grid Martingale EA

`Experts/Grid_Martingale_EA.mq5` — trades one direction per cycle. When
flat, it opens a small first position (`InpBaseLot`). Every time price
moves `InpGridStepPoints` further against the basket, it adds another
same-direction position with a bigger lot (`InpBaseLot *
InpLotMultiplier ^ level`), up to `InpMaxGridLevels`. The whole basket
closes together once floating profit reaches
`InpBasketTakeProfitPercent`/`InpBasketTakeProfitUSD`.

**This is a martingale/grid strategy, not scalping, and it is
meaningfully riskier than the other two EAs here:** individual trades
have no stop loss, and each added level is larger than the last. Left
unmanaged, a strong sustained move against the open direction can
exhaust free margin and get positions forcibly liquidated by the broker
at the worst possible moment.

### v2: fixes found by an actual backtest

A user-supplied backtest (GOLD, 2026.08.03–2026.08.12) of v1 — which
always sold, no matter what the market was doing — lost 98% of the
account's balance at its worst point and finished net-negative. v2 fixes
the two causes:

1. **`InpGridDirection = Auto` (new default).** A new cycle now checks a
   trend filter MA (`InpTrendTimeframe`/`InpTrendMAPeriod`) and only
   sells below it, only buys above it, instead of always betting one
   way. A cycle's direction is locked in from its actual open positions
   once started, so a mid-cycle trend flip cannot mix BUY and SELL
   levels in the same basket. `GRID_SELL`/`GRID_BUY` are still available
   to force a fixed direction.
2. **A loss floor that cannot shrink.** v1's only loss limit was a
   percentage of the *current* balance, so repeated losing cycles
   compounded it down towards zero. v2 uses the tighter of
   `InpBasketMaxLossPercent` and a new fixed `InpBasketMaxLossUSD` per
   cycle, plus a new `InpDailyMaxLossUSD` — read live from the account's
   own trade history — that stops the EA from starting any further
   cycles once a day's realized loss is already too large.

These reduce the two failure modes actually observed in testing, but
this is still not a "safe" strategy in an absolute sense — a fast enough
move against an open basket can still lose more than intended between
ticks. Backtest with "every tick based on real ticks" and forward-test
on demo before risking real funds.

## Surum numarasi (sira no)

Her BTC botu dosya adinin basinda bir SIRA NUMARASI tasir:
`BTC_01_...`, `BTC_02_...`, `BTC_03_...`. **Numara buyudukce dosya
yenidir; en buyuk numara en son verilendir.** Yeni bir dosya (yeni bot
ya da eski bir botun duzeltmesi) her zaman bir sonraki numarayi alir
(04, 05, ...), eski numaralar hic degismez. Ayni numara panelin sag
ustunde "Surum 3" gibi ve EA ozelliklerinde "3.00" olarak gorunur, yani
grafikte hangi surumun calistigi panelden okunur. MT5 Gezgini'nde dosyalar
numara sirasina gore dizilir.

Yeni surum gelince MT5'te `MQL5/Experts` klasorunden eski `.mq5` ve
`.ex5` dosyalarini silin. Eski adli dosyalar (`..._v1.2.0`,
`..._v1.0.0`) bu sistemden oncekilerdir; silinebilir.

| Sira | Dosya | Ne |
|---|---|---|
| 1 | `Experts/BTC_01_Breakout_Scalper.mq5` | Videodaki cok islemli tick scalper + panel. Testte ZARAR etti; tick kirilim hatasi yuzunden neredeyse hic islem acmaz - KULLANMAYIN |
| 2 | `Experts/BTC_02_Trend_Breakout_H1.mq5` | Test edilmis H1 trend kirilim botu (haftada ~3 islem) |
| 3 | `Experts/BTC_03_M1_Trend_Scalper.mq5` | M1 hizli bot (gunde ~9 islem), H1 trend yonunde; DUSUK spread ister |
| 4 | `Experts/BTC_04_Akilli_Bot.mq5` | M15 trend botu (gunde ~1.2 islem), normal spread'de (~18-36 $) de testte karli; her grafige takilir |
| 5 | `Experts/BTC_05_Hizli_Bot.mq5` | Surekli islem (gunde ~100+, hic bosta kalmaz). Istek uzerine yapildi; testte ZARAR eder, sadece demo |
| 6 | `Experts/BTC_06_Stopsuz_Hedge.mq5` | Stopsuz 1 alis + 1 satis, sadece karla kapanir. Bakiye artar ama VARLIK spread+swap kadar erir; sadece demo |
| 7 | `Experts/BTC_07_Trend_Momentum.mq5` | Surum 4 trend kurali + M15 hizli hareket takibi (gunde ~2.5 islem); 2022-2026 her yil karli. Hedge hesap ister (degilse sadece trend calisir) |
| 8 | `Experts/BTC_08_Gunluk_Hedef.mq5` | Surum 7 + sabit lot (0.80) + gunluk hedef (+400 $ olunca hepsini kapat, ertesi sabaha kadar dur). Istek uzerine; 0.80 lotta gunlerin ~%55'inde 200 $ gider, sadece demo |
| 9 | `Experts/BTC_09_Hedef_Avcisi.mq5` | Gunluk hedefe (+400 $) ulasma sansini en yuksege cikaran "tek atis" modu: gunde 1 islem, stopta tum kasa, TP tam hedefte. 200 $ ile testte gunlerin %33.5'inde hedef, %62'sinde kasa biter. Sadece demo |
| 10 | `Experts/BTC_10_Gecerli_Bot.mq5` | Surum 7 kurallari, min lot riski %4'u gecen islem atlanir. DIKKAT: 2026-12 dususunden sonraki yuksek oynaklikta 124.82 $ bakiyede neredeyse hic islem acmaz (surum 11 ile duzeltildi). 200 $ gercek hesap testinde her baslangic tarihinde kazancla bitti (252-2401 $), dususler %33-53 |
| 11 | `Experts/BTC_11_Gecerli_Bot.mq5` | Surum 10 duzeltmesi: sinir %8 (surum 7 ile ayni kurallar ve ayar). 124.82 $'da da islem acar; 200 $ gercek hesap testinde her baslangicta kazancla bitti (255-1840 $), dususler %40-78 |
| 12 | `Experts/BTC_12_Gecerli_Bot.mq5` | Surum 11 ile ayni kurallar; panelde Algo Trading durumu, son kontrol saati ve islem icin gereken fiyat; "Uzmanlar" sekmesine her M15 kapanisinda kontrol satiri |
| 13 | `Experts/BTC_13_Uc_Kural.mq5` | (18'e kadar onerilen) Surum 12 + ucuncu kural C (M15 Bollinger 50/3.0 kirilimi, H1 trend yonunde, orta cizgide cikis), sinir %5. Gunde ~3.4 islem (12: ~2.5); 0.01 lotta 3 donem +411/+478/+530 $, her yil arti, spread %0.03'te de arti |
| 14 | `Experts/BTC_14_Ultra.mq5` | Istek uzerine ("daha cok islem, ultra, lot en az 0.2"): surum 13 + D kurali (Bollinger 20/2.0), her islem en az 0.20 lot. Gunde ~6.2 islem. DIKKAT: 0.01 lotta surum 13'ten zayif; 200 $ + 0.20 lotta 58 baslangicin 57'sinde hesap sifirlandi (medyan 1.6 gun) |
| 15 | `Experts/BTC_15_Hizli_Hedef.mq5` | Istek uzerine ("yuksek lot, cok islem, az karda olsa, gunde en az 400 $"): pozisyon yoksa hemen H1 trend yonunde girer, 0.50 lot, fiyat 50 $ gidince kar al, stop yok, gunluk +400 $ hedefte durur. DIKKAT: 4 yil testinde gunlerin %19'unda +400 $, %66'sinda 200 $ biter, ortalama gun -45 $ |
| 16 | `Experts/BTC_16_Saatlik_100.mq5` | Istek uzerine ("saatte en az 100 islem"): pozisyon yoksa hemen H1 trend yonunde girer, 0.50 lot, fiyat 10 $ lehine gidince ya da en gec 60 sn sonra kapatir, gunluk +400 $ hedef. DIKKAT: saatte ~126 islem; islem basi ortalama -7 $ / lot (spread); 0.50 lotta testteki her gun 200 $ bitti, medyan yarim saatte |
| 17 | `Experts/BTC_17_Mum_3dk.mq5` | Istek uzerine ("3 dk mumda yonu bil, al cik, o kadar bekle"): her M3 mumunun basinda tahmin edilen yone girer, mum bitince kapatir (saatte 20 islem), 0.50 lot, gunluk +400 $ hedef. DIKKAT: 2022-2026 testinde 4 tahmin kuralinin hicbiri yonu %50.5'ten fazla bilmedi (basa bas icin ~%59 gerekir); 0.50 lotta gunlerin %97-99'unda 200 $ bitti |
| **18** | `Experts/BTC_18_Rejim_Kollar.mq5` | **ONERILEN (13'un yerine).** Istek uzerine ("tahmin eden, kazanan, bol islemli"): H1 bant rejimi (Bollinger 50/2.5) + 9 kol (surum 14'un A/B/C/D'si + 2022-2024'e gore onceden kurala bagli secilen 5 kol). 0.01 lot her yil arti (2022..2026: +506/+571/+1099/+940/+708 $; 2025-2026 secimde kullanilmadi), limitsiz gunde 7.3 islem. Ayni anda en fazla pozisyon OTO (200 $'da 2, gunde ~3 islem; 1000 $ ustu 9, gunde ~7), %5 risk siniri. 200 $ / 0.01 lot: son bakiye medyan 470 $, ama 57 baslangicin 7'sinde 200 $ alti, 2'sinde fiilen bitti. Gunde 400 $ YOK |
| 19 | `Experts/BTC_19_Hedef_200.mq5` | Istek uzerine ("gunluk kazanc en az 200 $"): surum 18 kurallari + gunluk hedef (varlik gun basi + 200 $ olunca hepsi kapanir, 08:00 TR'ye kadar durur), 0.20 lot, en fazla 2 pozisyon, risk siniri yok. DIKKAT: her sabah 200 $ ile gunlerin %28'inde +200 $, %16'sinda 200 $ biter, ortalama gun ~+3 $; 200 $ gercek hesapta 57 baslangicin 51'inde hesap sifirlandi (medyan 5 gun). Ortalama 200 $/gun icin ~1 lot ve ~100 000 $ gerekir |
| 20 | `Experts/BTC_20_Volatilite_Sistemi.mq5` | Istek uzerine ("GitHub arastir, bol islemli guzel bot bul"): GitHub'da 20 freqtrade stratejisi + GridMaster Pro izgara BTC verisinde test edildi; cok islem yapanlarin hepsi spread yuzunden zararda. Tek saglam cikan freqtrade VolatilitySystem (degisim > 2 x ATR -> yon, ters sinyalde cevir, 1 ek birim) M15'e alindi + 2 ATR stop (ikisi 2022-2024'e gore onceden kurala bagli secildi). 0.01 lot her yil arti (2022..2026: +244/+336/+474/+387/+270 $), gunde 1.6 islem, en buyuk dusus 239 $. 200 $ / 0.01 lot, 57 baslangic: 0 bitti, son bakiye medyan 1 319 $ (surum 18: 470 $). DIKKAT: 1-10 Aralik 2026 (gorulmemis veri, 3-5 Aralik coku) 200 $ -> 98 $. Gunde 200 $ YOK (0.20 lotta gunlerin %28'inde +200, %15'inde -200) |
| 21 | `Experts/BTC_21_Coklu_Sembol.mq5` | Istek uzerine ("sembol degistirelim, gerekirse tum sembolleri dene"): 20 kripto sembol (PAXG = altin yerine) iki kuralla, ayara dokunmadan test edildi; BTC'den iyi sembol yok, ETH ayni duzeyde, gerisi eksi ya da cok zayif. Surum 18 kurallari her sembolde: BTCUSDTm ve ETHUSDm grafigine ayri ekleyin, pozisyon $ ile (OTO: BTC 470 $ ~0.01 lot, ETH 235 $). 200 $ tek hesap, 57 baslangic (iyimser): BTC + ETH son medyan 782 $, 2/57 biter (sadece BTC 592 $, 0/57); 2023 -26 $. Gunde ~6 islem. DIKKAT: ETH spreadi bilinmiyor (> %0.03 ise bot ETH'de islem acmaz). Gunde 200 $ YOK: ortalama 200 $/gun icin ~0.6 lot BTC + ~14 000 $ ETH ve ~60 bin $ hesap gerekir |
| 22 | `Experts/BTC_22_Altin_Hedef_400.mq5` | Istek uzerine ("altinda gunluk 400 kazanirsak olur"): surum 9 Hedef Avcisi altina uyarlandi. Gunde tek islem, stop %0.15, lot stopta en fazla 200 $ gidecek kadar (kar kasada kalir), TP tam +400 $, 20:45 sunucuda (TR 23:45) kapanir. DIKKAT: altin 1 dk 2022-2026 testinde gunlerin %33'unde +400 $, %67'sinde 200 $ gider, ortalama gun ~0 $ (spread %0.01); rastgele yon de ayni (%32). 1-10 Aralik 2026: 8 gunun 2'sinde +400. 200 $ gercek hesap: ilk gun %67 biter, 20 gun sonra %11 ayakta. Sadece demo |
| 23 | `Experts/BTC_23_Altin_Kisa_Hedef.mq5` | Istek uzerine ("kar hedefi cok uzun tutma"): surum 22 ile ayni, kar hedefi +200 $ (bakiye 400 $ olunca durur), TP fiyatta ~4 $, islem medyan ~1 saat. Testte gunlerin ~%50'si +200 $, ~%50'si -200 $; ortalama gun ~0 $ (spread %0.01), spread %0.02'de eksi. 1-10 Aralik 2026: 8 gunun 4'u kazanc, +12 $. Sadece demo |
| 24 | `Experts/BTC_24_Altin_Hizli_Kar.mq5` | Istek uzerine ("her islemde kar cok beklemesin"): altinda pozisyon yoksa hemen H1 trend yonunde girer, kar al 3 $ / stop 6 $ (fiyatta), 0.33 lot (islem basi ~+100 $), gunde ~3 islem; gunluk +200 $ ya da -200 $ olunca durur, TR 23:45 kapanir. DIKKAT: 108 ayarin 106'si 2022-2024'te eksi; bu ayar 2025-2026 testinde -22.7 $/gun, 1-10 Aralik 2026 -1 174 $ (8 gunun 1'i +200). Surum 23 bundan iyi. Sadece demo |
| 25 | `Experts/BTC_25_Altin_Islem_50.mq5` | Istek uzerine ("her islem 50 dolar kar"): surum 23 gibi girer ama her islem net +50 $ olunca kapanir; gun +200 $ ya da -200 $ olana kadar siradaki sinyalle (3 saatte yoksa H1 trend) yeni islem acar, stop %0.20, TR 23:45 kapanir. DIKKAT: 36 ayarin hepsi eksi; bu ayar 2022-2024 -27.9 $/gun, 2025-2026 -18.3 $/gun, +200 gun %33-37, 1-10 Aralik 2026 +409 $ (8 gunun 5i). Surum 23 (gunlerin %50si +200, ortalama ~0) bundan iyi. Sadece demo |
| 26 | `Experts/BTC_26_Altin_10_Islem.mq5` | Istek uzerine ("en kotu 10 islemde anca aliriz kucuk karla"): altinda gunde en fazla 10 islem, her islem +20 $ kar / -20 $ stop (ayarlanabilir), ilk islem surum 23 gibi, sonrakiler kapaninca hemen H1 trend yonunde; gun +200 / -200 $ olunca durur, TR 23:45 kapanir. DIKKAT: 72 ayarin hepsi eksi; bu ayar gunde 9.1 islem, +200 gun %0.1 (10/10 kazanmali), ortalama gun -9.7 $ (2022-24) / -3.9 $ (2025-26). Kar 40 / risk 40 ile +200 gun %6-8, 200 $ giden gun %12. Surum 23 (gunlerin %50si +200) hedefe daha cok ulasir. Sadece demo |
| 27 | `Experts/BTC_27_Cok_Islem_60.mq5` | Istek uzerine ("gunluk en az 60 islem acmali"): BTCUSDTm ya da XAUUSDm; gun basinda hemen H1 trend yonunde girer, her islem +10 / -10 $, kapaninca hemen yenisi (en fazla 200), stop %0.10; gun +200 / -200 $ olunca durur. DIKKAT: islem arttikca kayip artar; BTC'de gunde 112 islem, ortalama gun -133.5 $ (2022-24) / -116.8 $ (2025-26), 200 $ giden gun %50, +200 gun %0.2; altinda gunde 57 islem, -40 / -67 $/gun. 140-200 $ kasayi birkac gunde bitirebilir. Sadece demo |
| 28 | `Experts/BTC_28_Bol_Islem_Zarar_30.mq5` | Istek uzerine ("200 dolari gunluk kaybetmicez, bol islemli en cok kazanci alcaz"): surum 27 + gunluk zarar siniri 30 $, stop %0.20, islem +10 / -10 $, gun +200 $ olunca durur (hedefsiz icin InpDailyTarget = 100000). DIKKAT: 72 ayarin hepsi eksi; BTC'de gunde 24 islem, gunlerin %77'si -30 $, %19'u arti, ortalama gun -14.5 $ (2022-24) / -11.3 $ (2025-26). Sadece demo |
| 29 | `Experts/BTC_29_Bol_Islem_Rejim.mq5` | Istek uzerine ("daha cok islem olmali"): surum 18 / 21 kurallari (testte kazanan tek kural seti), BTCUSDTm ve ETHUSDm grafigine ayri; ETH'de pozisyon 150 $ ve ayni anda en fazla 9 (BTC 470 $, 200 $ hesapta 2). 200 $ hesap testi (ETH spread %0.03): gunde 10 islem, ortalama gun +1.13 $, 57 baslangictan 5'i biter, son medyan 794 $ (surum 21: 6 islem, +0.59 $, 3/57). Gunde 200 $ YOK. Sadece demo |
| 30 | `Experts/BTC_30_Sinirsiz_Rejim.mq5` | Istek uzerine ("BTC'de de gunluk sinirsiz islem"): surum 29, ama BTC grafigi de ayni anda en fazla 9 pozisyon (her grafikte 9 kolun hepsi). Test (ETH spread %0.03): gunde 14 islem, ortalama gun +2.79 $, ama 200 $ hesapta 57 baslangictan 23'u, 140 $ hesapta 29'u biter. ~1 000 $ kasa icin uygun. Sadece demo |
| 31 | `Experts/BTC_31_Dakika_1000.mq5` | Istek uzerine ("BTC bot gunluk en az 1000 islem acmali"): surum 17 M1'de, her 1 dk mumunda onceki mumun yonune girer, mum bitince kapatir: gunde ~1440 islem, 0.01 lot; gun +200 / -100 $ olunca durur. DIKKAT: 0.01 lotta ortalama gun -85 $, 5 yilda arti gun %0.2, her yil ~-30 000 $; 140-200 $ kasa 2-3 gunde biter. Sadece demo |
| 32 | `Experts/BTC_32_Hedef_300.mq5` | Istek uzerine ("gunluk kazanc en az BTC'de 300 dolar"): surum 9 (BTC gunde tek islem, stopta kasa gider) hedef +300 $. Test (her sabah 200 $, 2022-2026): +300 gun %38, 200 $ giden gun %55, ortalama gun +9.5 $ (2022-23 eksi, 2024-26 arti), en uzun kayip serisi 13 gun, en buyuk nakit dususu 14 413 $. Her gun 300 $ YOK. Sadece demo |
| 33 | `Experts/BTC_33_Sabah_Hedef_300.mq5` | "Yanlis sinyal buluyor" uzerine: surum 32 ile ayni yon ve hedef (+300 $), ama sadece sabah girer (son giris TR 11:15; gec eklenirse ertesi sabah TR 08:00) ve acik islemi TR 23:45'te kapatir, testteki gibi. Surum 32 gece eklenince hemen trend yonunde giriyordu (test edilmemis durum; gece girisleri saat testinde en kotu). Test: +300 gun %38, kasa giden gun %55, ortalama gun +9.5 $. Her gun 300 $ YOK. Sadece demo |
| 34 | `Experts/BTC_34_Kucuk_Kar.mq5` | Istek uzerine ("kucuk karla devam edecegiz"): ilk islem sabah (surum 33 gibi), sonra her islem kapaninca hemen yenisi, hep H1 trend yonunde; islem +10 $ / stop %0.5 (lot stopta 10 $), gun -50 $ ya da +300 $ olunca durur, TR 23:45 kapanis. Test: gunde ~12 islem, ortalama gun +0.4 / +0.6 $ (2022-24 / 2025-26), +300 gun %0; 200 $ hesap 30 gunde 58'de 9 biter. 192 ayarin 189'u eksi. Sadece demo |
| 35 | `Experts/BTC_35_Hemen_Kucuk_Kar.mq5` | "Kar hedefine az tut, islem acmiyor" uzerine: surum 34 ogleden sonra eklenince ertesi sabahi bekliyordu. Surum 35 eklenince HEMEN H1 trend yonunde girer, her kapanista hemen yenisi, 24 saat; islem +5 $ / stop %0.5 (lot stopta 5 $, ~0.02), gun -30 $ olunca durur. Test: gunde ~18 islem, ortalama gun -0.07 / -1.06 $ (2022-24 / 2025-26), 200 $ hesap 30 gunde 58'de 2 biter. Ortalama ~0, gunde 300 $ YOK. Sadece demo |
| 36 | `Experts/BTC_36_Altin_Trend_Kar.mq5` | Istek uzerine ("altinda bol islemli saglam kazanc"): XAUUSDm, surum 35 iskeleti; eklenince hemen H1 trend yonunde, her kapanista yenisi; islem +20 $ / stop %0.5 (0.01 lot, ~18 $ risk), gun -60 $ olunca durur, TR 08:00-23:45. Test: 120 ayarin 108'i eksi, gunde 10+ islem acanlarin hepsi eksi; bu ayar gunde 3.5 islem, ortalama gun +0.44 / +1.60 $ (spread %0.01), spread %0.02'de eksi. Sadece demo |
| 37 | `Experts/BTC_37_Altin_10_Islem.mq5` | Istek uzerine ("0.03 ayni anda 10 islem, altinda kar hedefi 30 $, mikro analizle al cik"): XAUUSDm, HEDGE hesap; her yeni 1 dk mumda mikro sinyal (son 15 dk yonu), bos yer varsa 0.03 lot acar (en fazla 10 acik), TP +30 $ net, stop TP x2 (~60 $); gun (kapanan + acik) -60 $ ya da +300 $ olunca hepsini kapatir; TR 08:00-23:45. Test: 54 ayarin 54'u de 2022-24'te eksi; bu ayar gunde 12 islem, ortalama gun -1.41 / +3.18 $, gunlerin %76'si -60 $, %16.5'i +300 $; 1-10 Aralik 2026 -206 $. En az ~1 000 $. Sadece demo |
| 38 | `Experts/BTC_38_Altin_10dk_Yon.mq5` | Istek uzerine ("mikro analizle en gec 10 dk'da yon bulmali"): surum 37 + her islem en gec 10 dk sonra kapanir, varsayilan sinyal 1 dk EMA20/50, magic 20261350. Test: 10 dk yonunu basit kurallar %49-51, makine ogrenmesi en iyi %54 biliyor, spread icin %56-59 gerekir. Bot gunde 70 islem, ortalama gun -56.17 / -20.46 $, gunlerin %93'u -60 $; 1-10 Aralik 2026 -331 $. Surum 37'den (sure siniri yok) cok kotu. Sadece demo |
| 39 | `Experts/BTC_39_Altin_8_Islem.mq5` | Istek uzerine ("0.03 lot ayni anda 8 islem, kar hedefi 20 dolar"): surum 37/38 iskeleti, XAUUSDm, HEDGE; her yeni 1 dk mumda 1 dk EMA20/50 yonunde 0.03 lot (en fazla 8 acik), TP +20 $ net (~6.7 $ fiyat), stop x2 (~40 $), sure siniri yok, gun -150 / +300 $, magic 20261360. Test: 63 ayarin 63'u 2022-24'te eksi; bu ayar gunde 13.6 islem, -2.76 / -5.38 $/gun, gunlerin %35'i +300, %61'i -150; 1-10 Aralik 2026 -348 $. Surum 36 ve 37'den kotu. Sadece demo |
| 40 | `Experts/BTC_40_Altin_Sepet_20.mq5` | Istek uzerine ("0.03 lot, actigi 10 islemin toplam kari 20 dolara ulasinca kapanacak"): surum 39 iskeleti, XAUUSDm, HEDGE; her yeni 1 dk mumda son 5 dk yonunde 0.03 lot ekler (en fazla 10), acik islemlerin TOPLAM kari +20 $ olunca hepsi kapanir (sepet), tek islemde TP yok, acil stop 100 $, gun -60 / +300 $, `InpOpenMode` ile 10'u birden acma secenegi, magic 20261370. Test: 112 ayarin 112'si 2022-24'te eksi; bu ayar gunde ~2 sepet, -17.37 / -28.52 $/gun, gunlerin %51'i -60; 1-10 Aralik 2026 -441 $. Surum 36-39'dan kotu. Sadece demo |
| 41 | `Experts/BTC_41_Altin_Sepet_Yon.mq5` | Istek uzerine ("yon konusunu gelistir, baya iyi yon bulsun"): surum 40 sepeti (0.03 lot x 10, toplam +20 $ kapat, gun -60 / +300 $) + YON MOTORU: her 1 dk mumda 8 gosterge (son 5 / 15 dk, 1 dk EMA, H1, H4, gunluk, VWAP, gun acilisi) panelde "Yon oyu AL x / SAT y" ve H1/H4/gunluk trend oklari; 13 yon yontemi secilebilir (oylama dahil), varsayilan son 5 dk (2022-24'te hala en iyisi), magic 20261380. Test: 15 yontem + oylama + LightGBM, hicbiri rastgele yonden iyi degil (sepet yarisi %67 / %57, rastgele %67 / %57, basabas %75; ML gormedigi 2025-26'da %49.8). Sonuc surum 40 ile ayni: -17.37 / -28.52 $/gun. Sadece demo |
| 42 | `Experts/BTC_42_Altin_8_Birden.mq5` | Istek uzerine ("0.03 lot ayni anda 8 tane islem acmiyor"): surum 41 iskeleti, sepet bosken 8 x 0.03 lot AYNI ANDA acilir (reddedilen emir 60 sn icinde tamamlanir), 8 islemin toplam kari +20 $ olunca hepsi kapanir, yon gunun VWAP'i, gun -60 / +300 $, magic 20261390. Test: 45 ayarin 45'i 2022-24'te eksi; bu ayar gunde ~4 sepet, gunlerin %84-92'si -60 $, %8-14'u +300 $; -19.59 / -42.58 $/gun; 1-10 Aralik 2026 -337 $. Sadece demo |
| 43 | `Experts/BTC_43_Altin_M1_Yon.mq5` | Istek uzerine ("M1'de calisiliyor, dakikalik analizle yurumeli"): surum 42 sepeti (8 x 0.03 lot ayni anda, toplam +20 $ kapat, gun -60 / +300 $) + SADECE M1 yon motoru: varsayilan son 5/15/30/60 dk hepsi ayni yondeyse o yon, degilse bekler; panelde 4 ok ve 8 M1 gosterge oyu; 16 M1 yontemi secilebilir, magic 20261400. Test: 18 M1 yontemi 2022-24'te 18'i eksi, yon yarisi %68.2-69.0 (rastgele %68.5); bu ayar -26.53 / -46.94 $/gun, 1-10 Aralik 2026 -664 $; surum 42 (VWAP) -19.59 / -42.58. Sadece demo |
| 44 | `Experts/BTC_44_Altin_Stopsuz.mq5` | Istek uzerine ("stop koymadan ver surum"): surum 43 (8 x 0.03 lot ayni anda, toplam +20 $ kapat, M1 uyum yonu) ama islem stopu, sepet stopu ve gunluk zarar siniri YOK; gun sonunda acik sepet kapanmaz, gece / hafta sonu dahil +20 $ olana kadar tutulur, magic 20261410. Test: sepetlerin %99.5'i +20 $ ile kapaniyor ama kalan %0.5 hesabi bitiriyor; 200 $ hesap 112 pencerenin 112'sinde sifirlandi (medyan 1. gun), 1 000 $ 94/112. Sadece demo |
| 45 | `Experts/BTC_45_Altin_Kar_Kilidi.mq5` | Surum 44 testi 200 $ -> 916 $'a cikip 3 Aralik'ta tek SAT sepetinde (altin 40 dk'da +36 $) patlayinca: surum 44 aynen (stopsuz, 8 x 0.03, +20 $ sepet) + KAR KILIDI: bot kari +100 $ olduktan sonra en yuksek karin %75'ine inerse hepsi kapanir, bot durur (kari cek, BASLAT = yeni baslangic), magic 20261420. Test: 63/112 pencerede karda durdu (medyan +75 $), 49/112'de 100 $ kara ulasmadan 200 $ bitti, ort -39 $ / pencere (surum 44: -200 $). Sadece demo |
| 46 | `Experts/BTC_46_Altin_Bakiyeye_Gore.mq5` | Kullanici surum 44'u demoda 200 $ ile calistirdi (14 sepet +20 $, bakiye 482.80 $; 15. sepet -189 $, bakiye yetti) ve "ilk islemde bu olsaydi hesap biterdi" dedi: surum 45 (stopsuz, +20 $ sepet, kar kilidi %75 / 100 $) + sepetteki islem sayisi bakiyeye gore (her 50 $ icin 1: 200 $ = 4, 400 $+ = 8), magic 20261430. Test: 41/112 sifirlandi, 71/112 karda durdu, ort son 182 $ (surum 45: 161 $). Sadece demo |
| 47 | `Experts/BTC_47_Altin_Kasa_Devam.mq5` | Istek: "kar kilidi devreye girdi kapandi, bir daha kendi acilmiyor mu?": surum 46 + kilitten 1 dk sonra bot KENDI devam eder; kilitlenen kar KASAya girer, bir daha riske girmez; her tur en fazla 200 $ kaybedebilir, biterse bot durur (kasa korunur); islem sayisi turdaki riskli paraya gore, magic 20261440. Test: 200 ustu 31/112, 40'inda 200 $ gitti kasa kaldi, 41 sifir, ort son 131 $ (surum 46: 182 $). Sadece demo |
| 48 | `Experts/BTC_48_Altin_RSI_Geri.mq5` | Istek: "gunluk en cok kazanmak icin ayarlari dene, yon konusunda gelistir": surum 47 (stopsuz, kar kilidi, kasa, kendi devam) + yeni varsayilan yon RSI ASIRI UC GERI DONUS (1 dk RSI14 75 ustu SAT, 25 alti AL; ayrica 5 dk sicrama / Bollinger / SMA240 geri donus), 100 $ / islem (200 $ = 2 islem), sepet +40 $, panelde RSI, magic 20261450. Test: 37 yon yontemi yarisinda sadece geri donus yontemleri rastgeleden iyi (RSI +1.2 / +1.5 puan, basabas yine yok); 2304 ayarin hicbiri iki donemde de arti degil; bu ayar -5.77 / -4.35 $/gun (surum 47 gibi -37.82 / -127.16), 1-10 Aralik 2026 -580 $. Sadece demo |
| 49 | `Experts/BTC_49_Altin_Kademeli.mq5` | Kullanici surum 46'yi canli demoda calistirdi (14 Aralik: 14/14 sepet, +267.80 $; son SAT sepeti 3660.5'ten 7 islem birden acildi, altin 3669.6'ya cikti, ~-190 $, sonra karda kapandi) ve "islem girdi yere bak, bakiye yetmese hesap biterdi, cozum ne" dedi: surum 48 + KADEMELI GIRIS (sepet 1 islemle acilir, fiyat en kotu giristen her 6 $ ters gidince 1 islem eklenir, en fazla turdaki riskli para / 100 $), sepet +20 $, magic 20261460. Test: kademeli 6 $ hepsi birdenden 160 ayarin %91'inde iyi; bu ayar -3.21 / -2.14 $/gun, 22 gunde 200 $ giden 2.6 / 6.9 (surum 48: -5.77 / -4.35, 3.5 / 11.3), 1-10 Aralik 2026 +240 $. Iki donemde de arti degil. Sadece demo |
| 50 | `Experts/BTC_50_Altin_Iki_Islem.mq5` | Istek: "son surum iyi hos ta tek islem aciyor": surum 49 + sepet 2 islemle AYNI ANDA acilir (InpFirstTrades 2; +20 $ icin ~3.3 $ yeterli), tur kari artinca ek islemler her 3 $ terste, magic 20261470. Test (252 ayar): ilk islem sayisi arttikca zarar artiyor (1: -4.08 / -11.46, 2: -6.73 / -14.22, hepsi: -17.78 / -43.40 $/gun ortalama); bu ayar -6.07 / -2.54 $/gun, 22 gunde 200 $ giden 3.2 / 7.7, gunde 7.7 islem, 1-10 Aralik 2026 -400 $ (surum 49: -3.21 / -2.14, 2.6 / 6.9, 4.9 islem, +240 $). Sadece demo |
| 51 | `Experts/BTC_51_Altin_Hizli_Sepet.mq5` | Istek: "amac bir mumda hemen 20 dolar kar toplamak, dakikalarca degil; her mum asagi dik inmez": surum 50 + sepet InpMaxOpen (8) x 0.03 lot AYNI ANDA acilir (HEPSI, paraya bakmadan), +20 $ icin ~1.2 $ hareket yeter; RSI yonu, kar kilidi, kasa, kendi devam; magic 20261480. Test: 8 islemde +20 $ medyan 2 dk, %67'si 5 dk icinde, %90.7 kazanan ama her ~11 sepette 200 $ gidiyor; -33.56 / -138.64 $/gun, 1-10 Aralik 2026 -1 775 $ (4 islem: 6 dk, -14.64 / -45.13; 2 islem: 16 dk, -7.22 / -3.65). Sadece demo |
| 52 | `Experts/BTC_52_Altin_Piyasaya_Gore.mq5` | Istek: "ver daha iyi surum olarak": surum 51 + ISLEM SAYISI PIYASAYA GORE: sepet acilirken son 60 dk fiyat araligi olculur, islem = 40 / aralik $ (5 $ = 8, 10 $ = 4, 20 $ = 2, 40 $+ = 1), hepsi ayni anda; RSI yonu, +20 $, kar kilidi, kasa, kendi devam; magic 20261490. Test (panel spreadi 0.20 $): -4.64 / -1.48 $/gun (surum 51: -19.32 / -95.88), +20 $ medyan 11 dk, gunde ~23 islem, 22 gunde 200 $ 6.5 / 7.3 kez gidiyor (51: 10.6 / 23.1), 1-10 Aralik 2026 +200 $; test spreadinde -10.66 / -14.22. Sakin piyasa filtresi, her sepet kasaya ve spread testleri de burada. Iki donemde de arti degil. Sadece demo |
| 53 | `Experts/BTC_53_Altin_Biraz_Hizli.mq5` | Istek (TR 11:34, surum 52 hala 0 islem): "biraz hizli olsun, bunu bu kadar mi bekleyecek": surum 52 + RSI esigi 72 / 28 (52: 75 / 25) ve islem = 30 / son 60 dk aralik $ (52: 40); magic 20261500. Test (panel spreadi 0.20 $): ilk sepet medyan 39 dk (52: 68), 1 saat icinde %60 (52: %40), -7.83 / +0.71 $/gun (52: -4.64 / -1.48), +20 $ medyan 17 dk, gunde ~19 islem, 1-10 Aralik 2026 +410 $; test spreadinde -14.72 / -3.07. Iki donemde de arti degil. Sadece demo |
| 54 | `Experts/BTC_54_Altin_Kucuk_Emir.mq5` | Istek: "sinyal buldu diyelim, tek emir mi acacak? Bizim amac cok emir ama patlamamak": surum 53 + HER EMIR 0.01 LOT, en az `InpMinOrders` 3, en fazla 24 emir ayni anda (emir = 30 / son 60 dk aralik $; 10 $+ = 3, 5 $ = 6, 3 $ = 10); magic 20261510. Test: emir sayisi / lot ne olursa olsun her ~16 sepetten 1i 200 $i bitiriyor; bu ayar -1.71 / -1.10 $/gun (panel), -1.13 / -3.94 (test), 22 gunde 200 $ 1.8 / 6.1 kez (53: 6.5 / 8.0), +20 $ medyan 42 dk, 1-10 Aralik 2026 +350 $. Iki donemde de arti degil. Sadece demo |
| 55 | `Experts/BTC_55_Altin_Bes_Emir.mq5` | Istek: "en dusuk 0.03 lot, gerekirse emir sayisi 5 olmali; maksat islem girdik mi uzun sure beklememek": surum 54 + her emir 0.03 lot, sinyalde HEP 5 emir ayni anda (0.15 lot), RSI 72/28; magic 20261520. Test: +20 $ medyan 4 dk (%55 5 dk icinde) ama her ~15 sepetten 1i 200 $i bitiriyor, gunde ~9 sepet: 22 gunde 200 $ 10.5 / 21.2 kez gidiyor; -14.69 / -39.01 $/gun (panel), -30.09 / -74.61 (test), 1-10 Aralik 2026 -55 $. Iki donemde de arti degil. Sadece demo |
| 56 | `Experts/BTC_56_Altin_En_Gec_15.mq5` | Kullanici TR 15:25: surum 55 yine 0 islem (RSI 64), "bekliyoruz hala": surum 55 + EN GEC 15 DK: RSI 72/28 15 dk icinde gelmezse RSI tarafina gore girer (50 ustu SAT, alti AL); sayac bot eklenince / sepet kapaninca / gun basinda baslar; magic 20261530. Test: bekleme en fazla 15 dk, +20 $ medyan 6 dk, gunde ~12.5 sepet; -16.51 / -72.74 $/gun (panel), 22 gunde 200 $ 14.7 / 28.4 kez (55: 10.5 / 21.2), 1-10 Aralik 2026 -1170 $. Iki donemde de arti degil. Sadece demo |
| 57 | `Experts/BTC_57_Altin_Yeni_Tur.mq5` | Kullanici surum 56'yi Strategy Tester'da 1-14 Ara 2026 denedi: "RISK BITTI, kasa +370.20 $ korundu", bakiye 355.17 $, "yeni gunde islem acmiyor": surum 56 aynen + risk bitince hesaba en az 50 $ YATIRILINCA (hesap gecmisindeki yatirim kaydi) yeni tur kendi baslar, riske sadece yatan para girer, eski bakiye korunur; istege bagli `InpRestartNewDay` (varsayilan kapali) ertesi gun kasadan 200 $ ile devam; magic 20261540. Test (200 $ hesap, dis para yok, 22 gun): risk bitince dur = medyan 117 / 46 $; ertesi gun kasadan devam = hesaplarin %93 / %95'i 20 $ altinda biter. Kasayi koruyan durmak. Sadece demo |
| 58 | `Experts/BTC_58_Altin_Koruma.mq5` | Istek: "bot zarar etmeye basladi, guzel cozum bul": surum 57 + TREND KORUMA (son 60 dk fiyat %0.25'ten fazla yukari = SAT yok, asagi = AL yok) + GUNLUK HEDEF +60 $ (sonra o gun yeni sepet yok; 57: 300) + KURTARMA (sepet -150 $ gorurse hedef -50 $) + en gec 15 dk zorla giris KAPALI; magic 20261550. Test (altin_zarar_cozum.py, 360 ayar): -7.04 / -2.20 $/gun (panel; 56: -16.51 / -72.74), 200 $ gitmesi 4.3 / 4.3 kez / 22 gun (56: 14.7 / 28.4), 1-10 Aralik 2026 +315 $; bedeli: ilk sepet medyan 60 dk, gunde ~3 sepet. Iki donemde de arti degil. Sadece demo |
| 59 | `Experts/BTC_59_Altin_Gun_300.mq5` | Kullanici surum 58'i testte gordu: "niye 60 dolar kar olunca duruyor, 300 olunca duracakti", "gunluk 300 kazanmak en az": surum 58 aynen + gunluk hedef +300 $ (58: +60); magic 20261560. Test (altin_gunluk_300.py): +300 olan gun %0 / %0.3 (bir gunde 15 kayipsiz sepet gerekir), 200 $ giden gun %30 / %34 (58: %18 / %17), -14.97 / -14.17 $/gun (58: -7.04 / -2.20), 1-10 Aralik 2026 +575 $ (58: +315). Lot buyutmek +300 gununu %1-5'e cikarir ama 200 $ giden gun %62-72. Sadece demo |
| 60 | `Experts/BTC_60_Altin_Bakiye_Lot.mq5` | Kullanici surum 58 Strategy Tester raporunu gonderdi (1-14 Ara 2026, gercek tik: +841.47 $, 9 gun; +344.76 $ tek Fed dakikasi sepetinden) ve "gunluk bunu 300 kazanacak ayar yapmaliyiz" dedi: surum 59 + LOT BAKIYEYE GORE (her 200 $ = 0.03 lot, en fazla 0.15; sepet hedefi, kurtarma, kilit ve tur riski de ayni kat); magic 20261570. Test (altin_gun_300_lot.py, 200 $ hesap, dis para yok): 1-10 Aralik +1502 $ (8 gunun 3'unde +300; surum 59 +575), ama 4 yilda 22 gunluk pencerelerin %64 / %53'unde hesap 20 $ altinda (59: %48 / %35), +300 gun %1.8 / %2.0. Ortalama gunde 300 yapan ayar yok. Sadece demo |
| 61 | `Experts/BTC_61_Altin_Trend_Yonu.mq5` | Kullanici: "yon fark yiyor, uzun test yap gorursun". 5 yillik yon testi (altin_yon_uzun.py, 2022 - 10 Ara 2026, giris ani hep RSI 72/28, sadece yon degisir): trendi takip etmek (momentum, 4 / 24 saat trend yonu) rastgeleden kotu (-55 ile -65 $/gun), surum 58-60 -14.0 $/gun; RSI geri donusu SADECE son 2 saat trendinin yonunde (%0.1 ustu yukari = sadece AL, asagi = sadece SAT, yatayda yok) 5 yilin 5'inde arti: +2.2 $/gun, 200 $ kaybi 45 kez (58-60: 451). Surum 60 + bu filtre (`InpTrendDirMin` 120, `InpTrendDirPct` 0.10), 60 dk koruma kapali; magic 20261580. Bedeli gunde ~1 sepet; 1-10 Ara 2026 +140 $ (surum 60: +1502). Gun hedefi +300 aynen. Sadece demo |
| 62 | `Experts/BTC_62_Altin_Dusuk_Spread.mq5` | Kullanici: "zarar ediyor, test devam et" (surum 61). altin_61_zarar.py: surum 61 5 yilda +2.1 $/gun ama 59 ayin 21'i eksi (Ekim -215, Kasim 2026 -172 $); 288 ayarlik taramada 2022-24'te iyi olan ayar 2025-26'da iyi degil (sira korelasyonu -0.18 / 0.23), ayarlar aynen kaldi. En buyuk etken spread: 0.20 $ +2.1, 0.37 $ -0.1, 0.55 $ -1.4, 0.74 $ -3.4 $/gun. Surum 61 + `InpMaxSpreadUSD` 0.30 (spread 0.30 $ ustundeyse yeni emir yok; etkisi sabit spreadli testte olculemiyor); magic 20261590. Gun hedefi +300 aynen. Sadece demo |
| 63 | `Experts/BTC_63_Altin_En_Yuksek_Lot.mq5` | Kullanici: "dosya ver, lotu en yuksege cek, dene". Surum 62 + `InpMaxLotByMargin`: her sepette bos teminatin %90'i 5 emre bolunur (200 $, 1:2000: 5 x 0.19 = 0.95 lot). Sepet +20 $, kurtarma, kilit, tur riski 200 $, gun +300 degismedi. altin_en_yuksek_lot.py (200 $, 22 islem gunu): EN YUKSEK -8.0 / -8.6 $/gun, pencerelerin %72 / %86'si 20 $ altinda biter (ortanca 5. / 3. gun); surum 62 (0.15 lot) +0.95 / +2.68. 1 Ara 2026: 5 hizli +20 $, sonra -200 $, bot 71 $'da durdu. Hicbir lotta gunde +300 yok. Testerda 1:2000 secin. Magic 20261600. Sadece demo |
| 64 | `Experts/BTC_64_Altin_Uc_Kenar.mq5` | Kullanici: "gunluk kara ulasacak ultra hizli bot; cok profesyonel analiz, test et, en iyi sonucu bulana kadar durma". Yeni bot (sepet yok): 3 saatlik kenar, her islem stoplu, lot = bakiye x %1 / stop. K1 London momentum (NY 03:00-04:30 %0.05+ hareket yonunde, stop %0.4, NY 16:00 kapanir), K2 volatilite kirilimi (gun acilisi +- 0.25 x dunku aralik, stop 0.5 x aralik, NY 16:55), K3 Asya alisi (NY 18:30 al, stop %0.3, 3 saat). altin_pro_*.py: 966 ayar + LightGBM; dakika olcegindeki hizli stratejilerin hepsi 2025-26 eksi. 0.01 lot yil: +323 / +428 / +695 / +1202 / +2126 $. EA tekrari 200 $: 2022-24 -> 1362 $, 2025-26 -> 2838 $ (dusus %43-44); 1 Oca 2026 baslangic -> 107 $ (0.01 riski %10 sinirini asar, bot bekler); 500 $ ile 2024-07 sonrasi 24/24 kazancli. Gunde +300 $ yok (gun hedefi +300 aynen). Magic 20261611-13. Sadece demo |
| 65 | `Experts/BTC_65_Altin_Kirilim_200.mq5` | Kullanici: "gunluk en az 200 kazanacak, ona gore ayarla". Arastirma verisinin 2021-25 saati duzeltildi (altin_veri_utc.py); duzeltilmis taramada rastgele yonu 2022-24, 2025 ve 2026'da gecen tek kural gunluk volatilite kirilimi. Surum 64 iskeleti, yalniz K2 acik (gun acilisi +- 0.25 x dunku aralik, stop 0.5 x aralik, NY 16:55), K1/K3 kapali, gun hedefi +200 $, risk %2, broker seansi bitmeden 10 dk once kapanir. 0.01 lot yil: +17 / +75 / +321 / +230 / +2003 $. 200 $: 2022-24 -> 12 $, 2025-26 -> 2211 $, son 30 gun 200 -> 130 $; 1000 $: 2022-24 -> 1301, 2025-26 -> 4490 $ (12 gun +200). Gunde en az 200 $ hicbir ayarda yok (ortalama 200 $/gun icin 0.24-2.4 lot). Magic 20261622. Sadece demo |
| 66 | `Experts/BTC_66_Altin_Kirilim_Hizli.mq5` | Kullanici (surum 63 ekran goruntusuyle): "hizli islem bulmuyor; panel bu kadar uzun olmasin, dikkat ceken guzel bir panel olsun". Surum 65 kurali (gun acilisi +- 0.25 x dunku aralik, stop 0.5 x aralik, NY 16:55) + GEC BASLAYINCA HEMEN GIRIS: takildiginda bugun kirilim olmussa ilk kirilim yonunde hemen girer (NY 02:00'de islem basina 2022-24 +4.2, 2025 +12.1, 2026 +9.2 bp; rastgele -0.8 / +3.8 / -2.0). 0.01 lot riski siniri %40 (200 $'da islemli gun 2026'da %51 -> %86). Her gun TR 10:00'da 200 $: gunde +1.02 / +1.68 / +4.34 $, son 30 gun -1.86 $; +200 $ gun 5 yilda 1. Stop olunca ters islem ve ayni yone tekrar giris kaybetti, alinmadi. Yeni panel 272 x 276 (eski 300 x 396): buyuk gun K/Z, hedef cubugu, durum karti, AL / SAT seviye kartlari, grafikte seviye cizgileri. Magic 20261660. Sadece demo |
| 67 | `Experts/BTC_67_Altin_Tek_Lot.mq5` | Kullanici: surum 66 kazanci dusuk, "gerekirse tek islem 1 lot gireriz". Surum 66 yonu (gunluk kirilim + gec baslayinca hemen giris), gunde tek islem 1 lot, hedef +200 $ / stop -180 $ (1 lotta fiyat ~2 $ / ~1.8 $, spread dahil), NY 16:55 / seans sonu kapanis; teminat yetmezse lot bos teminatin %90'i. Her gun TR 10:00'da 200 $: +200 gun %44 / %43 / %46, -180 gun %56 / %57 / %54 (2022-24 / 2025 / 2026), gunde -13.5 / -16.9 / -5.0 $ panel spread, -21.1 / -32.4 / -23.9 $ zor spread; rastgele yon -14.6 / -17.7 / -16.0 $; sonuc ortanca 0-15 dk; son 30 gun +55 $/gun (21 gun). Yazi-tura + spread. Magic 20261670. Sadece demo |
| 68 | `Experts/BTC_68_Altin_Sifirla.mq5` | Kullanici: "hedefe ulasinca sifirlama tusu koy". Surum 67 + panelde SIFIRLA tusu (DURDUR / KAPAT yaninda; gun hedefi dolunca ya da gunun islemi bitince altin rengi yanar): onay sorar, bugunku sayac o andan baslar, gunun islem hakki geri gelir, bugun kirilim olduysa hemen ilk kirilim yonunde yeni 1 lot islem; acik islem varken calismaz; zaman terminal degiskeninde saklanir. altin_68_sifirla.py (her +200'den sonra SIFIRLA, panel spread): gunde -10.9 / -37.8 / -24.9 $ (yalniz 1. islem -13.5 / -16.9 / -4.9), +400 ve ustu gun %11 / %6 / %6; 2. islem islem basina -5.6 / -33.0 / -2.0 $. Magic 20261680. Sadece demo |
| 69 | `Experts/BTC_69_Altin_Koruma.mq5` | Kullanici: "hesap sifirlaniyor boyle" (surum 67/68: 1 lot, -180 $ stop; altin_69_koruma.py: her 22 gunluk pencerede 200 $ hesap 20 $ altina dustu). Surum 68 + lot risk payina gore: stop 0.5 x dunku aralik, lot = bakiye x %25 / stop riski (0.01 lot %25'i asarsa 0.01, %40'i asarsa o gun yok), hedef 2 x stop; SIFIRLA yalniz karli / basabas gunde. Her gun TR 10:00, 200 $ ustu cekilir: gunde +2.20 / +1.78 / +2.55 $ (2022-24 / 2025 / 2026), sifirlanan pencere %2.6 / %0 / %0, rastgele yon -0.24 / +0.48 / -0.32; +200 $ gun yok. Magic 20261690. Sadece demo |
| 70 | `Experts/BTC_70_Altin_Her_Gun.mq5` | Kullanici: "gene islem bulmuyor, cok bekliyor" (surum 69). Neden: genis aralikli gunde 0.01 lot %40'tan fazla risk -> o gun hic islem yok (2026'da 22 gunun ~8'i); kirilim TR 14:00'te gunlerin %83-93'unde olmus olur. Surum 69 + stop = en kisa (0.5 x aralik, 0.01 lotun bakiyenin %33'unu kaybettigi mesafe): gun atlanmaz. InpEnterNow (kirilim yoksa hemen) var ama kapali. altin_70_hemen.py (5 takilma saati ort.): gunde +1.95 / +1.71 / +4.17 $, 22 gunde islem 21.1 / 20.4 / 20.0 (surum 69: 21.1 / 17.9 / 14.3), sifirlanan pencere %0; hemen gir +1.64 / +1.17 / +3.26, son 30 gun -0.94. Magic 20261700. Sadece demo |
| 71 | `Experts/BTC_71_Altin_Elli_Islem.mq5` | Kullanici: "gunde en az 50 saglam islem kovalamali". Kirilim yonunde art arda islem: ayni anda tek, 0.01 lot, stop = dunku aralik / 20, hedef 2 x stop, sonraki islem yeni M1 mumunda; gun zarari bakiyenin %33'u -> o gun durur. altin_71_elli.py: gunde 50+ islem acan HER ayar her donemde eksi (islem basina ~-0.09 $). Bu ayar gunde 74 / 70 / 56 islem, -5.78 / -8.36 / -3.19 $ (2022-24 / 2025 / 2026), son 30 gun 48 islem -5.45 $; zor spread -13 / -20 / -14 $; eksi gun %56-67, en kotu gun -79 $. Magic 20261710. Sadece demo; surum 70 testte arti |
| 72 | `Experts/BTC_72_Altin_Video_Sepet.mq5` | Kullanicinin videosu (TikTok "gold scalper bot", bakiye 5.49 -> 684.72 $ ~4 dakikada): "boyle bot lazim, banko kazandiran". Videodaki kural: ayni yonde cok emirli sepet, toplam lot bakiyeyle buyur (~1 lot / 100-200 $), sepet bakiyeyi ~ikiye katlayinca kapanir, stop yok (361 $'da sepet -227 $). Surum 72: 10 emir, 1 lot / 200 $, hedef %100, stop %100, yon kirilim. altin_72_video.py: 5.49 -> 684.72 $ denemelerin %0-2'si; sepet kazanma ~%45-48 (rastgele yon ayni); 200 $ ile gunde -6.70 / -47.84 / -6.52 $, +200 gun %37 / %30 / %38, 200 $ giden gun %63 / %70 / %62; 240 ayarin 0'i her donemde arti. Surum 67 ile ayni is. Magic 20261720. Sadece demo |
| 73 | `Experts/BTC_73_Altin_Video_Birebir.mq5` | Kullanici: "kar edecek oyle aynisini yap botun". Surum 72 + emirler sepete videodaki gibi tek tek eklenir (InpAddEverySec 2 sn, 10 emre kadar, ayni hedef / stop fiyati); InpDailyTarget 0 = videodaki gibi durmadan katlar (varsayilan 200). altin_73_birebir.py: durmadan katlarsa gunlerin %99.9-100'unde ayni gun bakiye sifirlanir (ortalama 1.9 sepet); gun icinde bir an 800+ $ %14-17, 3200+ $ %2-4; 22 gun katlama %96-99 sifirlanir, 10 000 $ %0-1.2. +200'de durursa surum 72 ile ayni (+200 gun %30-38, 200 $ giden gun %62-70). Magic 20261730. Sadece demo |
| 74 | `Experts/BTC_74_Altin_Kazanan_Sepet.mq5` | Kullanici: "kaybediyor, bu kazanani yap" (surum 72-73). Video kuralinin arti ayari yok; testte arti kalan tek kural surum 70 (gunun ilk kirilimi, gunde tek islem, stop 0.5 x aralik / en cok %33, hedef 2 x stop, risk %25). Surum 74 bu kurali videodaki gibi en cok 10 emirli sepetle, emirleri 1 sn arayla ekleyerek acar; toplam lot surum 70 ile ayni, sonuc ayni: gunde +1.95 / +1.71 / +4.17 $ (200 $ ustu her gun cekilirse). altin_74_kazanan.py: para cekmeden katlanirsa 200 $ -> 17 / 17 / 102 $ (2022-24 / 2025 / 2026), ay basi 200 $ ile ortanca ay sonu 174-183 $. Magic 20261740. Sadece demo |
| 75 | `Experts/BTC_75_Altin_Profesyonel.mq5` | Kullanici: "profesyonel calis biraz". altin_75_pro.py (secim yalniz 2022-24): kirilim etkisi gercek ama kucuk (9 600 ayarin %48'i uc donemde de arti, sans %12.5), walk-forward ile ayar secmek sabit kuraldan iyi degil, seans acilis kirilimlari sans duzeyi. 2022-24 ortalamasina gore: giris TR 10:00'dan sonra, K 0.3, stop 0.75 x aralik, hedef yok (TR 00:55 kapanir), risk %5 (Kelly %5-9; %25-33 risk bakiyeyi eritir). 0.01 lotta gunde +0.64 / +2.32 / +6.56 $ (2022-24 / 2025 / 2026; S74 +0.43 / -1.07 / +7.41), son 30 gun +7.46. 200 $ gunluk duzen (EA'nin %5 riski) +0.51 / +2.77 / +5.40 $/gun, bakiyenin bir ara 50 $'a indigi 22 gunluk pencere %2 / %16 / %57, +200 gun yok. Magic 20261750. Sadece demo |
| 76 | `Experts/BTC_76_Altin_Kar_Sonrasi.mq5` | Kullanici: "4 dk beklesin kar sonrasi adam akilli isleme girsin". Surum 75 + hedef 1.5 x stop; sepet karla kapaninca 4 dk bekler, kirilim hala gecerliyse (fiyat ayni seviyenin otesinde) ayni yonde yeni sepet; zararla kapaninca o gun biter; gunde en cok 5 sepet. altin_76_kar_sonrasi.py: hedef 1.5 2022-24'te en iyisi, yeniden giris kurali ve gunluk sinir farki 0.01 $'dan az; 0.01 lotta gunde +0.73 / +1.82 / +6.00 $ (S75 +0.64 / +2.32 / +6.56), son 30 gun +7.16; hedef gunlerin ~%11'inde, gunde 1.04 islem. 200 $ gunluk duzen +0.59 / +2.28 / +4.60 $/gun, 50 $'a inen pencere %1.5 / %16 / %50. Magic 20261760. Sadece demo |
| 77 | `Experts/BTC_77_Altin_Gunluk_1000.mq5` | Kullanici: "gunluk bu kadar hizli bir bota en az 1000 dolar kazanmali". 200 $ ile +1000 $ = bakiyenin 5 kati: gunde tek sepet, hedef +1000 $, stop -190 $ (bakiyenin tamami), lot = 1000 $ / (0.25 x dunku aralik), surum 75 girisi. altin_77_gunluk_1000.py (2022-26, her gun 200 $): +1000 gunu %14 (ayda ~3), 200 $ kaybi %79 (ayda ~17), gunde -5.9 $ (2022-24 -11.5 / 2025 +9.2 / 2026 -4.2 / son 30 gun +95), 22 gunluk ay net medyan -286 $, aylarin %59'u eksi; rastgele yuruyus beklentisi (%16, ortalama ~0) ile ayni. Ortalamasi en iyi `InpFixedLot` 0.10: gunde +8 $, +1000 gunu %1, 200 $ kaybi %30. Gunde ortalama 1000 $ icin ~1.5-4.7 lot, ~220 000 $ sermaye. Magic 20261770. Sadece demo, gercek parayla kumar |
| 78 | `Experts/BTC_78_Altin_1_Saat.mq5` | Kullanici: "200 dolar kasayla adamlar 1 saat demeden 1000 dolara ulasiyor ... ver es". Eklenince hemen girer (TR 10:00-22:00), yon fiyat gun acilisinin ustu AL / alti SAT, en buyuk lot (~1 lot), hedef +1000 $, stop -190 $, 60 dk icinde gelmezse kapanir, gunde tek sepet. altin_78_bir_saat.py (2022-26 x 13 eklenme saati): deneme basina -12.0 $, +1000 %8.7, 200 $ kaybi %76, 1 saat dolunca kapanan %15 (ort +303 $); rastgele yon -16.2 $, +1000 %8.4; yon kurallari arasi fark sans duzeyinde. 22 gunluk ay net medyan -514 $, aylarin %62'si eksi. Magic 20261780. Sadece demo, gercek parayla kumar |

## 1 - BTC Breakout Scalper EA

`Experts/BTC_01_Breakout_Scalper.mq5` — referans videodaki (BTCUSD,
0.10 lot, ayni anda 3-6 BUY pozisyonu, her biri ~+3.5 $ TP ile kapanan)
cok islemli scalper'in tekrari.

- Son `InpLookbackSec` (20) saniyenin tick tepesi/dibi `InpBreakoutPrice`
  kadar kirilinca giris; EMA(50, M1) trend filtresi yonunde.
- Ayni anda en fazla `InpMaxPositions` (6) pozisyon, girisler arasi en
  az `InpMinGapPrice` (2 $), islemler arasi `InpCooldownSec` (3 sn).
- Her pozisyonda sabit TP `InpTPPrice` (35 $ fiyat = 0.10 lotta ~3.5 $)
  ve guvenlik SL `InpSLPrice` (60 $ fiyat).
- Sepet stopu: toplam floating zarar bakiyenin `InpBasketMaxLossPct`
  (%30) seviyesine gelirse hepsi kapanir; marjin seviyesi
  `InpMinMarginLevel` (%300) altina dusecekse yeni islem acilmaz.
- `InpDirection = Sadece BUY` videodaki davranisin birebir aynisidir.
- Grafikte durum: Scanning / Checking for breakouts / Found entry / Running.

**v1.2.0 (panel):** grafikte koyu temali panel - durum (renkli),
bakiye/varlik/teminat/marjin seviyesi/kaldirac, acik pozisyon slotlari,
anlik ve gunluk K/Z, gunluk islem sayisi ve kazanma orani, spread, EMA
trendi; DURDUR/BASLAT ve HEPSINI KAPAT dugmeleri. `InpShowPanel`,
`InpPanelX/Y`, `InpStyleChart` ile ayarlanir.

**v1.1.0 (hata duzeltmeleri):** eski MT5 build'lerinde hata veren
`input group` / `ArrayRemove` / `#property strict` kaldirildi; mesafeler
fiyata gore otomatik olceklenir (`InpAutoScale`, BTC disi grafikte
"invalid stops" vermez); netting hesapta durmaz, tek pozisyonla calisir;
doldurma modu, stops/freeze level, lot adimi ve marjin emirden once
kontrol edilir; emir hatasindan sonra 10 sn beklenir.

**Kaldirac (1:2000) broker'da hesap acilirken secilir, EA degistiremez.**
Yuksek kaldirac sadece marjini kucultur; 50 $ hesapta 0.10 lot BTC ile
6 pozisyon acikken ~80 $'lik dusus hesabi siler. Hedging hesap gerekir.
Once demoda ve "Every tick based on real ticks" backtest ile deneyin.

### Test sonucu (gercek BTC verisi, 10 Kas - 9 Ara 2026)

MT5 Strategy Tester bulut ortaminda calismadigi icin (terminalin kopya
korumasi sanal makinede acilmayi reddediyor), EA mantigi
`Tools/btc_breakout_sim.py` ile Binance'in 1 saniyelik BTCUSDT verisinde
(2.592.000 saniye) birebir simule edildi: alis ask'tan, TP/SL bid'den,
spread 15 $, 50 $ bakiye, 1:2000, %50 stop-out.

| Senaryo | Son bakiye | Islem | Kazanma % | Max DD |
|---|---|---|---|---|
| Videodaki gibi (sadece BUY, 0.10) | 2.14 $ | 17 | 29 | %96 |
| Varsayilan (Auto + EMA, 0.10) | 2.61 $ | 54 | 48 | %95 |
| Auto, 0.02 lot | 0.07 $ (bitti) | 294 | 53 | %100 |
| Auto, 0.10, spread 8 $ | 0.56 $ (bitti) | 61 | 51 | %99 |

Hesap her senaryoda 2-3 gun icinde bitiyor. `Tools/btc_breakout_grid.py`
ile 48 ayar kombinasyonu (TP 20/35/80, SL 60/150, pencere 20/120 sn,
Auto/BUY, spread 5/15 $) ilk 15 gun / son 15 gun ayri test edildi:
**48'in 48'i de iki donemde de zararda.** Islem basina ortalama kazanc
spread'den kucuk; yani stratejinin bir avantaji yok, bol islem sadece
spread odemek demek. Gercek parayla kullanmayin.

**Neden islem acmiyor:** kirilim olcusu son `InpLookbackSec` saniyenin tick
tepesine son tick dahil ediliyor; `bid > tepe + InpBreakoutPrice` olmasi icin
TEK bir tick'in o ana kadarki tepeyi 1 $'dan fazla asmasi gerekir. Exness
BTC tick'leri genelde 1 $'dan kucuk adimlarla ilerledigi icin bu nadiren olur
(hata v1.0.0'dan beri vardi; 1 sn'lik mum simulasyonu bunu gostermedi).
Strateji testte zarar ettigi icin duzeltilmedi; yerine M1 botu yazildi.

Tekrar calistirmak icin: `python3 Tools/btc_breakout_sim.py "veri/*.zip" '{"test":{}}' .`
(veri: data.binance.vision -> spot/daily/klines/BTCUSDT/1s).

## 2 - BTC Trend Breakout EA (test edilmis strateji)

`Experts/BTC_02_Trend_Breakout_H1.mq5` — "kazanan bot" arastirmasinin
sonucu. Scalper'lar spread yuzunden kaybettigi icin daha seyrek ama
buyuk hareketleri yakalayan bir trend takipcisi.

**Kural (H1, kapanmis mum):** kapanis Bollinger(50, 2.5) ust bandinin
ustundeyse BUY, alt bandinin altindaysa SELL. Stop = 1.5 x ATR(14).
TP yok; kapanis orta bandin (SMA50) karsi tarafina gecince cikis. Tek
pozisyon, lot = bakiye x `InpRiskPct` / stop riski (varsayilan %1).
Panelde durum, pozisyon, bantlar, ATR, gunluk/toplam K/Z; DURDUR ve
POZISYONU KAPAT dugmeleri; bant seviyeleri grafikte cizilir.

**Nasil secildi** (`Tools/research/`): Binance 1m BTCUSDT, Ocak 2022 -
Kasim 2026. 4 strateji ailesinde (Donchian, EMA kesisimi, RSI2 ortalamaya
donus, Bollinger kirilimi) 540 ayar; spread %0.02 + gunluk %0.03 tutma
maliyeti. Ayarlar sadece egitim doneminde secildi, sonra hic gormedigi
donemlerde sinandi. MT5'in iBands/iATR hesabiyla:

| Donem | Islem | Kazanma % | PF | Toplam R | Max DD (R) |
|---|---|---|---|---|---|
| Egitim 2022-01 - 2024-06 | 359 | 26 | 1.75 | +190 | 29 |
| Dogrulama 2024-07 - 2025-08 | 177 | 23 | 1.13 | +17.5 | 37.5 |
| Son sinav 2025-09 - 2026-11 | 174 | 21 | 1.51 | +68 | 23 |

Kontroller: rastgele giris sinyalleri PF ~1.0 verir (motorda gelecege
bakma yok); komsu ayarlarin neredeyse tamami uc donemde de karli; spread
4 kat, swap 3 kat artirilinca hala karli; 2022-2026 her yil karli.

Dolar simulasyonu (min lot 0.01, %1 risk): 1000 $ 2022 basinda baslasa
~8 800 $, max dusus %33; 2026 basinda baslasa ~1 260 $, max dusus %16.
**156 $ gibi kucuk bakiyede** min lot (0.01) zorunlu riski ~%4'e cikarir;
simulasyonda %40-65 dusus goruldu. En az ~500 $ onerilir.

![Bakiye egrisi](docs/trend_equity.png)

**Gercekci beklenti:** islemlerin ~%75'i kucuk zararla kapanir, kar az
sayidaki buyuk trendden gelir; ust uste 10-15 zarar normaldir. Haftada
~3 islem. Gecmis sonuc gelecegi garanti etmez - once demoda en az birkac
hafta calistirin.

### "Videodaki hizda" kazanmak mumkun mu? (`Tools/research/speed.py`)

Videodaki buyume 50 $ -> 700 $ (14 kat) dakikalar icinde. Ayni trend
botu, 156 $ baslangicla ve farkli risk yuzdeleriyle 1 yillik
simulasyonda (islem sirasi 5000 kez karistirilarak):

| Islem basina risk | 1 yilda 14 kat olma sansi | Hesabin %90'ini kaybetme sansi | Medyan sonuc |
|---|---|---|---|
| %1 | %0.1 | %17 | 464 $ |
| %2 | %2.8 | %17 | 445 $ |
| %5 | %18 | %19 | 324 $ |
| %10 | %27 | %41 | 107 $ |
| %20 | %19 | %88 | 13 $ |
| %30 | %13 | %99 | 13 $ |

Riski buyutmek hizi degil, batma olasiligini artirir; %10'un ustunde
medyan sonuc zarardir. 14 kat bile en iyi durumda dakikalar degil
aylar surer. (156 $'da %1-2 riskte bile batma sansinin %17 olmasi
BTC min lotu 0.01 yuzundendir: gercek risk ~%4'tur.)

## 3 - BTC M1 Trend Scalper EA (hizli bot)

`Experts/BTC_03_M1_Trend_Scalper.mq5` — M1'de calisan, gunde ~9
islem acan bot. M1 arastirmasinin (`Tools/research/m1search.py`, 1638
test) en iyi sonucu.

**Kural:** yon H1 trend rejiminden gelir (H1 kapanisi Bollinger(50, 2.5)
ust bandini kirinca YUKARI, SMA50'nin altina inince biter; alt bant icin
tersi). YUKARI rejimde M1 kapanisi son 30 M1 mumunun en yuksegini
gecerse BUY, ASAGI rejimde son 30 mumun en dusugunun altinda kapanirsa
SELL. Ilk stop 4 x ATR(M1, 14), ardindan girisden beri en iyi M1
kapanisinin 4 x ATR gerisinden iz suren stop. TP yok, tek pozisyon, ters
sinyalde kapanir. Rejim YOK iken islem acmaz (panel "H1 trend yok" der).

**Spread korumasi:** spread + komisyon fiyatin `InpMaxCostPct` (%0.010,
BTC 60 000 $'da ~6 $) degerini asarsa giris yapilmaz ve panel
"Spread yuksek" yazar. `InpMaxCostPct = 0` sinirsiz yapar (sadece
demoda denemek icin; asagidaki tabloya gore yuksek spread'de zarar eder).
Raw/Zero hesapta komisyonu `InpCommissionLot` ile girin.

**Test** (Binance 1m BTCUSDT, sinyal M1 kapanisinda, giris sonraki M1
acilisinda, stop once kontrol edilir, gunluk %0.03 tutma maliyeti):

| Donem | Gunde islem | Kazanma % | PF | Toplam R | Max DD (R) |
|---|---|---|---|---|---|
| Egitim 2022-01 - 2024-06 | 8.5 | 34 | 1.10 | +327 | 78 |
| Dogrulama 2024-07 - 2025-08 | 9.7 | 35 | 1.06 | +102 | 85 |
| Son sinav 2025-09 - 2026-11 | 8.8 | 34 | 1.11 | +186 | 69 |

(spread %0.01). Komsu ayarlar (pencere 20-60, stop 3-6 ATR) uc donemde
de karli; 2022-2026 her yil karli. **Ama kenar cok ince, sonuc tamamen
spread'e bagli:**

| Toplam maliyet (fiyatin %'si) | ~$ (BTC 60k) | Tum donem PF |
|---|---|---|
| %0.005 | 3 $ | 1.19 |
| %0.010 | 6 $ | 1.09 |
| %0.013 | 8 $ | 1.04 |
| %0.015 | 9 $ | 1.00 |
| %0.020 | 12 $ | 0.93 (zarar) |
| %0.030 | 18 $ | ~0.79 (hizli zarar) |

%0.02 ve %0.03 spread'de 546 M1 ayarinin hicbiri egitim doneminde bile
karli degil; yani M1'de "cok islem + kar" sadece dusuk maliyetli hesapta
mumkun.

Dolar simulasyonu (156 $, %1 risk, min lot 0.01, spread %0.01):
2022 basindan ~5 500 $, ama max dusus %71. Baslangica gore: 2025 basi ->
364 $ (dusus %80), 2025-09 -> 548 $ (%45), 2026 basi -> 146 $ (%64).
Uzun zarar serileri normaldir. H1 trend botu maliyete cok daha
dayaniklidir (%0.08'e kadar karli) ve daha az dalgalanir.

## 4 - BTC Akilli Bot

`Experts/BTC_04_Akilli_Bot.mq5` — 1 ile 3 arasindaki botlarin dersleriyle
yapildi: M1 cok spread'e duyarli, H1 cok seyrek. Arada M15'te normal
(yuksek) spread'e dayanikli ve her gun islem acan bir trend botu.

**Kural:** yon kapanmis H1 mumundan: H1 kapanis EMA(50) ustundeyse
sadece BUY, altindaysa sadece SELL. M15 kapanisi onceki 40 M15 mumunun
en yuksegini gecerse BUY (trend asagiyken en dusugun altina inerse
SELL). Ilk stop 3 x ATR(M15, 14), sonra girisden beri en iyi M15
kapanisinin 6 x ATR gerisinden iz suren stop. TP yok, tek pozisyon,
ters sinyalde kapanir. Bot M15 ve H1 verisini kendisi okur; M1 dahil
her grafige takilabilir. Spread + komisyon fiyatin %0.06'sini (~36 $)
asarsa giris yapmaz (`InpMaxCostPct`, 0 = sinirsiz).

**Nasil secildi** (`Tools/research/mtfsearch.py`, `mtfrobust.py`,
`mtfcheck.py`): M5/M15/M30'da 4 aile (Donchian, Bollinger kirilimi,
trend yonunde geri cekilme, EMA kesisimi), 3 maliyet seviyesi, 2160 test;
sonra Donchian ailesinde 240 ayarlik ince arama. M5'te %0.02 ve ustu
maliyette hicbir ayar karli degil. M15 + H1 EMA filtresinde 60 ayarin
54'u %0.03 maliyette uc donemde de karli (genis bir plato); bot bu
platonun ortasindaki ayari kullanir.

Maliyet %0.03 (~18 $ spread) ile:

| Donem | Islem | Kazanma % | PF | Toplam R | Max DD (R) |
|---|---|---|---|---|---|
| Egitim 2022-01 - 2024-06 | 1055 | 29 | 1.14 | +96 | 64 |
| Dogrulama 2024-07 - 2025-08 | 538 | 32 | 1.23 | +73 | 26 |
| Son sinav 2025-09 - 2026-11 | 570 | 29 | 1.14 | +50 | 30 |

Yillar: 2022 PF 1.12, 2023 1.15, 2024 1.26, 2025 1.08, 2026 1.22 (hepsi
karli). Maliyet stresi (tum donem PF): %0.01 -> 1.22, %0.02 -> 1.19,
%0.03 -> 1.17, %0.04 -> 1.14, %0.05 -> 1.11, %0.06 -> 1.09, %0.08 -> 1.04.
Ayni sayida rastgele giris ayni stoplarla PF 0.92 (20 denemenin en iyisi
1.01) verir; yani kar giris kuralindan geliyor.

**Dolar simulasyonu** (min lot 0.01, %1 risk, min lot riski en fazla %5,
maliyet %0.03): 156 $ ile 2026 basindan -> 333 $ (max dusus %41),
2025-09'dan -> 232 $ (%56), 2025 basindan -> 276 $ (%52). 1000 $ ile
2026 basindan -> 1 375 $ (%23). 156 $'da 0.01 lot zorunlu oldugu icin
islem basina gercek risk ~%3.6 (medyan stop ~560 $); stop %5'ten
buyukse o islem atlanir ve panel "Bakiye dusuk" yazar. ~500 $ ve ustu
bakiye cok daha rahat calisir.

**Beklenti:** islemlerin ~%70'i kucuk zararla kapanir, kar az sayidaki
buyuk trendden gelir; ust uste 8-12 zarar normaldir. Gecmis sonuc
gelecegi garanti etmez.

## 5 - BTC Hizli Bot (istek uzerine, testte zarar)

`Experts/BTC_05_Hizli_Bot.mq5` — "cok islem, en fazla 5 dk islemsiz, iki
yon" istegi icin. Pozisyon yoksa her M1 mumunda kapanmis H1 mumunun
EMA(50)'ye gore yonunde hemen girer; stop 2 x ATR(M1), iz suren stop
3 x ATR; H1 yonu donunce kapatir ve ters yone gecer. Gunde ~100-110
islem, bot neredeyse hep pozisyondadir. Sabit lot (`InpLot` 0.01),
gunluk zarar limiti (`InpDailyLossPct` %10, gun basi bakiyeye gore;
asilinca o gun yeni islem yok) ve spread limiti (`InpMaxCostPct` %0.015).

**Test** (`Tools/research/hfsearch.py`, `hfsearch2.py`): surekli islem
acan 729 ayar (6 yon filtresi, stop/TP/sure/iz kombinasyonlari, 3 maliyet)
denendi. **Hicbiri %0.013 maliyette (Exness demoda gorulen 6.4 $ spread)
egitim doneminde karli degil.** En az kaybeden bu ayar: PF egitim 0.91,
dogrulama 0.97, son donem 0.92. 0.01 lotla 2026'da ortalama gunluk
sonuc yaklasik -0.05 $ ile -0.16 $ arasi ama cok dalgali (bazi
baslangiclarda hesap 1 gunde yariya indi). %0.010'da yaklasik basa bas,
%0.020'de gunde ~6 $ zarar. Gunluk zarar limiti testte yoktu; sadece
koruma icindir. Bol islem = bol spread odemek; kazanan bot 4'tur.

## Yon testi: cift yon mu, tek yon mu, hedge mi? (`Tools/research/dirtest.py`)

Sabit 0.01 lot, $ cinsinden toplam (maliyet %0.013 = Exness demoda gorulen
~6.4 $ spread). Hedge = alis ve satis stratejisi ayni anda, ayri pozisyonlar.

**Bot 4 (M15):**

| Mod | 2022-24 | 2024-25 | 2025-26 | Yillar (2022..2026) |
|---|---|---|---|---|
| Cift yon + H1 trend filtresi (SURUM 4) | +58 $ | +131 $ | +129 $ | -36 / +136 / +70 / +31 / +117 |
| Sadece alis + trend | +154 $ | +55 $ | -228 $ | -55 / +174 / +130 / -186 / -81 |
| Sadece satis + trend | -80 $ | +74 $ | +356 $ | +25 / -37 / -50 / +214 / +198 |
| Cift yon, filtresiz | -87 $ | -243 $ | +109 $ | |
| Hedge (alis+satis ayni anda) | -16 $ | -202 $ | +89 $ | |

**Bot 5 (surekli M1):** cift yon -580 / -145 / -73 $; sadece alis -401 / +109 / -381 $;
sadece satis -167 / -67 / +309 $; videodaki gibi hep alis -959 / +207 / -882 $;
hedge -1446 / +186 / -464 $. %0.02 maliyette butun modlar her donemde zararda.

Sonuc: en tutarlisi **cift yon + trend filtresi** (botlar 4 ve 5 zaten
boyle). Tek yon, piyasanin aylarca hangi yone gidecegini dogru tahmin
etmeye baglidir: sadece alis 2023-24 yukselisinde kazandi, 2025-26'da
kaybetti; sadece satis tersi. Hedge en kotusu: iki kat spread oder, iki
taraf birbirini goturur. Bot 5'te tek yonun daha az kaybetmesi daha
iyi oldugundan degil, yarisi kadar islem acip yarisi kadar spread
odedigindendir. Videodaki "hep alis" en cok kaybeden moddur.

## 6 - BTC Stopsuz Hedge ("hep karla kapansin" istegi)

`Experts/BTC_06_Stopsuz_Hedge.mq5` — her zaman 1 alis + 1 satis (0.01)
acik tutar, stop yok, her pozisyonda sadece TP (`InpTPPrice` 300 $ fiyat
= +3 $). TP olunca ayni yonde yenisi acilir. Hedge hesap ister. Grid /
ek pozisyon yok. Panel bakiye ile birlikte VARLIK, acik pozisyon K/Z ve
"gercek sonuc" (varlik - ilk kurulumdaki varlik) gosterir.

**Test** (`Tools/research/tponly.py`, `tponly2.py`; 1m veri, 2022-2026
her ay basindan 56 baslangic, 124.82 $, spread %0.013, gunluk swap %0.03):

| Mod | TP | 90 gunde kapanan islem | Bakiye artisi | VARLIK 90. gun (medyan) | Baslangicin ustunde | Batan |
|---|---|---|---|---|---|---|
| 1 alis + 1 satis (SURUM 6) | 300 $ | 73 (hepsi karli) | +180 $ | 89 $ | %2 | %0 |
| 1 alis + 1 satis | 1000 $ | 22 (hepsi karli) | +182 $ | 93 $ | %2 | %0 |
| Grid (1000 $ adimla ek pozisyon) | 300 $ | 70 (hepsi karli) | +192 $ | 0 $ | %9 | %91 |

Kapanan her islem karli ve bakiye artar, ama fiyat bir yone gidince
ters taraftaki pozisyon acik zarar biriktirir: alis ile satis
birbirini dengeler, varlik yerinde sayar ve spread + swap kadar erir.
Swap'siz hesapta varlik medyani ~118-124 $ (yine hafif zarar). Zarar
gizlenir, kaybolmaz. Grid'li versiyon 90 gunde %84-91 oraninda batti.

## "Hizli hareket gelince o yone gir, kar al cik" testi (`Tools/research/burst.py`)

1 saniyelik veri (30 gun; son L sn'de D $ hareket -> o yone gir, TP/SL $,
en fazla H sn) 256 ayar ve 1 dakikalik veri (2022-2026; son k mumda
m x ATR hareket -> o yone gir, TP/SL ATR, H1 trend filtreli/filtresiz)
216 ayar, spread %0.0136 (47 000 $'da 6.4 $):

- 1 sn: egitimde karli 0/256. TP = SL iken kazanma orani %49-51: hizli
  hareketten sonraki hareket yazi-tura; spread ile zarar.
- 1 dk: egitimde karli 0/216 (en iyi PF 0.76).

Lot buyutmek kazanma oranini degistirmez, zarari carpar: en iyi 1 sn
ayari 0.01 lotla son 15 gunde -68 $; 0.10 lotla -680 $ olurdu.
Trend takibi M15/H1 olceginde ve kazananlari kosturunca ise yariyor
(bot 4); saniyeler olceginde ve kucuk TP ile yaramiyor.

## 7 - BTC Trend Momentum

`Experts/BTC_07_Trend_Momentum.mq5` — "yukselis gelince hizli girip kar al
cik; buy ise buy, sell ise sell" istegi uzerine arastirildi. Saniye ve
dakika olceginde ise yaramadi (yukaridaki test). Ise yarayan hali: kapanan
**M15 mumu** son 30 gunun normal M15 hareketinin 3 katindan buyukse o yone
girip 1 saat tutmak. Bu, surum 4'un trend kuraliyla AYRI pozisyon olarak
birlesti (iki ayri magic: `InpMagic` ve `InpMagic+1`, Hedge hesap gerekir).

**A) Trend:** surum 4 ile ayni (H1 EMA50 yonu, M15 40 mum kirilimi, stop
3 x ATR, iz suren stop 6 x ATR).
**B) Hizli hareket:** son M15 getirisi > 3 x (30 gunluk M15 standart
sapmasi) -> o yone gir; stop 2 x ATR(M15); 4 mum (1 saat) sonra ya da ters
hizli harekette kapat. Martingale / grid / lot ekleme yok. Lot risk bazli
(%1, min lot riski en fazla %8).

### Test (`Tools/research/research2.py`, `research3.py`, `combo.py`, `combo2.py`, `final7.py`)

Binance BTCUSDT 1 dk 2022-2026, giris sonraki mum acilisinda, maliyet
%0.0136 (47 000 $'da 6.4 $ spread) + gunluk %0.03 swap. 0.01 lot ile $:

| | 2022-01 - 2024-06 | 2024-07 - 2025-08 | 2025-09 - 2026-11 | Yillar 2022..2026 |
|---|---|---|---|---|
| A trend (surum 4) | +56 $ | +129 $ | +126 $ | -37 / +136 / +68 / +28 / +116 |
| B hizli hareket | +162 $ | +201 $ | +72 $ | +75 / -8 / +282 / +41 / +45 |
| **Surum 7 = A + B** | **+218 $** | **+329 $** | **+198 $** | **+39 / +127 / +349 / +69 / +160** |

- B: M15'te 36 ayardan 35'i, H1'de 48 ayardan 45'i uc donemde de karli;
  ayni sikliktaki rastgele girisler PF 0.93, strateji 1.10.
- Maliyet stresi: %0.03'te (+94 / +177 / +35 $) hala karli, %0.05'te
  zarar. Bu yuzden `InpMaxCostPct` = 0.030: spread %0.03'u gecince yeni
  islem acilmaz.
- 124.82 $ ile hesap simulasyonu (%1 risk, cap %8):

| Baslangic | Surum 4 | Surum 7 | Surum 7 en buyuk dusus |
|---|---|---|---|
| 2022-01 | 443 $ | 1073 $ | %64 |
| 2025-09 | 311 $ | 381 $ | %50 |
| 2026-01 | 297 $ | 309 $ | %49 |
| 2026-06 | 78 $ | 151 $ | %72 |

Kucuk hesapta min lot (0.01) bile islem basina %3-5 risk demek; bu yuzden
dususler buyuk. Sadece demo.

### Arastirilip ELENENLER (`research2.py`, `research3.py`)

- Gun ici momentum (gunun ilk saatleri -> son saat; Shen, Urquhart & Wang
  2022): bu veride tutarli kenar yok.
- Saatlik buyuk hareketin tersine islem (1-4 saatlik geri donus; De
  Nicola 2021): zarar. Ayni hareketin YONUNDE islem karli (B'nin temeli).
- Seans/saat filtresi (M1, en hareketli saatler): 128 ayarin hepsi zarar.
- Kazanana lot ekleme (piramit, +1R'de 0.01 ek): sadece +1R'de ekleme
  iyi; 0.5 / 0.75 / 1.5 / 2R'de 2024-25 zarar. Saglam degil, konmadi.

Kaynaklar: https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/ ,
https://ledger.pitt.edu/ojs/ledger/article/download/213/212/1232 ,
https://arxiv.org/pdf/2109.12142v1 ,
https://link.springer.com/article/10.1007/s11408-025-00474-9

## 8 - BTC Gunluk Hedef ("200 $ ile gunde en az 400 $" istegi)

`Experts/BTC_08_Gunluk_Hedef.mq5` — kurallar surum 7 ile ayni. Farklar:
`InpFixedLot` (sabit lot, varsayilan 0.80; 0 = surum 7 gibi risk bazli),
`InpDailyTarget` (varsayilan 400 $: varlik gun basina gore +400 $ olunca
botun tum pozisyonlari kapanir, ertesi sabaha kadar yeni islem yok) ve
`InpDayStartHour` (gun baslangici, sunucu saati; Exness UTC, 5 = TR 08:00).

### Test (`Tools/research/gunluk500.py`, `gunluk400.py`, `gunluk500_rastgele.py`)

Her gun ayri deneme: sabah 200 $, fazlasi cekilir / eksigi eklenir. Her
15 dk mumda acik pozisyonlarin en kotu fiyatiyla varlik hesaplanir;
0'a inerse hesap biter (stop out). 2022-01 - 2026-11, spread %0.0136:

| Lot | +400 $ olan gun | 200 $ giden gun | Rastgele giris (+400 / 200 giden) |
|---|---|---|---|
| 0.20 | %11 | %14 | %5 / %13 |
| 0.40 | %20 | %35 | %13 / %38 |
| 0.80 | %24 | %55 | %21 / %60 |
| 1.50 | %22 | %65 | %23 / %70 |
| 3.00 | %18 | %72 | %23 / %75 |

- Teori: adil bir oyunda 200 $'in ayni gun 600 $ olma sansi en fazla
  200/600 = %33. Botun kenari kucuk; bu lotlarda sonucu sans belirler
  (0.80 lotta 8 rastgele deneme 15 ayda -15 330 $ ile +21 187 $ arasi).
- 0.80 lotta fiyatin ~250 $ (%0.5) ters gitmesi 200 $'i bitirir; botun
  stopu (~600 $) uzakta oldugu icin hesap stoptan once biter.
- Hic batmayan duzenli ayar 0.05 lot: gunde ortalama ~2 $.

## 9 - BTC Hedef Avcisi ("hedefe elinden geldigince ulastir" istegi)

`Experts/BTC_09_Hedef_Avcisi.mq5` — gunde TEK islem ("cesur oyun"). Gun
basinda (sunucu saati `InpDayStartHour`, Exness UTC 5 = TR 08:00) varlik
kaydedilir. Surum 7'nin ilk sinyali beklenir (M15 trend kirilimi ya da
M15 hizli hareket); `InpWaitHours` (3) saat icinde sinyal yoksa H1 trend
yonunde girilir. Stop fiyatin %0.5'i uzakta; lot, stopta kasanin tamami
(eksi `InpReserveUSD`) gidecek kadar; TP tam kalan hedefte (+400 $).
TP ya da stop olunca o gun biter; gun biterken acik islem kapanir.
Martingale / grid / ek islem yok.

Neden tek atis: adil bir oyunda 200 $'in ayni gun 600 $ olma sansi hangi
yontemle olursa olsun en fazla 200/600 = %33. Her ek islem spread oder ve
bu sansi dusurur.

### Test (`Tools/research/hedef_cesur.py`, `hedef_cesur2.py`)

Binance 1 dk 2022-02 - 2026-11 (1763 gun), her gun 200 $, spread %0.0136:

| Yontem | +400 $ olan gun | 200 $ giden gun | Arada kalan |
|---|---|---|---|
| Surum 8 (0.80 lot, surekli islem) | %24 | %55 | %21 |
| **Surum 9 (tek atis, stop %0.5, 3 saat bekle)** | **%33.5** | **%62** | %4 |
| Tek atis, rastgele yon | %32 | %64 | %4 |
| Yari kasa riskle tekrar tekrar deneme | %19 | %1-9 | cogu gun arada |

- Yillara gore (2022..2026) +400 orani: %30 / %31 / %36 / %33 / %38.
- Stop %0.4 - %0.6 arasi hep %31-34; %0.75'te %29 (gun icinde sonuclanmayan
  artar). Sinyalin katkisi kucuk; sansi asil belirleyen tek atis ve kasa /
  hedef orani.
- 124.82 $ kasa ile (hedef yine +400 $) teorik en fazla %24, testte %22.

## 10 - BTC Gecerli Bot

`Experts/BTC_10_Gecerli_Bot.mq5` — testi gecen tek kural seti (surum 7:
A trend + B hizli hareket), kucuk kasaya ayarli. Tek fark
`InpMaxRiskPct` = 4: en kucuk lot (0.01) bakiyenin %4'unden fazla risk
demekse o islem atlanir (surum 7'de %8). Lot islem basina %1 risk.

### Test (`Tools/research/gecerli.py`)

200 $ GERCEK hesap (para eklenmez / cekilmez, kar birikir), spread %0.0136:

| Baslangic | Son bakiye | En buyuk dusus |
|---|---|---|
| 2022-02 | 2401 $ | %50 |
| 2023-01 | 1996 $ | %53 |
| 2024-01 | 1540 $ | %36 |
| 2025-01 | 491 $ | %43 |
| 2025-09 | 515 $ | %33 |
| 2026-01 | 452 $ | %35 |
| 2026-06 | 252 $ | %47 |

- Sinir %3 - %5 arasi benzer (plato); %8'e gore cogu baslangicta daha
  iyi ve dususler daha kucuk. Gunluk zarar siniri denendi, faydasi yok.
- 124.82 $ ile: 245 - 1996 $. Bu kasada trend islemlerinin bir kismi
  (min lot riski %4'u asinca) atlanir; 200 $ ile daha az atlanir.

## 11 - BTC Gecerli Bot, islem acmama duzeltmesi

`Experts/BTC_11_Gecerli_Bot.mq5` — surum 10 "islem acmiyor" sikayeti.
Neden (`Tools/research/neden_islem_yok.py`, son 31 gun 1 sn veri):
3 Aralik 2026 dususunden sonra ATR(M15) 260-770 $; 0.01 lotta stop
riski trend (A) 7.7-23 $, hizli hareket (B) 5-15 $. 124.82 $ bakiyede
%4 siniri 5 $: son 3 gunde A islemlerinin %99'u, B'nin %60'i atlandi.
Surum 11'de sinir %8: atlanan A %21, B %3 (200 $ bakiyede ~%0).
Kurallar surum 7 ile ayni. 200 $ gercek hesap testi (%8): 2022-02 ->
1840 $, 2023-01 -> 1070 $, 2024-01 -> 1071 $, 2025-01 -> 399 $, 2025-09
-> 426 $, 2026-01 -> 364 $, 2026-06 -> 255 $; dususler %40-78.

## 12 - BTC Gecerli Bot, bekleme nedeni gorunur

`Experts/BTC_12_Gecerli_Bot.mq5` — kurallar ve ayarlar surum 11 ile ayni.
Eklenen: panelde "Algo Trading" satiri (ACIK / KAPALI), durum satirinda
son M15 kontrolunun saati ve islem icin gereken kapanis fiyati, "Uzmanlar"
sekmesine her M15 kapanisinda bir kontrol satiri.

Neden: "hic islem acmiyor". `Tools/research/son_gunler.py` (1-10 Aralik
2026, 1 sn veri): bu kurallar 45 islem acardi (cogu 3-5 Aralik
dususunde); dusus sakinlesince 6-10 Aralik gunde 1-3 islem, iki islem
arasi bekleme medyan 2.4 saat, en uzun 19 saat. 0.01 lotta toplam +106 $.

## 13 - BTC Uc Kural Bot (surum 18'e kadar onerilen)

`Experts/BTC_13_Uc_Kural.mq5` — istek: "bekliyor bos bos". Surum 12'nin
A (trend) ve B (hizli hareket) kurallari aynen; eklenen C kurali:

- M15 kapanisi Bollinger(50, 3.0) ust bandinin ustunde ve H1 kapanis
  EMA(50) ustunde -> BUY; alt bandin altinda ve H1 EMA altinda -> SELL.
- Stop 1.5 x ATR(M15). M15 kapanisi orta cizgiye (50 mum ortalamasi)
  donunce kapanir. Ayri magic (Magic+2), Hedge hesap gerekir.
- Min lot riski siniri %5 (surum 11/12: %8); A+B+C ile %8'de 2025-01
  baslangicinda dusus %93'e cikiyordu.
- Panel: "Bant kirilimi (C)" pozisyon satiri ve "Bant ust / alt (C)"
  piyasa satiri; durum satiri A ve C tetiklerinden en yakinini gosterir.

### Test (`Tools/research/daha_sik.py`, `son_gunler.py`)

Binance 2022-2026, 0.01 lot, donemler 2022-24 / 2024-25 / 2025-26:

| | gunde islem | spread %0.0136 | spread %0.03 | yillar (%0.0136) |
|---|---|---|---|---|
| Surum 12 = A + B | 2.5 | +218 / +329 / +198 $ | +94 / +177 / +35 $ | +39 / +127 / +349 / +69 / +160 |
| C tek basina (k=3.0) | 0.9 | +193 / +149 / +332 $ | +141 / +99 / +283 $ | +36 / +34 / +237 / +262 / +105 |
| **Surum 13 = A + B + C** | **3.4** | **+411 / +478 / +530 $** | **+235 / +276 / +318 $** | **+74 / +162 / +586 / +331 / +266** |
| A + B(K2.5) + C(k2.5) | 4.6 | +290 / +396 / +218 $ | +59 / +114 / -76 $ | +7 / +170 / +495 / +72 / +158 |

200 $ gercek hesap (para eklenmez/cekilmez, %1 risk, sinir %5): 2022-02
baslangic 16254 $ (en buyuk dusus %63), 2023-01 13877 $ (%65), 2024-01
12453 $ (%50), 2025-01 1326 $ (%64), 2025-09 1327 $ (%49), 2026-01 545 $
(%59), 2026-06 314 $ (%57). Dususler surum 12'den buyuk.

Daha sik ayarlar (bant k=2.0 / 2.5, B esigi 2.5) spread %0.03'te eksi
donem ve eksi yil verdi. C'nin komsu ayarlari (n=30/50, stop 1.0-2.5)
cogunlukla arti; n=80'de orta donem eksi. C ayari sonuclara bakilarak
secildi, gercekte daha zayif olabilir.

1-10 Aralik 2026 tekrari (1 sn veriden M15): C 4 islem ekler (+29 $),
toplam 49 islem; 6-10 Aralik gunde ~2.2 islem, iki islem arasi medyan
2.0 saat, en uzun 19 saat. Sakin piyasada bot yine saatlerce bekler.

## 14 - BTC Ultra Bot (istek uzerine, testte surum 13'ten kotu)

`Experts/BTC_14_Ultra.mq5` — istek: "isleme daha da artir, Ultra olsun,
lot en az 0.2". Surum 13'un A, B, C kurallari + D: ayni bant kurali
Bollinger(20, 2.0) ile (gunde ~2.8 islem ekler, `InpUltraOn` ile
kapatilir). Her islem en az `InpMinLot` = 0.20 lot; %1 risk lotu daha
buyukse o kullanilir. Min lot risk siniri yok. Panelde "Lot / A stop
riski" satiri o anki lotla A stopunun kac $ ve bakiyenin yuzde kaci
oldugunu gosterir (200 $'da ~114 $, %57).

### Test (`Tools/research/ultra.py`, `son_gunler.py`)

Kural setleri, 0.01 lot $, donemler 2022-24 / 2024-25 / 2025-26 (A her setde):

| set | gunde islem | spread %0.0136 | spread %0.03 |
|---|---|---|---|
| **surum 13: B3 + C(50,3)** | **3.4** | **+411 / +478 / +530** | **+235 / +276 / +318** |
| B2.5 + C(50,2.5) | 4.6 | +290 / +396 / +218 | +59 / +114 / -76 |
| B2.5 + C(50,2.0) | 5.1 | +271 / +331 / +122 | +15 / +14 / -205 |
| B2.0 + C(50,2.0) | 6.2 | +257 / +306 / +6 | -52 / -90 / -402 |
| surum 14: B3 + C(50,3) + D(20,2.0) | 6.2 | +336 / +414 / +390 | +13 / +41 / +10 |
| B3 + C(20,2.0) | 5.3 | +143 / +266 / +58 | -128 / -58 / -273 |
| B2.0 + C(50,2.0) + D(20,2.0) | 9.0 | +182 / +243 / -133 | -274 / -324 / -710 |

200 $ hesap, lot = max(0.20, %1 risk lotu), yol bazli (her M15 mumunda acik
pozisyonlarin en kotu fiyati; varlik 0'a inince biter), 58 ay basi baslangic:

| set | 0.01 lot batan | 0.20 lot batan | 0.20 batis suresi medyan |
|---|---|---|---|
| surum 13 | 0/58 | 54/58 | 1.9 gun |
| surum 14 | 14/58 | 57/58 | 1.6 gun |

Her sabah 05:00 UTC bakiye 200 $'a getirilirse (fazlasi cekilir, eksigi /
batinca 200 $ eklenir), 0.20 lot, 1765 gun:

| | 200 $ biten gun | +400 $ gun | cekilen / eklenen | NET | yillar 2022..2026 | zirveden dusus | ust uste batis |
|---|---|---|---|---|---|---|---|
| surum 13 | %18 | %7.0 | 157709 / 126605 $ | +31269 $ | +6959 / +10200 / +7530 / +2240 / +4376 | 4383 $ | 5 gun |
| surum 14 | %33 | %9.0 | 192403 / 170318 $ | +22085 $ | +4632 / +9425 / +8993 / +302 / -1067 | 6835 $ | 8 gun |

1-10 Aralik 2026 (1 sn veri): D 20 islem ekler; A+B+C+D 69 islem, 6-10
Aralik gunde ~3.8, en uzun bekleme 14 saat. 200 $ + 0.20 lot, her gun
08:00 TR baslangic: surum 14 10 gunun 8'inde, surum 13 7'sinde batti.

## 15 - BTC Hizli Hedef Bot (istek uzerine, testte ortalama gun eksi)

`Experts/BTC_15_Hizli_Hedef.mq5` — istek: "yuksek lotla gunde en az 400 $
kazandirsin, ne olursa olsun cok islem acsin, az karda olsa". Pozisyon
yoksa hemen girer (tek pozisyon); yon kapanmis H1 mumunun EMA(50) tarafi
(`InpDirMode` = momentum: son M1 mumunun yonu). `InpLot` 0.50, `InpTPUSD`
50 $ (fiyat bu kadar gidince kar al), `InpSLUSD` 0 (stop yok). Gun sunucu
saati 05:00'te (08:00 TR) baslar; varlik gun basina gore +400 $ olunca
kapatir ve sabaha kadar durur; yeni gunde acik islemi kapatir. Gun icindeki
para yatirma/cekme hedefe sayilmaz.

### Test (`Tools/research/kucuk_kar_uzun.py`, `kucuk_kar.py`)

Her sabah 200 $, +400 $'da gun biter, spread 6.40 $ / BTC. 4 yil: 2022-2026,
1763 gun, 1 dk veri (mum icinde once ters uc). 29 gun: 11 Kas - 9 Ara 2026,
1 sn veri. 96 ayar (yon trend/momentum, lot 0.2/0.5/1.0, TP 20-200 $, stop
1x/2x/4x TP ya da yok):

| ayar | veri | gunde islem | +400 gun | 200 $ biten gun | gun ortalama |
|---|---|---|---|---|---|
| **varsayilan: 0.5 lot, TP 50, stop yok, trend** | 4 yil | 7 | %19 | %66 | -45 $ |
| | 29 gun | 12 | %38 | %62 | +33 $ |
| 1.0 lot, TP 100, stop yok, trend | 4 yil | 2 | %26 | %72 | -23 $ |
| | 29 gun | 3 | %45 | %55 | +109 $ |
| 0.2 lot, TP 20, stop 20, trend | 4 yil | 135 | %0 | %99 | -199 $ |
| | 29 gun | 168 | %0 | %100 | -200 $ |

4 yilda 96 ayarin hepsinde ortalama gun eksi; en cok +400 gunu %26.5
(momentum, 1.0 lot, TP 100, stop yok). Kucuk TP + stop + cok islem en
kotusu. Son 29 gun guclu dusus trendiydi, sonuclar o yuzden daha iyi.
Karsilastirma: surum 9 (gunde tek islem) %33 / %62.

## 16 - BTC Saatlik 100 Bot (istek uzerine, testte her gun zarar)

`Experts/BTC_16_Saatlik_100.mq5` — istek: "saatlik en az 100 islem acmali".
Surum 15 gibi, ama kar al / zarar kes / sure bot tarafinda: fiyat `InpTPUSD`
(10 $) lehine gidince, `InpSLUSD` > 0 ise o kadar ters gidince ya da en gec
`InpMaxHoldSec` (60 sn) sonra piyasadan kapatir; saniyede en fazla bir giris
denemesi. Yon H1 trend ya da son 10 saniyenin yonu. Panelde "Son 1 saatte
acilan" islem sayisi.

### Test (`Tools/research/saatlik100.py`, 1 sn veri, 11 Kas - 9 Ara 2026, 29 gun)

36 ayar (yon trend/momentum, TP 5/10/20 $, stop 1x/2x/yok, en uzun 30/60 sn),
her sabah 200 $, spread 6.40 $ / BTC:

| ayar | saatte islem | karli islem | islem basi $ / lot | 0.50 lot: +400 gun / 200 $ biten gun | 0.01 lot: 200 $ biten gun |
|---|---|---|---|---|---|
| **varsayilan: trend, TP 10, stop yok, 60 sn** | 126 | %71 | -6.96 | %0 / %100 (medyan 0.5 saat) | %66 |
| trend, TP 10, stop 10, 30 sn | 419 | %48 | -6.32 | %0 / %100 (0.2 saat) | %100 |
| trend, TP 20, stop yok, 60 sn | 94 | %60 | -6.64 | %3 / %97 | %3 |
| momentum, TP 20, stop 20, 60 sn | 209 | %49 | -5.63 | %0 / %100 | %66 |

Butun ayarlarda islem basi sonuc -5.6 ile -7.1 $ / lot, yani yaklasik spread:
bu hizda fiyatin yonu tahmin edilemiyor, her islem spread oduyor. Saatte 126
islem 0.50 lotta saatte ~400 $ spread demek.

## 17 - BTC 3 dk Mum Bot (istek uzerine, testte yazi-tura)

`Experts/BTC_17_Mum_3dk.mq5` — istek: "3 dk mumda ne yon olacak, al cik
yapacak, o kadar bekleyecek". Her M3 mumunun ilk `InpEntryWindowSec` (20)
saniyesinde tahmin edilen yone girer, yeni mum acilinca kapatir ve tekrar
girer. Tahmin (`InpRule`): H1 trend (EMA50), onceki mumun rengi, onceki
mumun tersi, M3 kapanisi EMA20 ustu/alti. `InpSLUSD` > 0 ise mum bitmeden
zarar keser. Gunluk +400 $ hedef ve 08:00 TR gun baslangici surum 15 gibi.
Panelde bugunku karli islem orani ve mum bitisine kalan saniye.

### Test (`Tools/research/m3yon.py`, Binance 1 dk -> M3, 2022-2026)

Bir M3 mumu ortalama 35 $ oynar (47 000 $ BTC'de); spread 6.40 $ oldugu icin
basa bas icin yon ~%59 dogru bilinmeli.

| tahmin | saatte islem | dogru yon | islem basi $/lot (spread sonrasi) | 0.50 lot, her sabah 200 $: +400 gun / 200 $ biten gun |
|---|---|---|---|---|
| **H1 trend (varsayilan)** | 20 | %49.5 | -6.34 | %2.6 / %97 |
| onceki mum | 20 | %48.9 | -6.52 | %1.9 / %98 |
| ters | 20 | %50.5 | -6.28 | %1.2 / %99 |
| EMA20 | 20 | %48.2 | -6.51 | %2.4 / %98 |
| onceki mum + H1 ayni yonde | 10 | %48.8 | -6.46 | %3.2 / %96 |

0.01 lotta bile her yil ~-10 000 ile -12 000 $ (saatte 20 islem x 0.064 $ spread).

## 18 - BTC Rejim Kollar Bot (ONERILEN)

`Experts/BTC_18_Rejim_Kollar.mq5` — istek: "tahmin eden kesin kazanan bot,
bol islemli, test et, kazanana kadar durma". "Kesin kazanan" bot yoktur;
bu, denenenler icinde 2022-2026'nin HER YILINDA artida kalan ve en cok islem
acan kural seti.

Kurallar (M15 kapanisinda, her kol ayri pozisyon, Hedge hesap):
- REJIM: H1 kapanis Bollinger(50, 2.5) ust bandini kirinca YUKARI (orta
  cizginin altina inene kadar), alt bandi kirinca ASAGI. Rejim yokken
  (zamanin ~%53'u) sadece B calisir.
- A / E: onceki 40 / 20 M15 mumunun tepe/dip kirilimi, stop 3 ATR, iz suren 6 ATR.
- B: hizli hareket (son mum > 3 x 30 gunluk sapma), stop 2 ATR, 1 saat.
- C / D / F / G / H: Bollinger 50/3.0, 20/2.0, 50/2.5, 30/2.0, 100/2.0
  kirilimi, stop 1.5 ATR, orta cizgide cikis.
- I: EMA 9/21 kesisimi, stop 2 ATR.
- Risk: ayni anda en fazla `InpMaxOpen` pozisyon (0 = OTO: <500 $ 2, <1000 $ 3,
  ustu 9), stop riski bakiyenin %5'ini asan islem acilmaz. Acilmayan sinyal
  "sanal" izlenir (testteki gibi).

### Ne denendi, ne olmadi

| deneme | dosya | sonuc |
|---|---|---|
| LightGBM ile M5 yon tahmini (24 ozellik), 2022-23 egitim, 2024 ayar | `tahmin.py` | 2024'te arti (1 saatlik tahmin, gunde ~13 islem, +619 $ / 0.01 lot) |
| ayni ayar KILITLI, hic gorulmemis 2025-2026 | `tahmin_test.py` | 2025 +49 $, 2026 -24 $; 23 ayin 8'i arti: basa bas, kullanilmadi |
| H1 rejimi icinde M1 girisleri | `rejim.py` | 2022-24 arti, 2025'te hepsi eksi |
| saat / gun etkisi | - | 5 yilin hepsinde maliyeti asan tutarli saat yok |
| surum 14 + H1 bant rejimi + 15 ek kol | `cok_islem.py` | kural: 2022, 2023, 2024 her yil iki spreadde arti -> 5 kol secildi |

### Test (0.01 lot $, o gunun fiyatiyla)

| spread | 2022 | 2023 | 2024 | 2025 (test) | 2026 (test) | gunde islem |
|---|---|---|---|---|---|---|
| %0.0136 | +506 | +571 | +1099 | +940 | +708 | 7.3 (limitsiz) |
| %0.03 | +391 | +440 | +780 | +524 | +426 | 7.3 |

Kazanan islem %29 (cok sayida kucuk kayip, az sayida buyuk kazanc), arti ay
33/59, arti gun %24.

EA'nin satir satir Python kopyasi (`v18_kopya.py`; rejim hesabi 300 rastgele
noktada Python ile ayni), 200 $ gercek hesap, 0.01 lot, 57 ay basi baslangic:

| limit | son bakiye medyan (ceyrekler) | dusus medyan | gunde islem | kotu taraf |
|---|---|---|---|---|
| **OTO (varsayilan)** | 470 $ (354-762) | %46 | 3.2 | 7/57 son < 200 $; 2/57 20 $ altinda kaldi |
| 3 | 517 $ (340-978) | %57 | 3.7 | 5/57 20 $ altinda kaldi |
| limitsiz (9) | - | - | 7.3 | 19/57 hesap sifirlandi |

1000 $ hesapta 9 kol: gunde 7.2 islem, son medyan 2211 $, dusus medyan %32.
1 ay sonra 200 $ hesabin medyani ~200 $: kisa vadede sonuc yazi-tura gibi.
1-10 Aralik 2026 (hic kullanilmamis 1 sn veri): 200 $ -> 396 $ (OTO, 20 islem).
Gunde 400 $ bu hesapla yok: 0.01 lotta ortalama gunde ~1-2 $. 0.20 lot 200 $'i
testte 1-2 gunde sifirliyor; %5 risk siniri bu yuzden 200 $'da 0.20 lotu acmaz.

### Surum 18 yuksek lotla (`Tools/research/yuksek_lot.py`, EA kopyasi, risk siniri kapali)

Yeterli sermayeyle (9 kol, BTC 47 000 $ olcekli, 2022-03 .. 2026-11), gunluk sonuc lotla dogrusal:

| lot | ortalama gun | arti gun | en kotu gun | en kotu 30 gun | zirveden dusus (gereken sermaye ~) |
|---|---|---|---|---|---|
| 0.01 | +2 $ | %27 | -191 $ | -405 $ | 780 $ |
| 0.10 | +21 $ | %27 | -1911 $ | -4052 $ | 7805 $ |
| 0.20 | +42 $ | %27 | -3823 $ | -8104 $ | 15609 $ |
| 0.50 | +104 $ | %27 | -9557 $ | -20261 $ | 39023 $ |
| 1.00 | +209 $ | %27 | -19114 $ | -40522 $ | 78045 $ |

Medyan gun eksi: gunlerin cogu kucuk kayip, az sayida gun buyuk kazanc. Ortalama gunde
400 $ icin ~2 lot ve ~150 000 $ sermaye gerekir.

200 $ gercek hesap (57 baslangic): 0.20 lotta limit 2 ile 49/57, limit 9 ile 55/57 hesap
sifirlandi (medyan 3.2 / 1.4 gunde); 1 hafta sonra medyan bakiye 0 $. 0.05 lot limit 2:
37/57 sifirlandi. Her sabah 200 $ eklenirse 0.20 lot limit 9: gunlerin %42'sinde 200 $
biter, %6.9'unda +400 $ ustu, ortalama gun +20 $ (4.75 yilda 175 202 $ eklendi).

## 19 - BTC Hedef 200 Bot (istek uzerine, 200 $ hesapla hedef tutmuyor)

`Experts/BTC_19_Hedef_200.mq5` — istek: "gunluk kazanc en az 200 dolar
olmali". Surum 18'in kurallari aynen; ek olarak sunucu saati
`InpDayStartHour` (5 = 08:00 TR) yeni gun: acik pozisyonlar kapanir, gun basi
varligi kaydedilir. Varlik gun basi + `InpDailyTarget` (200 $) olunca hepsi
kapanir, ertesi sabaha kadar islem yok (yatirilan para hedefe sayilmaz).
Varsayilan 0.20 lot, `InpMaxOpen` 2, `InpMaxRiskPct` 0. Panelde gun basi
varlik, bugunku K/Z / hedef ve hedefe kalan.

### Test (`Tools/research/hedef200.py`, EA kopyasi, 2022-03 .. 2026-11, 1736 gun)

Her sabah 200 $ (fazlasi cekilir, biterse 200 $ eklenir):

| lot / limit | +200 $ gun | 200 $ biten gun | ortalama gun | NET (eklenen) |
|---|---|---|---|---|
| 0.10 / 2 | %14.7 | %3 | +3.3 $ | +5 656 $ (59 494 $) |
| **0.20 / 2 (varsayilan)** | %28.0 | %16 | +2.7 $ | +4 647 $ (98 446 $) |
| 0.30 / 2 | %33.6 | %25 | +2.8 $ | +4 902 $ (115 882 $) |
| 0.50 / 2 | %37.7 | %33 | -0.1 $ | -101 $ (133 246 $) |
| 0.20 / 9 | %32.4 | %28 | -3.0 $ | -5 205 $ (121 246 $) |

200 $ gercek hesap (para eklenmez), 57 baslangic: 0.20 / 2 ile 51/57 hesap
sifirlandi (medyan 5 gun), 0.05 / 2 ile 37/57 (medyan 36 gun). Ortalama gunde
~200 $ icin 1.0 lot ve ~100 000 $ hesap: ortalama gun +209 $, gunlerin %54'u
eksi, en kotu gun -19 114 $, en dusuk bakiye 57 317 $.

## 20 - BTC Volatilite Sistemi (GitHub'dan, istek uzerine)

`Experts/BTC_20_Volatilite_Sistemi.mq5` — istek: "en mantikli GitHub arastir
bol islemli guzel bot bul". GitHub'da yildizi yuksek acik kaynak bot depolari
arandi; okunabilen iki depo (freqtrade/freqtrade-strategies GPL-3.0,
sajidmahamud835/grid-master-pro-mt5-ea MIT) indirildi, stratejileri orijinal
kosullari, ROI tablolari ve stoplariyla Python'a yazildi (TA-Lib ile ayni
gostergeler) ve BTC 1m verisinde (2022-01 .. 2026-11, Binance, hacimli)
Exness maliyetiyle test edildi. Orijinaller sadece long; "+ayna" = ayni kural
ters cevrilmis fiyatta SHORT da.

### GitHub stratejileri (`Tools/research/github_strat.py`, `grid_test.py`), 0.01 lot $

| Strateji (zaman) | Gunde islem | 2022 | 2023 | 2024 | 2025 | 2026 | Toplam | Stres %0.03 |
|---|---|---|---|---|---|---|---|---|
| Scalp (1m) | 13.40 | -192 | -261 | -115 | -253 | -205 | -1025 | -2878 |
| Scalp +ayna | 27.48 | -287 | -582 | -433 | -462 | -410 | -2174 | -5975 |
| SmoothScalp (1m) | 2.42 | -45 | -74 | +117 | -19 | +33 | +12 | -323 |
| CofiBitStrategy (5m) | 2.42 | +5 | +26 | +27 | -21 | -46 | -9 | -343 |
| Simple (5m) | 0.72 | -487 | +328 | +275 | -79 | -247 | -211 | -311 |
| BinHV27 (5m) | 0.50 | -11 | +90 | +12 | -23 | -46 | +23 | -46 |
| Strategy001 (5m) | 0.42 | -374 | +244 | +244 | -186 | -270 | -343 | -401 |
| CMCWinner (15m) | 0.31 | -219 | -34 | -6 | -105 | -71 | -435 | -477 |
| Strategy004 (5m) | 0.27 | -328 | +19 | +95 | +47 | -74 | -242 | -280 |
| Quickie (5m) | 0.24 | -190 | +238 | +116 | -46 | -115 | +4 | -29 |
| MACDStrategy_crossed (5m) | 0.20 | -275 | +122 | +30 | +34 | -85 | -174 | -202 |
| MACDStrategy (5m) | 0.16 | -266 | +361 | +185 | -98 | -200 | -19 | -41 |
| Strategy003 (5m) | 0.16 | -105 | +10 | +8 | -123 | +66 | -143 | -165 |
| Strategy002 (5m) | 0.06 | -13 | +15 | -5 | -137 | -46 | -186 | -195 |
| TrendFollowingStrategy (5m, L/S) | 0.05 | -277 | -328 | -177 | +91 | +135 | -556 | -563 |
| CombinedBinHAndCluc +ayna (5m) | 0.05 | +32 | +73 | +60 | +44 | +45 | +254 | +247 |
| ClucMay72018 (5m) | 0.02 | -20 | +17 | +4 | +5 | +9 | +15 | +12 |
| UniversalMACD (5m) | 0.02 | -123 | +23 | +44 | +15 | +61 | +19 | +17 |
| BinHV45, Low_BB (1m) | ~0.00 | | | | | | +46, +12 | |
| **VolatilitySystem (1h/3h, L/S)** | 0.09 | +328 | +325 | +111 | -21 | +53 | **+795** | +783 |
| GridMaster izgara, adim 0.5 ATR | 48 | -1962 | -2329 | -2151 | -2041 | -2422 | -10905 | -17571 |
| GridMaster izgara, adim 1.5 ATR | 3.4 | -146 | -823 | -221 | +155 | +178 | -858 | -1322 |

GridMaster Pro kodu yazildigi haliyle calismaz (MQL5'te `iATR` deger degil
tutamac doner; "izgara" emirleri aninda piyasa emri olarak acilir); tabloda
niyet edilen klasik izgara var. Sonuc: GitHub'daki cok islemli botlar BTC'de
spread'i karsilamiyor.

### Secim (`Tools/research/volsys.py`, `volsys_stop.py`)

VolatilitySystem kurali M15/30/60/120/180/240 ve 1.0-3.0 x ATR ile denendi.
Onceden yazilan kural: 2022, 2023, 2024 her yil stres maliyette artida
olanlardan en cok islem yapan -> **M15, 2.0 x ATR, ek birim acik** (1.31
islem/gun; 2025 +442, 2026 +171 $). Orijinalin 2.0 carpani M15/M30/M60'ta da
her yil arti (saglam). Orijinalde stop yok; 3-5 Aralik 2026 cokusunde
testere yiyip 0.01 lotta ~-180 $ kaybetti. Bu yuzden birim stopu
(giris -/+ m x ATR) denendi, secim: 2022-24 her yil stres arti olanlardan
kar / dusus orani en iyi -> **m = 2**.

| Stop | 2022 | 2023 | 2024 | 2025 | 2026 | en buyuk dusus | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|---|
| yok (orijinal) | +116 | +430 | +352 | +462 | +153 | 422 $ | -106 $ |
| **2 x ATR (secilen)** | +244 | +336 | +474 | +387 | +270 | 239 $ | -102 $ |
| 4 x ATR | +154 | +258 | +441 | +237 | +234 | 292 $ | -110 $ |
| 8 x ATR | +166 | +359 | +295 | +399 | +156 | 379 $ | -71 $ |

### Hesap testi (`Tools/research/volsys_hesap.py`, EA mantigi bire bir)

0.01 lot 2022-2026: net +1 733 $, gunde 1.6 islem, kazanan gun %36, pozitif ay
36/58, en kotu gun -49 $, ortalama gun +0.96 $. EA'nin 600 mumluk Wilder ATR
penceresi testteki sinyalle 5000 rastgele mumda 5000 ayni.

| 200 $ hesap, 57 ay basi baslangic | Biten | Son bakiye medyan (25-75%) |
|---|---|---|
| **sabit 0.01 lot (varsayilan)** | 0/57 | 1 319 $ (549 - 1 533) |
| sabit 0.02 lot | 8/57 | 1 457 $ |
| oto: her 300 $ icin 0.01 | 0/57 | 2 337 $ (549 - 3 841) |
| surum 18 (karsilastirma, oto) | 2/57 fiilen, 7/57 200 $ alti | 470 $ |

1-10 Aralik 2026 (hic bakilmamis): 200 $ / 0.01 lot -> 98 $ (en dusuk 86 $),
19 islem; 0.02 lot -> hesap biter. (Surum 18 ayni gunlerde 200 -> 396 $.)

Gunluk 200 $ hedefi:

| Lot | Gun icinde +200 $ goren gun | -200 $ goren gun | Ortalama gun | En buyuk dusus |
|---|---|---|---|---|
| 0.05 | %4.6 | %0.3 | +4.8 $ | 1 193 $ |
| 0.10 | %13.2 | %3.6 | +9.6 $ | 2 387 $ |
| 0.20 | %27.8 | %14.6 | +19.3 $ | 4 774 $ |
| 0.50 | %48.2 | %44.0 | +48.1 $ | 11 934 $ |
| 1.00 | %61.3 | %66.4 | +96.3 $ | 23 868 $ |

Ortalama gun 200 $ icin ~2.1 lot gerekir; en buyuk dusus ~50 000 $ (en az
50-100 bin $ hesap). 200 $ hesapla gunde 200 $ testte yok.

## 21 - Coklu Sembol Rejim Bot (istek uzerine: "sembol degistirelim")

`Experts/BTC_21_Coklu_Sembol.mq5` — istek: "Sembol degistirelim, gerekirse tum
sembolleri dene. Hangisi iyiyse, gunluk guzel kazanc verecekse onu yapalim."

### Ne denendi (`Tools/research/semboller.py`)

Binance 15 dk verisi, 20 kripto sembol (AAVE, ADA, ATOM, AVAX, BCH, BNB, BTC,
DOGE, DOT, ETH, FIL, LINK, LTC, NEAR, PAXG = altin yerine, SOL, TRX, UNI, XLM,
XRP), 2022-01 .. 2026-12-10. Iki test edilmis kural, sembole gore AYAR YOK:
surum 18 (rejim + 9 kol) ve silinen surum 20'nin VolatilitySystem kurali.
Onceden konan kural: 2022, 2023, 2024 her yil arti -> gecer. Forex, altin ve
endeks verisine buradan ulasilamadi (Exness sunucusu izinli degil).

Surum 18 kurallari, 1000 $ pozisyon basina yillik $ (limitsiz 9 kol):

| sembol | spread | 2022 | 2023 | 2024 | 2025 | 2026 | ort gun | 200 $/gun icin sermaye | 1-10 Ara |
|---|---|---|---|---|---|---|---|---|---|
| **ETH** | %0.0136 | +2986 | +1067 | +3186 | +2232 | +654 | +5.84 | 59 bin $ | -299 |
| **BTC** | %0.0136 | +830 | +2800 | +2414 | +830 | +842 | +4.44 | 75 bin $ | +799 |
| TRX | %0.0136 | -2427 | +173 | +8835 | +2562 | +387 | +5.49 | 153 bin $ | +583 |
| BNB | %0.0136 | +464 | +816 | +2103 | -878 | +733 | +1.86 | 290 bin $ | +597 |
| ETH | %0.05 | +2256 | +123 | +2217 | +1349 | -235 | +3.29 | 146 bin $ | -325 |
| BTC | %0.05 | +65 | +1772 | +1357 | -71 | -15 | +1.79 | 236 bin $ | +768 |

Diger 16 sembol (SOL, XRP, DOGE, LTC, LINK, DOT, NEAR, ATOM, PAXG ...) toplamda
eksi ya da 200 $/gun icin 350 bin $ ustu ister. %0.10 spreadde ETH ve BTC de
eksi. VolatilitySystem kuralinda da sira ayni: BTC (46 bin $), ETH (54 bin $),
sonra XLM (130 bin $). BTC ile ETH'nin gunluk sonuc korelasyonu 0.49
(`portfoy.py`): ikisi birlikte tek basina her birinden daha duzgun.

### EA

Surum 18 ile AYNI kurallar; farklar:
- Her grafikte calisir, sadece kendi sembolunu yonetir. BTCUSDTm ve ETHUSDm
  grafigine AYRI AYRI ekleyin (ikisi ayni anda calisir).
- Pozisyon buyuklugu $ ile (`InpNotionalUSD`, lot = $ / (fiyat x kontrat)).
  0 = OTO: BTC grafiginde 470 $ (~0.01 lot), diger sembollerde 235 $ (ETH
  ~1 450 $'da ~0.16 lot). `InpLot` > 0 ise sabit lot.
- Magic 20261240 (surum 18 ile karismaz), yorum "RJ21", panel basliginda sembol.
- Ayni anda en fazla pozisyon ve %5 risk siniri GRAFIK BASINA.
- Spread limiti %0.030: ETH'nin Exness spreadi bilinmiyor; Piyasa Gozlemi'nde
  bakin. Panelde "Spread / limit" kirmiziysa o grafikte islem acilmaz.

### 200 $ hesap testi (`Tools/research/coklu_hesap.py`)

EA kopyasi (`v18_kopya.py`), iki sembol TEK hesapta, grafik basina en fazla 2
pozisyon (200 $'daki OTO limit), 57 ay basi baslangic -> 2026-12-01. IYIMSER
yaklasik: bakiye kapanan islemlerle yurur, acik pozisyonun mum ici zarari
sayilmaz.

| ayar | 2022 | 2023 | 2024 | 2025 | 2026 | ort gun | biten | son medyan | 200 $ alti | 1-10 Ara |
|---|---|---|---|---|---|---|---|---|---|---|
| sadece BTC 470 $ (surum 18) | +116 | +35 | +396 | +94 | +108 | +0.43 $ | 0/57 | 592 $ | 4/57 | +202 $ |
| **BTC 470 + ETH 235 (OTO), ETH %0.0136** | +333 | -26 | +677 | +105 | +138 | +0.71 $ | 2/57 | 782 $ | 4/57 | +164 $ |
| ayni, ETH %0.03 | +301 | -71 | +636 | +65 | +98 | +0.59 $ | 3/57 | 648 $ | 6/57 | +163 $ |
| ayni, ETH %0.05 | +262 | -125 | +586 | +16 | +50 | +0.45 $ | 4/57 | 529 $ | 13/57 | +161 $ |
| BTC 470 + ETH 470 | +551 | -86 | +959 | +116 | +167 | +0.98 $ | 9/57 | 556 $ | 10/57 | +127 $ |
| sadece ETH 470 $ | +435 | -121 | +563 | +22 | +59 | +0.55 $ | 5/57 | 553 $ | 12/57 | -74 $ |

Gunde ~6 islem (iki grafik). ETH tam boy (470 $) 200 $ hesapta riski cok
artiriyor; OTO bu yuzden ETH'yi yarim boy acar.

### Gunluk 200 $ (`Tools/research/coklu_200.py`)

BTC + ETH (470 : 235 orani), 9 kol, yeterli sermaye, ETH spread %0.03,
kapanan islemlerin gunluk toplami:

| boyut | +200 $ gun | -200 $ gun | ortalama gun | en kotu gun | en buyuk dusus |
|---|---|---|---|---|---|
| BTC 0.01 + ETH 235 $ | %1.6 | %0.1 | +3.2 $ | -287 $ | 982 $ |
| BTC 0.10 + ETH 2 350 $ | %15.0 | %23.1 | +31.9 $ | -2 873 $ | 9 820 $ |
| BTC 0.20 + ETH 4 700 $ | %18.8 | %38.5 | +63.8 $ | -5 746 $ | 19 640 $ |
| BTC 0.60 + ETH 14 100 $ | %23.5 | %53.6 | +191.4 $ | -17 238 $ | 58 921 $ |

Ortalama 200 $/gun icin ~0.6 lot BTC + ~14 000 $ ETH ve ~60 bin $ hesap gerekir.
200 $ hesapla hicbir sembolde gunde 200 $ testte yok. Gecmis sonuc gelecegi
garanti etmez; sadece demo.

## Altin testi ("altinda dene" istegi, `Tools/research/altin.py`)

Veri: XAUUSD spot 1 dk, 2022-01 .. 2026-11-11 (GitHub'daki acik veri seti
parshant65-lang/gold-xauusd-1m-2020-2025-historical-data; yil sonu fiyatlari
1824 / 2063 / 2625 $ gercekle ayni), 2026-11-11 .. 12-10 Binance XAUUSDT vadeli
(hafta sonu cikarildi; spot ile 15 dk getiri korelasyonu 0.98). Kurallar
ayarsiz. Exness altin spreadi bilinmiyor; %0.005 / %0.01 / %0.02 denendi.

1000 $ pozisyon basina yillik $:

| kural | spread | 2022 | 2023 | 2024 | 2025 | 2026 | ort gun | 1-10 Ara |
|---|---|---|---|---|---|---|---|---|
| surum 18/21 kurallari | %0.005 | -453 | -435 | -16 | +248 | +1139 | +0.28 | -58 |
| surum 18/21 kurallari | %0.01 | -529 | -536 | -112 | +160 | +1064 | +0.03 | -59 |
| VolatilitySystem (surum 20) | %0.01 | +85 | -75 | -73 | -30 | +142 | +0.03 | -70 |
| (karsilastirma) BTC, surum 18 | %0.0136 | +830 | +2800 | +2414 | +830 | +842 | +4.44 | +799 |

Altin onceden konan kurali gecmiyor (2022-2024 eksi); sadece cok oynak 2026'da
(30 Ocak 2026 -%10 gun) arti. BTC ile korelasyonu ~0 ama kendi basina kazanc yok.

200 $ hesap: altinda en kucuk lot 0.01 = 1 ons (~1 800-4 300 $ pozisyon, BTC
0.01 lotun 4-9 kati). 0.01 lot, grafik basina 2 pozisyon, 57 baslangic: spread
%0.005'te 47/57, %0.01'de 50/57 hesap sifirlandi (BTC 0.01 lot: 0/57). Surum 21'i
altin grafigine eklemeyin: OTO 235 $ altin icin en kucuk lotun altinda kalir,
bot 0.01 lot (~3 670 $) acar. Gunde ortalama 200 $ icin (spread %0.01) ~0.5 lot
ve ~160 bin $ dusus gerekir. Sonuc: altin BTC'den kotu; BTC (+ ETH) ile devam.

## 22 - Altin Hedef 400 Bot (istek uzerine: "altinda gunluk 400")

`Experts/BTC_22_Altin_Hedef_400.mq5` — XAUUSDm grafigine ekleyin. Surum 9'un
(Hedef Avcisi) tek atis mantigi, altina gore:
- Gun 05:00 sunucu (TR 08:00) baslar. M15 40 mum kirilimi (H1 EMA50 yonunde)
  ya da M15 hizli hareket beklenir; 3 saat icinde yoksa H1 trend yonunde girer.
- Stop fiyatin %0.15'i (3 670 $'da ~5.5 $). Lot, stopta en fazla `InpRiskMaxUSD`
  (200 $) gidecek kadar; kasa 200 $'dan buyukse fazlasi riske girmez. TP tam
  +400 $. 200 $ kasada ~0.33 lot.
- TP ya da stop olunca gun biter; acik islem 20:45 sunucuda (TR 23:45,
  altinin gunluk kapanisindan once, swap yok) kapanir. Hafta sonu islem yok.
- Spread limiti %0.02 (3 670 $'da 0.73 $).

Neden tek atis: 200 $'i riske atip ayni gun +400 $ kazanma sansi adil bir
oyunda her yontemle en fazla 200 / 600 = %33. Her ek islem spread oder.

### Test (`Tools/research/altin_400.py`)

XAUUSD 1 dk (2022-02 .. 2026-11, 1 260 hafta ici gun), her gun 200 $. Giris
turu ve stop 2022-2024'e gore onceden secildi (en yuksek +400 orani,
spread %0.01): surum 7 sinyali + 3 saat, stop %0.15.

| spread | +400 $ gun | 200 $ giden gun | ortalama gun | yillar +400 % (2022..2026) |
|---|---|---|---|---|
| %0.005 | %34.0 | %65.8 | +6.5 $ | 33 / 34 / 31 / 34 / 38 |
| **%0.01** | **%33.0** | **%66.7** | +0.5 $ | 33 / 34 / 29 / 33 / 37 |
| %0.02 | %30.2 | %69.4 | -16.2 $ | 30 / 32 / 25 / 30 / 34 |

- Rastgele yonle ayni tek atis: %32 (2022-2024). Yonun katkisi yok denecek
  kadar az; sansi belirleyen 200 : 400 orani.
- Stop %0.10 - %0.20 arasi hep %30-33; %0.40'ta gun icinde sonuclanmayan
  artar, +400 orani %21'e duser.
- 1-10 Aralik 2026 (hic bakilmamis): -197, -197, -197, +400, +400, -197,
  -197, -197 $ (8 gunun 2'si +400, toplam -382 $).

Gercek 200 $ hesap (para eklenmez, 620 baslangic):

| mod | 5 islem gunu sonra ayakta | 20 gun sonra ayakta | 20 gun ortalama son bakiye | en az bir kez 1 000 $ |
|---|---|---|---|---|
| **en fazla 200 $ risk (varsayilan)** | %26 | %11 | 165 $ | %19 |
| her gun tum kasa (`InpRiskMaxUSD` = 0, surum 9 gibi) | %7 | %0.6 | 55 $ | %18 |

Ilk gun %67 ihtimalle hesap biter. Gunde 400 $ "her gun" yok: ortalama gun
~0 $; +400 olan gunlerde kari cekmek tek gercek koruma. Sadece demo.

### Plan: "her sabah 200 $, hedef olunca kari cek" (`Tools/research/altin_plan.py`)

Her gun 200 $ ile baslanir; kazanc gununde kar cekilir, kayip gununde 200 $
yeniden yatirilir. Altin 2022-02 .. 2026-11 (1 247 gun), spread %0.01:

| hedef | kazanc gunu | cekilen | yeniden yatirilan | net | arti ay | en uzun ust uste kayip | cepten en fazla eksi |
|---|---|---|---|---|---|---|---|
| +400 $ (bakiye 600) | %33 | 164 630 $ | 163 985 $ | +645 $ (+0.5 $/gun) | 30/58 | 23 gun (4 600 $) | 12 774 $ |
| +200 $ (bakiye 400) | %50 | 124 746 $ | 123 133 $ | +1 613 $ (+1.3 $/gun) | 28/58 | 9 gun (1 800 $) | 4 823 $ |

Spread %0.02'de ikisi de eksi (-16 / -12 $/gun). 1-10 Aralik 2026: +400 hedefle
-382 $, +200 hedefle +12 $. Para yatirma / cekme sabah 08:00 (TR) oncesi ya da
gun bittikten sonra yapilmali; gun icinde yatirilan para EA'ya gunluk kar gibi gorunur.

## 23 - Altin Kisa Hedef Bot (istek uzerine: "kar hedefi cok uzun tutma")

`Experts/BTC_23_Altin_Kisa_Hedef.mq5` — XAUUSDm grafigine ekleyin. Surum 22 ile
ayni kurallar; tek fark kar hedefi `InpDailyTarget` = **+200 $** (bakiye 400 $
olunca durur). Hedef kisaldikca TP fiyata yaklasir ve islem daha cabuk biter;
kazanc sansi en fazla 200 / (200 + hedef).

### Test (`Tools/research/altin_kisa.py`)

Altin 1 dk 2022-02 .. 2026-11, her sabah 200 $, risk 200 $, spread %0.01. Her
hedef icin stop 2022-2024 ortalama gunune gore secildi:

| hedef | stop | TP mesafe | kazanc gunu 2022-24 / 2025-26 | ort gun 2022-24 / 2025-26 | 1-10 Ara 2026 | islem suresi medyan | 1 247 gun net |
|---|---|---|---|---|---|---|---|
| +50 $ | %0.20 | 1.5 $ | %77 / %79 | -7.4 / -2.0 $ | -94 $ (6/8) | 21 dk | -6 569 $ |
| +100 $ | %0.20 | 2.8 $ | %65 / %67 | -4.5 / +1.4 $ | -91 $ (5/8) | 47 dk | -2 719 $ |
| +150 $ | %0.20 | 4.1 $ | %56 / %60 | -2.6 / +11.6 $ | -188 $ (4/8) | 70 dk | +3 757 $ |
| **+200 $ (varsayilan)** | %0.15 | 4.1 $ | %49 / %51 | -2.5 / +7.1 $ | +12 $ (4/8) | 55 dk | +1 613 $ |
| +300 $ | %0.20 | 7.9 $ | %39 / %42 | -2.9 / +12.7 $ | -582 $ (2/8) | 126 dk | +4 055 $ |
| +400 $ (surum 22) | %0.20 | 10.4 $ | %31 / %35 | -5.9 / +13.5 $ | -382 $ (2/8) | 150 dk | +2 196 $ |

2022-2024'te her hedef hafif eksi, daha oynak 2025-2026'da hafif arti: toplamda
sifira yakin. Cok kisa hedefte (+50, +100) spread kazancin buyuk payini yer.
Spread %0.02'de her hedef eksi. Sadece demo.

## 24 - Altin Hizli Kar Bot (istek uzerine: "her islemde kar cok beklemesin")

`Experts/BTC_24_Altin_Hizli_Kar.mq5` — XAUUSDm grafigine. Surum 15'in (Hizli
Hedef) cok islem mantigi altina uyarlandi: pozisyon yoksa hemen H1 EMA50
yonunde girer; kar al fiyatta 3 $, stop 6 $; lot islem basi ~100 $ brut kar
olacak kadar (0.33). Gun ici +200 $ kar ya da -200 $ zarar olunca hepsi
kapanir, sabaha kadar durur; 20:45 sunucuda (TR 23:45) acik islem kapanir.
`InpMaxHoldMin` ile islem suresi sinirlanabilir (varsayilan kapali).

### Test (`Tools/research/altin_hizli.py`, sonuclar `altin_hizli_sonuc.csv`)

Altin 1 dk 2022-02 .. 2026-11, her sabah 200 $. 3 yon (H1 trend, M1
momentum, rastgele) x kar al 1/2/3 $ x stop 1-2 kat x islem basi 50/100 $ x
sure siniri 15/30 dk/yok = 108 ayar; secim 2022-2024 ortalama gunune gore.

- 108 ayarin 106'si 2022-2024'te ortalama gun eksi (yon ortalamalari: trend
  -91, momentum -92, rastgele -88 $/gun). Sure siniri her zaman kotulestirdi.
- Secilen (H1 trend, TP 3 $, stop 6 $, 0.33 lot, sure yok):

| spread | +200 $ gun | 200 $ giden gun | ortalama gun | gunde islem |
|---|---|---|---|---|
| %0.005 | %40.2 | %55.7 | +2.2 $ | 3.2 |
| **%0.01** | **%39.7** | **%56.1** | **-6.9 $** | 3.2 |
| %0.02 | %37.9 | %57.8 | -24.6 $ | 3.3 |

- 2022-2024 +3.4 $/gun ama 2025-2026 (test) -22.7 $/gun; 1-10 Aralik 2026
  -1 174 $ (8 gunun 1'i +200). Ayni ayar rastgele yonle 2022-24'te +2.9 $/gun.
- Karsilastirma: surum 23 (tek islem, +200 hedef) gunlerin %50'sinde +200,
  ortalama gun ~0 $. Kucuk karla cok islem altinda daha kotu. Sadece demo.

## 25 - Altin Islem Basi 50 $ (istek uzerine: "her islem 50 dolar kar dene, daha cok kazanir")

`Experts/BTC_25_Altin_Islem_50.mq5` — XAUUSDm grafigine. Surum 23'un girisi
(M15 kirilim / hizli hareket sinyali, 3 saat icinde yoksa H1 trend), ama kar al
islem basi net +50 $ (`InpTradeTargetUSD`). Islem kapaninca gun +200 $
(`InpDailyTarget`) ya da -200 $ (`InpDailyLossUSD`) degilse kapanistan sonraki
ilk sinyali bekler (3 saatte gelmezse H1 trend) ve yeni islem acar. Stop
fiyatin %0.20'si; lot stopta en fazla 200 $ (kalan zarar hakki) gidecek kadar,
bu yuzden kar al fiyatta ~1.8 $. 20:45 sunucuda (TR 23:45) acik islem kapanir;
gun bilgisi yeniden baslatmada korunur (sabah acip hedefte kapatabilirsiniz).

### Test (`Tools/research/altin_50.py`, sonuclar `altin_50_sonuc.csv`)

Altin 1 dk 2022 .. 2026-12-10, her sabah 200 $. 2 giris (hemen trend /
sinyal bekle) x islem basi risk 50/100/200 $ x stop %0.10/0.15/0.20 x spread
%0.01/%0.02 = 36 ayar.

- 36 ayarin hepsinde ortalama gun eksi. Risk 50-100 $ olunca gun +200'e nadiren
  ulasiyor (sinyal girisinde %5-19); +200 gunu %30'u gecen ayarlar icinde
  2022-2024 ortalamasi en iyi olan secildi: sinyal, risk 200 $, stop %0.20.

| spread | +200 $ gun 2022-24 / 2025-26 | 200 $ giden gun | ortalama gun 2022-24 / 2025-26 | gunde islem | 1-10 Aralik 2026 |
|---|---|---|---|---|---|
| **%0.01** | **%33.2 / %36.6** | **%45.9** | **-27.9 $ / -18.3 $** | 3.6 | +409 $ (8 gunun 5'i) |
| %0.02 | %27.9 / %29.8 | %50.5 | -48.0 $ / -46.3 $ | 3.4 | +259 $ (4/8) |

- 1 247 gun toplam net -30 066 $ (spread %0.01). En iyi "hemen" ayari (risk
  200, stop %0.20): -38.8 / -15.0 $/gun, Aralik -385 $.
- Neden: her islem ~27 ons (0.27 lot) acar ve ~10 $ spread oder (+50 $'in beste biri);
  +200 icin dort islem kazanmali, tek stop gunu bitirir.
- Karsilastirma: surum 23 (tek islem, +200 hedef, TP ~4 $) gunlerin %50'sinde
  +200, ortalama gun ~0 $, 1 247 gun net +1 613 $. Islem basi 50 $ altinda
  daha az kazandiriyor; surum 23 daha iyi. Sadece demo.

## 26 - Altin 10 Islem (istek uzerine: "gunde tek islemle 200-400 alamayiz, en kotu 10 islemde anca aliriz kucuk karla")

`Experts/BTC_26_Altin_10_Islem.mq5` — XAUUSDm grafigine. Her islem net +20 $
karda (`InpTradeTargetUSD`) ya da -20 $ stopta (`InpTradeRiskUSD`) kapanir;
gunde en fazla 10 islem (`InpMaxTrades`). Gun toplami +200 $ olunca ya da
-200 $ gidince o gun durur. Ilk islem surum 23 gibi (sinyal, 3 saatte yoksa H1
trend); sonraki islemler kapanistan `InpNextWaitMin` (0) dk sonra H1 trend
yonunde. Stop fiyatin %0.20'si; 0.01 lot adimi yuzunden lot kucuk kalirsa stop
ve TP fiyatta genisler, $ tutarlari ayni kalir. 20:45 sunucuda (TR 23:45)
kapanir; gun bilgisi yeniden baslatmada korunur.

### Test (`Tools/research/altin_10.py`, sonuclar `altin_10_sonuc.csv`)

Altin 1 dk 2022 .. 2026-12-10, her sabah 200 $. Islem basi kar 20 / 40 $ x risk
karin 1 / 2 / 3 kati x stop %0.05 / 0.10 / 0.20 x giris (hemen trend / sinyal
bekle) x spread %0.01 / %0.02 = 72 ayar, gunde en fazla 20 islem.

- 72 ayarin hepsinde ortalama gun eksi. Islemlerin kazanma orani risk/(risk+kar)
  oranina esit ya da biraz alti (kar = risk iken %48); rastgele yonle de ayni:
  yon tahmini yok, her islem ~1 $ spread oder, islem arttikca kayip artar.
- 2022-2024 ortalamasi en iyi ayar (sinyal bekle, kar 20 / risk 20) gunde
  sadece 4.6 islem aciyor ve +200'e hic ulasmiyor (-5.1 $/gun). Gunde ~10
  islem icin "hemen" girisliler icinden en iyisi secildi (kar 20 / risk 20 /
  stop %0.20); 10 islem siniri 20'den iyi cikti:

| ayar (spread %0.01) | gunde islem | +200 $ gun 2022-24 / 2025-26 | 200 $ giden gun | ortalama gun 2022-24 / 2025-26 | 1-10 Aralik 2026 |
|---|---|---|---|---|---|
| **kar 20 / risk 20, en fazla 10** | 9.1 | %0.1 / %0.0 | %0.1 | -9.7 $ / -3.9 $ | +120 $ (0/8) |
| kar 20 / risk 20, en fazla 20 | 13.7 | %0.5 / %0.2 | %1.1 | -11.4 $ / -11.0 $ | -80 $ |
| kar 40 / risk 40, en fazla 10 | 8.7 | %5.8 / %8.1 | %11.8 | -18.4 $ / -7.8 $ | +280 $ (1/8) |
| kar 40 / risk 40, en fazla 20 | 11.6 | %10.0 / %16.6 | %18.1 | -20.9 $ / -12.7 $ | +3 $ (1/8) |
| kar 40 / risk 40, hedef +400 | 12.5 | %0.5 / %0.2 (+400) | %18.1 | -20.2 $ / -17.2 $ | -117 $ |

- Neden +200 zor: kar 20 ile +200 icin 10 islemin 10'unu kazanmak gerekir
  (%48 ile 1 000 gunde ~1 kez); kayiplar karlari siler.
- Karsilastirma: surum 23 (tek islem, +200 hedef) gunlerin %50'sinde +200,
  ortalama gun ~0 $. Kucuk karla cok islem altinda ne daha cok kazandiriyor ne
  de hedefe daha sik ulasiyor. Sadece demo.

### BTC'de (`Tools/research/btc_10.py`)

12 Aralik 2026 cumartesi (altin kapali) bot BTCUSDTm M1'e takildi; kurallar
sembolden bagimsiz calisir (0.20 lot, stop ~95 $ / TP ~100 $ fiyatta = -19 / +20 $).
Ayni test BTCUSDT 1 dk 2022 .. 2026-12-10, spread %0.0136, hafta sonu dahil:

| ayar | gunde islem | islem kazanma | +200 $ gun 2022-24 / 2025-26 | 200 $ giden gun | ortalama gun 2022-24 / 2025-26 | 1-10 Aralik 2026 |
|---|---|---|---|---|---|---|
| **kar 20 / risk 20, en fazla 10** | 9.7 | %47.2 | %0.2 / %0.0 | %0.5 | -11.4 $ / -9.9 $ | +440 $ (0/8) |
| ayni, rastgele yon | 9.7 | %47.2 | %0.3 / %0.1 | %0.2 | -11.8 $ / -9.0 $ | -120 $ |
| kar 40 / risk 40, en fazla 10 | 9.1 | %47.4 | %7.4 / %7.7 | %13.7 | -20.9 $ / -15.2 $ | +640 $ (2/8) |

- BTC'de sonuc altinla ayni: H1 trend yonu rastgele yonden iyi degil, gun
  ortalamasi ~-10 $ (spread), +200'e neredeyse hic ulasmiyor. Hafta sonu
  gunleri -14.4 $, hafta ici -9.0 $.

## 27 - Cok Islem 60+ (istek uzerine: "islem sayisi olabildince arttir, gunluk en az 60 islem acmali")

`Experts/BTC_27_Cok_Islem_60.mq5` — BTCUSDTm ya da XAUUSDm grafigine. Surum
26'nin kurallari, ama ilk islem de gun basinda hemen (H1 trend yonunde), her
islem +10 $ karda ya da -10 $ stopta kapanir ve kapaninca hemen yenisi acilir
(`InpMaxTrades` 200). Stop fiyatin %0.10'u (BTC ~48 $, altin ~3.7 $). Lot
adimi riski %20'den az asiyorsa ust adim alinir (altinda 3 ons = 11 $), yoksa
stop $ riski tutacak kadar acilir. Gun +200 $ / -200 $ (ya da kasa bitince)
durur, TR 23:45 kapanir.

### Test (`Tools/research/islem_60.py`, sonuclar `islem_60_btc.csv`, `islem_60_xau.csv`)

1 dk 2022 .. 2026-12-10, her sabah 200 $. Islem basi +T / -T (T = 10 / 20 /
40 $) x stop %0.03 / 0.05 / 0.10 x en fazla 60 / 200 islem x (H1 trend / rastgele
yon). BTC hafta sonu dahil, spread %0.0136; altin spread %0.01 ve %0.02.
Secim (onceden): gunde ortalama 60+ islem acan ayarlardan 2022-2024 ortalamasi
en iyi olan: +10 / -10, stop %0.10, en fazla 200.

| sembol / ayar | gunde islem | islem kazanma | +200 $ gun 2022-24 / 2025-26 | 200 $ giden gun | ortalama gun 2022-24 / 2025-26 | 1-10 Aralik 2026 |
|---|---|---|---|---|---|---|
| **BTC +10 / -10, stop %0.10** | 112 | %44.3 | %0.2 / %0.1 | %49.5 | -133.5 $ / -116.8 $ | -1 439 $ (0/8) |
| BTC ayni, rastgele yon | 108 | %43.8 | %0.3 / %0.6 | %55.1 | -138.1 $ / -121.8 $ | -1 845 $ |
| BTC +10 / -10, stop %0.05 | 95 | %39.9 | %0 / %0 | %91.0 | -189.8 $ / -185.5 $ | -1 970 $ |
| BTC +20 / -20, stop %0.10 | 64 | %44.3 | %6.0 / %7.0 | %76.4 | -149.4 $ / -133.1 $ | -1 176 $ (2/8) |
| altin +10 / -10, stop %0.10 | 57 | %45.6 | %0.0 / %0.6 | %2.1 | -40.3 $ / -66.5 $ | -667 $ (1/8) |
| altin +10 / -10, stop %0.05 | 97 | %41.5 | %0.1 / %0 | %59.1 | -155.6 $ / -174.1 $ | -1 576 $ |
| (surum 26 BTC, en fazla 10 islem) | 9.7 | %47.2 | %0.2 / %0 | %0.5 | -11.4 $ / -9.9 $ | +440 $ |

- Her islem spreadi oder: +10 / -10, stop %0.10 ile BTC'de islem basi ~1.2 $;
  112 islem = gunde ~-130 $. Stop kisaldikca spread payi buyur, kazanma orani
  duser (%0.03 stopta %36). Trend yonu rastgele yonden iyi degil.
- 60 islemle +200 icin net 20 islem fazla kazanmak gerekir; bu neredeyse hic
  olmuyor (%0.2), gunlerin yarisinda 200 $ gidiyor.
- Sonuc: gunde 60+ islem testlerdeki en kotu secenek. Hedefe en sik ulasan
  surum 23 (altin, tek islem, gunlerin %50'si +200). Sadece demo.

## Gunluk hedef secimi (surum 23, `Tools/research/hedef_tablo.py`)

Istek: "gunluk cok kazansin da". Surum 23 (altin, gunde tek islem, stopta ~197 $,
stop %0.15) `InpDailyTarget` ile hedef buyutulebilir; hedef buyudukce ulasma
sansi duser. Altin 1 dk 2022 .. 2026-12-10, spread %0.01, her sabah 200 $:

| InpDailyTarget | hedefe ulasan gun | teori 197/(197+hedef) | 200 $ giden gun | ortalama gun |
|---|---|---|---|---|
| +50 $ | %75.4 | %79.8 | %24.6 | -10.8 $ |
| +100 $ | %63.3 | %66.3 | %36.7 | -8.9 $ |
| **+200 $** | **%49.9** | %49.6 | %50.1 | +1.3 $ |
| +400 $ | %32.9 | %33.0 | %66.8 | +0.2 $ |
| +600 $ | %23.9 | %24.7 | %75.1 | -3.3 $ |
| +1000 $ | %14.6 | %16.5 | %80.3 | +7.3 $ |

- Her hedefte ortalama gun ~0: kazanilan gunler kaybedilen gunleri ancak
  karsilar. Her gun cok kazandiran bir ayar bulunmadi (surum 1-27).
- Kasa 200 $'dan azsa sans da duser (140 $ ile +200 hedef ~%41).

## 28 - Bol Islem, Gunluk Zarar 30 $ (istek uzerine: "200 dolari gunluk kaybetmicez, bol islemli en cok kazanci alcaz")

`Experts/BTC_28_Bol_Islem_Zarar_30.mq5` — BTCUSDTm ya da XAUUSDm grafigine.
Surum 27 gibi bol islem (gun basinda hemen H1 trend yonunde, her islem
kapaninca hemen yenisi, +10 / -10 $), ama bugun 30 $ gidince o gun durur
(`InpDailyLossUSD`; son islemin riski kalan hakla sinirli). Gun +200 $ olunca
durur; hedefsiz calissin isterseniz `InpDailyTarget` = 100000. Stop %0.20.

### Test (`Tools/research/kayip_sinir.py`, sonuclar `kayip_sinir_btc.csv`, `kayip_sinir_xau.csv`)

1 dk 2022 .. 2026-12-10, her sabah 200 $. Islem +10 / 20 / 40 $ (risk ayni) x
stop %0.10 / 0.20 x gunluk zarar 30 / 50 / 100 $ x hedef yok / +200 $; BTC
(hafta sonu dahil, spread %0.0136) ve altin (spread %0.01). Secim (onceden):
gunde 20+ islem acanlar icinde 2022-2024 ortalamasi en iyi olan.

| sembol / ayar | gunde islem | -zarar siniri gun | arti gun | +200 gun | ortalama gun 2022-24 / 2025-26 | 1-10 Aralik 2026 |
|---|---|---|---|---|---|---|
| **BTC +10/-10, stop %0.20, zarar 30, hedef 200** | 24 | %77 | %19 | %1.0 | -14.5 $ / -11.3 $ | +40 $ (2/8 arti) |
| BTC ayni, rastgele yon | 23 | %79 | %19 | %0.3 | -15.6 $ / -10.7 $ | -300 $ |
| BTC ayni, zarar 50 | 35 | %64 | %25 | %1.2 | -21.8 $ / -16.7 $ | -102 $ |
| BTC ayni, zarar 100 | 54 | %33 | %30 | %1.2 | -31.9 $ / -25.4 $ | -452 $ |
| BTC ayni, hedefsiz | 24 | %77 | %19 | %0.2 | -15.0 $ / -11.7 $ | +160 $ |
| altin +10/-10, stop %0.10, zarar 30 | 20 | %80 | %14 | %0 | -17.4 $ / -19.8 $ | -240 $ |
| (en iyi ortalama, az islem: altin +40/-40, stop %0.20, zarar 30, hedef 200) | 3.5 | %82 | %16 | %7.3 | -4.1 $ / -1.1 $ | -10 $ |

- 72 ayarin hepsinde ortalama gun eksi. Zarar siniri kuculdukce gunluk kayip
  kuculur ama bol islemle gun sonuna kadar beklemek gunlerin cogunu o sinira
  getirir: her islem spread oder, yon rastgeleden iyi degil.
- Hedefsiz calismak (kari kosturmak) ortalamayi degistirmiyor.
- 140 $ kasa bu ayarla ortalama ~10 gunde, art arda 5 kotu gunde (gunlerin
  %77'si kotu) biter. Sadece demo.

## 29 - Bol Islem Rejim (istek uzerine: "daha cok islem olmali, boyle ne kazancaz gunluk")

`Experts/BTC_29_Bol_Islem_Rejim.mq5` — BTCUSDTm ve ETHUSDm grafigine AYRI AYRI.
Surum 18 / 21 kurallari (rejim + 9 kol, testte her yil arti kalan tek kural
seti), sadece OTO ayarlar farkli: BTC grafiginde 470 $ (~0.01 lot) ve bakiyeye
gore en fazla 2 / 3 / 9 pozisyon (surum 18 ile ayni); ETH grafiginde pozisyon
150 $ ve en fazla 9. Magic 20261260 (surum 18 / 21 ile karismaz).

### Test (`Tools/research/daha_cok_islem.py`)

Islem sayisi, ayni anda acik pozisyon siniri ve sembol sayisiyla artar. EA
kopyasi, 200 $ TEK hesap, 57 ay basi baslangic -> 2026-12-01 (IYIMSER: acik
pozisyonun mum ici zarari sayilmaz). BTC spread %0.0136, ETH / BNB / TRX %0.03.
Secim (onceden): 57'den en fazla 3'u biten ayarlar icinde en cok islem; bunu
sadece surum 21 gecti (6 islem). Daha cok islem isteyene en yakin ayar:

| ayar ($ pozisyon / en fazla pozisyon) | gunde islem | ortalama gun | biten | son medyan | 1-10 Aralik 2026 |
|---|---|---|---|---|---|
| BTC 470/2 (surum 18) | 3.1 | +0.43 $ | 0/57 | 592 $ | +202 $ |
| BTC 470/2 + ETH 235/2 (surum 21) | 6.0 | +0.59 $ | 3/57 | 648 $ | +163 $ |
| **BTC 470/2 + ETH 150/9 (surum 29)** | **10.1** | **+1.13 $** | 5/57 | 794 $ | +155 $ |
| ayni, ETH spread %0.05 | 10.1 | +0.93 $ | 12/57 | 575 $ | +153 $ |
| BTC 470/2 + ETH 235/9 | 10.1 | +1.53 $ | 18/57 | 418 $ | +129 $ |
| BTC 470/9 | 7.3 | +2.09 $ | 18/57 | 819 $ | +376 $ |
| BTC 470/2 + ETH / BNB / TRX 150/9 | 22.4 | +1.94 $ | 21/57 | 354 $ | +328 $ |
| BTC 470/9 + ETH / BNB / TRX 150/9 | 26.6 | +3.59 $ | 26/57 | 696 $ | +502 $ |

- Kazanan kuralla islem arttikca ortalama gun de artiyor (gunde +0.4 $ -> +3.6 $),
  ama 200 $ hesapta ayni anda cok pozisyon hesabi bitirme olasiligini hizla
  buyutuyor. BNB / TRX'in artisi neredeyse tamamen 2024'ten (TRX +2 334 $).
- Gunde 200 $ hicbirinde yok (+200 gun en fazla %1.7). Ortalama 200 $/gun icin
  ~60 bin $ sermaye gerekir. Sadece demo.

## 30 - Sinirsiz Rejim (istek uzerine: "BTC'de de gunluk sinirsiz islem acsin")

`Experts/BTC_30_Sinirsiz_Rejim.mq5` — BTCUSDTm ve ETHUSDm grafigine ayri ayri.
Surum 18 kurallarinda gunluk islem siniri yok; islem sayisini ayni anda acik
pozisyon siniri belirliyor. Bu surumde OTO sinir her grafikte 9 (9 kolun
hepsi): BTC 470 $ (~0.01 lot), ETH 150 $. %5 risk siniri duruyor.

### Test (`Tools/research/btc_sinirsiz.py`)

EA kopyasi, TEK hesap, 57 ay basi baslangic (IYIMSER), BTC spread %0.0136:

| ayar | ETH spread | gunde islem | ortalama gun | 200 $ hesap: biten / son medyan | 140 $ hesap: biten / son medyan | 1-10 Aralik 2026 |
|---|---|---|---|---|---|---|
| surum 29 (BTC 470/2 + ETH 150/9) | %0.03 | 10.1 | +1.13 $ | 5/57 / 794 $ | 18/57 / 298 $ | +155 $ |
| **surum 30 (BTC 470/9 + ETH 150/9)** | %0.03 | **14.3** | **+2.79 $** | 23/57 / 663 $ | 29/57 / 0 $ | +329 $ |
| surum 30 | %0.05 | 14.3 | +2.58 $ | 23/57 / 629 $ | 30/57 / 0 $ | +327 $ |
| sadece BTC 470/9 | - | 7.3 | +2.09 $ | 18/57 / 819 $ | 31/57 / 0 $ | +376 $ |

- Islem sayisi ve ortalama gun artiyor ama 140-200 $ kasada hesaplarin yarisi
  bitiyor: 9 pozisyon ayni anda zarara girince kasa yetmiyor. Bu ayar ~1 000 $
  kasa icin uygun. Gunde 200 $ ortalama icin ~65 bin $. Sadece demo.

## 31 - Dakika 1000+ (istek uzerine: "BTC olan bot gunluk en az 1000 islem acmali")

`Experts/BTC_31_Dakika_1000.mq5` — BTCUSDTm. Surum 17'nin kurali M1'de: her 1 dk
mumunun ilk saniyelerinde tahmin edilen yone girer, mum bitince kapatir ve
yeniden girer: saatte 60, gunde ~1440 islem. Tahmin onceki mumun rengi
(`InpRule` ile H1 trend / ters / EMA20). Lot 0.01. Gun +200 $ olunca ya da
-100 $ gidince (`InpDailyLossUSD`) sabaha kadar durur.

### Test (`Tools/research/btc_1000.py`)

BTCUSDT 1 dk 2022-01 .. 2026-12-10, 47 000 $ fiyat, spread 6.40 $ / BTC (0.01
lotta islem basi 0.064 $), gunde 1439 islem:

| tahmin | dogru yon | islem basi (0.01 lot) | ortalama gun | arti gun | 1-10 Aralik 2026 |
|---|---|---|---|---|---|
| **onceki mum** | %49.2 | -0.059 $ | **-85.1 $** | %0.2 | -516 $ |
| H1 trend | %48.4 | -0.064 $ | -91.7 $ | %0.0 | -830 $ |
| ters | %48.0 | -0.069 $ | -98.9 $ | %0.0 | -1 290 $ |
| EMA20 | %48.1 | -0.063 $ | -90.5 $ | %0.0 | -784 $ |
| rastgele | %48.6 | -0.064 $ | -91.8 $ | %0.1 | -774 $ |

- 1 dk mumun yonu yazi-tura; her islem spreadi oder: 1440 islem x 0.064 $ =
  gunde ~-90 $ en kucuk lotta bile. Her yil ~-30 000 $, 5 yilda arti gun yok
  denecek kadar az. 0.05 lotta 200 $ gunlerin %99'unda ayni gun biter.
- 140-200 $ kasa 2-3 gunde biter. Sadece demo.

### "Kazanacak sekilde" (`Tools/research/btc_1000_kazan.py`, sonuclar `btc_1000_kazan.csv`)

1 dk BTC mumu ortalama %0.043 oynar; spread %0.0136. 1 dk tutulan islemin basa
bas olmasi icin yonu ~%66 dogru bilmek gerekir (bulunan: %48-49). Filtreli
kurallar: onceki 1 dk mumu buyukse (son 1 gunun %0 / 50 / 80 / 90 / 95 / 99
yuzdeligi) devam ya da ters yone gir, 1 / 5 / 15 / 60 dk tut = 48 ayar.

- 48 ayarin HEPSI hem 2022-2024'te hem 2025-2026'da islem basi eksi
  (-0.5 .. -2.2 bp; spread 1.36 bp). Yani spread oncesi kazanc ~0: dakika
  hareketinde spreadi asan bir yon bilgisi bulunamadi.
- Filtre sikilastikca dogru yon %54'e cikiyor ama islem sayisi gunde 17'ye
  iniyor ve yine eksi. Gunde 1000+ islem acan en iyi ayar (filtresiz, 1 dk,
  devam = surum 31): 0.01 lotta gunde -83 $.
- Sonuc: gunde 1000 islemle kazanan kural bu veride YOK; yeni surum
  yazilmadi. Testte kazanan tek bol islemli bot surum 29 (gunde ~10 islem).

## 32 - BTC Hedef 300 (istek uzerine: "gunluk kazanc en az BTC'de 300 dolar olmali")

`Experts/BTC_32_Hedef_300.mq5` — BTCUSDTm. Surum 9 ile ayni (gunde tek islem,
sinyal ya da 3 saat sonra H1 trend, stop %0.5, stopta kasanin tamami eksi 3 $
gider, TP tam hedefte), varsayilan hedef +300 $. Kasada ne varsa riske girer.

### Test (`Tools/research/btc_300.py`)

BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil 1 774 gun, spread %0.0136:

| kasa / hedef | hedefe ulasan gun | teori | kasa giden gun | ortalama gun | 1-10 Aralik 2026 |
|---|---|---|---|---|---|
| 200 $ / +200 | %49.6 | %49.6 | %46.4 | +8.0 $ | +1 603 $ (9/10) |
| **200 $ / +300** | **%38.4** | %39.6 | %54.9 | **+9.5 $** | +2 006 $ (8/10) |
| 200 $ / +400 | %31.1 | %33.0 | %60.3 | +11.0 $ | +1 015 $ (5/10) |
| 140 $ / +300 | %29.0 | %31.4 | %61.7 | +7.1 $ | +815 $ (5/10) |

- Hedef +300, her sabah 200 $ (kayipta yeniden yatir, kazancta cek): yillara
  gore ortalama gun 2022 -7.1, 2023 -7.2, 2024 +14.7, 2025 +20.4, 2026 +31.8 $.
  En uzun kayip serisi 13 gun; en buyuk nakit dususu 14 413 $ (bu plani
  surdurmek icin gereken yedek). Hedef +200'de 4 630 $.
- 1-10 Aralik 2026'daki 8/10 dusen piyasada trend yonunun tutmasindan; siradan
  degil. Uzun vadede gunlerin ~%55'inde 200 $ gider. Sadece demo.

### Kasa riski % (InpRiskFrac) dusuk olursa (`Tools/research/btc_risk_payi.py`)

13 Aralik 2026: ilk islem stop oldu, hesap bitti. Ayni test, 200 $ hesap:

| hedef / kasa riski | hedef gunu | kayip gunu | ortalama gun | 30 gun para cekmeden: hesap bitti | 30. gun medyan |
|---|---|---|---|---|---|
| +300 / %100 (varsayilan) | %38.4 | %54.9 | +9.5 $ | 58/58 | 3 $ |
| +300 / %25 | %7.1 | %69.3 | +4.3 $ | 24/58 | 22 $ |
| +300 / %10 | %0.3 | %70.3 | +1.0 $ | 2/58 | 142 $ |
| +100 / %10 | %9.9 | %68.5 | +1.7 $ | 1/58 | 179 $ |
| +50 / %10 | %24.9 | %63.8 | +1.0 $ | 1/58 | 203 $ |

- Varsayilan ayarla kar cekilmeden 30 gun boyunca hesap ayakta kalan baslangic
  yok (58/58 bitti). Kasa riski %10'da hesap neredeyse hic bitmiyor ama +300
  hedefi 300 gunde bir tutuyor.

### Yon testi (`Tools/research/yon_testi.py`, istek: "yon yanlis giriyor, gelistir")

Ayni tek atis (200 $, hedef +300, stop %0.5), 27 yon kurali: H1/H4/D1 trend ve
tersi, dunku ve haftalik yon ve tersi, RSI ve Bollinger ters, %0.2/%0.4 kirilim
(iki yone bekleyen emir) ve tersi, Asya seansi kirilimi, ust zaman dilimi
filtreleri, H1+H4+D1 oyu. Adil oyunda hedef gunu %39.6, rastgele yon %36.5
(spread ve gun sonu kapanislari yuzunden).

| kural | 2022-24 hedef gunu / ort gun | 2025-26 hedef gunu / ort gun | tum donem ort gun |
|---|---|---|---|
| rastgele (20 deneme) | %36.5 / -4.1 $ | %36.3 / -1.5 $ | -3.1 $ |
| **surum 32 (simdiki)** | %37.0 / +0.4 $ | %40.6 / +23.4 $ | **+9.5 $** |
| surum 32 + H4 filtresi | %27.4 / -2.5 $ | %30.9 / +24.5 $ | +8.2 $ |
| H1+H4+D1 oyu | %38.2 / +4.1 $ | %39.3 / +14.1 $ | +8.1 $ |
| Asya kirilimi | %36.6 / +4.1 $ | %38.5 / +13.8 $ | +7.9 $ |
| 2022-24'un en iyisi: dunun tersi | %38.4 / +6.4 $ | %34.2 / -10.9 $ | - |

- Surum 32'nin yonu 27 kuralin tum donemde en iyisi; yeni surum yapilmadi.
- 2022-24'te ters (ortalamaya donus) kurallar, 2025-26'da trend kurallari
  kazandi; once secilen kural sonra kaybetti.
- Gun sonunda fiyat bot yonunde olan gun %51.2 (yazi-tura). Stop olan gunlerin
  %35'inde fiyat gun sonunda yine bot yonundeydi: yon dogru, stop once geldi.

## 33 - BTC Sabah Hedef 300 (istek uzerine: "yanlis sinyal buluyor")

`Experts/BTC_33_Sabah_Hedef_300.mq5` — BTCUSDTm. Kullanicinin ekrani: surum 32,
12 Aralik 22:20 sunucu (TR 01:20) alis, ~25 dk sonra stop, fiyat sonra 47 420'ye
dustu. Surum 32 gun basindan 3 saat sonra sinyal yoksa trend yonunde giriyordu;
bot gece eklenince bu sure coktan gectigi icin HEMEN girdi. Testlerde giris hep
sabah (sunucu 05:00-08:00) ve islem 20:45 sunucuda kapaniyordu.

Surum 33'te degisen sadece saat sinirlari:

- Son giris gun basindan 195 dk sonra (sunucu 08:15 = TR 11:15). Daha gec
  eklenirse o gun girmez, panelde "Giris saati gecti" yazar, ertesi sabah baslar.
- Acik islem sunucu 20:45'te (TR 23:45) kapanir.

### Saat testi (`Tools/research/saat_testi.py`)

H1 trend yonunde tek atis, 200 $, hedef +300, stop %0.5, islem en fazla 15 sa 45 dk:

| giris (sunucu / TR) | 2022-24 ortalama gun | 2025-26 ortalama gun |
|---|---|---|
| 08:00 / 11:00 (surum 32/33 trend girisi) | +11.7 $ | +27.7 $ |
| 16:00 / 19:00 | +11.7 $ | +11.9 $ |
| 20:00 / 23:00 | -14.1 $ | -27.4 $ |
| 21:00 / 00:00 | -11.6 $ | -15.0 $ |
| 22:00 / 01:00 (ekrandaki islem) | +3.9 $ | -20.5 $ |
| 00:00 / 03:00 | -10.0 $ | -17.9 $ |

Gece girisleri iki donemde de zayif. Sabah sinirlari surum 32'nin test
edildigi hali; sonuclar `btc_300.py` ile ayni: +300 gun %38.4, kasa giden gun
%54.9, ortalama gun +9.5 $. Yon degismedi (yon testinde en iyi kural bu).

### Sure testi (`Tools/research/sure_testi.py`, soru: "yuksek lot girip neden aksama kadar bekliyoruz")

Surum 33 tek atisi, 200 $, hedef +300. Bot aksami beklemez: TP (+300) ya da stop
gelince kapanir; islem suresi medyani 169 dk, aksam 23:45 kapanisina kalan gun
%6.6. Lot zaten en buyuk hali (stopta kasa gider); daha buyuk lot = daha dar stop.

| stop % / lot (200 $) | en fazla tutma | +300 gun | stop gun | sure medyan | ortalama gun |
|---|---|---|---|---|---|
| 0.10 / 2.76 | aksam | %37.0 | %63.0 | 8 dk | -13.3 $ |
| 0.20 / 1.47 | aksam | %39.2 | %60.1 | 29 dk | -0.7 $ |
| 0.30 / 1.00 | aksam | %40.1 | %58.1 | 63 dk | +6.6 $ |
| **0.50 / 0.61 (surum 33)** | aksam | %38.4 | %54.9 | 169 dk | **+9.5 $** |
| 0.50 / 0.61 | 60 dk | %8.8 | %15.1 | 60 dk | -0.1 $ |
| 0.50 / 0.61 | 120 dk | %15.1 | %25.3 | 120 dk | +6.8 $ |

Dar stop islemi kisaltir ama spread (%0.0136) stopun buyuk payini yer; sureyi
kesmek +300 gununu azaltir. Simdiki ayar tum donemde en iyisi.

## 34 - BTC Kucuk Kar (istek uzerine: "tek islemden de o kari alamayiz, kucuk karla devam edecegiz")

`Experts/BTC_34_Kucuk_Kar.mq5` — BTCUSDTm. Surum 28'in cok islem iskeleti,
surum 33'un sabah girisi ve gun sonu:

- Ilk islem TR 08:00-11:15 (M15 sinyali, yoksa TR 11:00'de). Gec eklenirse o
  gun girmez.
- Her islem kapaninca hemen yenisi; her islem H1 trend (EMA50) yonunde.
- Islem basina +10 $ net hedef, stop fiyatin %0.5'i, lot stopta 10 $ gidecek
  kadar (BTC 47 700'de 0.04 lot).
- Gun -50 $ ya da +300 $ olunca durur; TR 23:45'te acik islem kapanir.

### Test (`Tools/research/kucuk_kar.py`, `kucuk_kar.csv`, `kucuk_kar.txt`)

BTCUSDT 1 dk 2022-02 .. 2026-12-10, hafta sonu dahil, spread %0.0136, 200 $
hesap. 192 ayar (islem +10/20/30/50 $, risk 1-3 kati, stop %0.1-0.5, gunluk
zarar 50/100 $, yon sabit / H1 trend): 2022-24'te 189'u eksi. Iki donemde de
arti 3 ayar var, hepsi stop %0.5 + H1 trend:

| islem / risk / gunluk zarar | islem/gun | ort gun 2022-24 / 2025-26 | +300 gun | -L gun | 200 $ hesap 30 gunde biten | 140 $ |
|---|---|---|---|---|---|---|
| **+10 / 10 / 50 (surum 34)** | 12.2 | +0.43 / +0.55 $ | %0 | %4.9 | 9/58 (medyan 235 $) | 19/58 |
| +20 / 20 / 100 | 12.8 | +0.52 / +1.33 $ | %0.2 | %4.5 | 31/58 | 40/58 |
| +30 / 30 / 100 (2022-24 en iyisi) | 11.1 | +0.60 / +2.86 $ | %2.0 | %9.5 | 40/58 | 48/58 |

- Surum 34 yillara gore ortalama gun: 2022 -2.16, 2023 +1.54, 2024 +1.69,
  2025 +0.75, 2026 +0.32 $. 1-10 Aralik 2026: +244 $.
- Dar stop (kucuk hareketle kucuk kar) en kotu: stop %0.1 ayarlari ortalama
  -63 $/gun. Kucuk kar gunluk sonucu buyutmuyor, sifira yaklastiriyor.

## 35 - BTC Hemen Kucuk Kar (istek uzerine: "kar hedefine az tut diyorum, islem acmiyor")

`Experts/BTC_35_Hemen_Kucuk_Kar.mq5` — BTCUSDTm. Surum 34 ilk islemi sadece
sabah TR 08:00-11:15'te aciyordu (once 3 saat sinyal bekliyordu); ogleden sonra
eklenince ertesi sabahi bekliyordu. Surum 35:

- Grafige eklenince HEMEN H1 trend (EMA50) yonunde girer; her islem kapaninca
  hemen yenisi; gece gunduz (gun TR 08:00'de yenilenir, acik islem kapanir).
- Islem basina +5 $ net, stop fiyatin %0.5'i, lot stopta 5 $ gidecek kadar
  (BTC 47 700'de 0.02). Risk en kucuk lota yetmezse kalan gunluk zarar hakki
  yetiyorsa 0.01 lotla acar.
- Gun -30 $ olunca durur (+300 $ olunca da).

### Test (`Tools/research/hemen.py`, `hemen.txt`)

| ayar | islem/gun | ort gun 2022-24 / 2025-26 | -L gun | 200 $ hesap 30 gunde biten |
|---|---|---|---|---|
| **+5 / risk 5 / -30, 24 saat (surum 35)** | 18.1 | -0.07 / -1.06 $ | %4.4 | 2/58 |
| +5 / risk 5 / -30, TR 08:00-23:45 | 13.2 | +0.01 / -0.10 $ | %2.9 | 2/58 |
| +10 / risk 10 / -50, TR 08:00-23:45 | 13.0 | -0.40 / +0.54 $ | %5.9 | 10/58 |
| +5 / risk 10 / -50 (hedef riskten kucuk) | 23.2 | -2.70 / -1.54 $ | %5.0 | 15/58 |
| +3 / risk 10 / -50 | 34.8 | -6.31 / -5.24 $ | %5.9 | 31/58 |

- Kar hedefi riskten kucuk olunca islem sayisi artar, sonuc kotulesir.
- Gece de islem: biraz daha kotu (~1 $/gun) ama bot her saatte islem acar.
  Sadece TR 08:00-23:45 icin InpDayEndHour = 20 yapin.

### Al-cik testi (`Tools/research/al_cik.py`, soru: "kisa mesafe yuksek lot girip al cik yapsa?")

Sabit yuksek lot, kisa TP / stop (fiyat $), durmadan tekrar, gun -200 $ (kasa) ya
da +300 $ olunca durur, TR 08:00-23:45. Spread 1 lotta ~6.5 $ (her islemde).

| lot | TP / stop (fiyat $) | yon | islem/gun | kazanan islem | ort gun 2022-24 / 2025-26 | -200 $ gun |
|---|---|---|---|---|---|---|
| 1.0 | 20 / 20 | H1 trend | 34 | %43.8 | -189 / -200 $ | %96 |
| 1.0 | 20 / 20 | rastgele | 33 | %43.6 | -190 / -200 $ | %96 |
| 1.0 | 20 / 50 | H1 trend | 24 | %63.4 | -159 / -200 $ | %91 |
| 1.0 | 50 / 50 | H1 trend | 18 | %46.4 | -95 / -156 $ | %80 |
| 0.5 | 20 / 20 | H1 trend | 64 | %43.7 | -184 / -200 $ | %92 |

Trend yonu rastgeleden farksiz; spread yuzunden 20 $'lik islemde basabas icin
%57 kazanmak gerekir. Yeni surum yapilmadi.

### Mikro analiz (`Tools/research/mikro_analiz.py`, istek: "mikro analiz yapsa yonu bulur")

BTCUSDT 1 dk, 2022-01 .. 2026-11, her 5 dakikada bir ornek (~520 000). Ozellikler:
1-240 dk getiriler, oynaklik, mum govdesi / fitilleri, 15-240 dk aralikta konum,
1 dk EMA20/60/240'a uzaklik, H1 trend, saat; ikinci modelde Binance emir akisi
(taker alis / satis dengesi 1-60 dk, hacim ve islem sayisi patlamasi; MT5'te yok).
Hedef: girişten sonra fiyat once +%d mi -%d mi gider. LightGBM ve lojistik,
ogrenme 2022-01..2024-06, ayar 2024-07..12, TEST 2025-01..2026-11.

| bariyer (BTC 47 800'de) | basabas dogruluk | mum, tum sinyaller | mum, en emin %5 | mum + emir akisi, en emin %5 |
|---|---|---|---|---|
| %0.10 (~48 $) | %56.8 | %51.1 | %52.3 | %52.9 |
| %0.25 (~120 $) | %52.7 | %50.6 | %51.9 | %52.1 |
| %0.50 (~240 $) | %51.4 | %49.5 | %49.0 | %50.5 |

- Hicbir model, hicbir guven esiginde basabasi gecmedi; her islem ortalama
  eksi (spread). Emir akisi 0.5-1 puan ekliyor ama yetmiyor ve MT5'te yok.
- %0.50'de model neredeyse hic ogrenemedi (2-5 agac): o mesafede yon ~yazi-tura.
- En etkili ozellikler mikro degil: gunun saati ve 4 saatlik hareket.
- Yeni surum yapilmadi.

### Dalgali piyasa filtresi (`Tools/research/dalgali_filtre.py`, sikayet: "bot onceki gibi gidiyor")

Ekran: surum 35 SELL 47 799 stop (~48 034), hemen ardindan tepede BUY 48 067:
yatay piyasada trend takibi iki yonde de yakalanir. Surum 35 ayarina filtre
(sadece H1 trend gucluyken gir; ya da yatayda ortaya donus yonunde gir):

| filtre | islem/gun | ort gun 2022-24 / 2025-26 | -30 $ gun |
|---|---|---|---|
| yok (surum 35) | 17.7 | -1.00 / -1.58 $ | %5.2 |
| H1 |kapanis-EMA50| > 2 ATR | 10.5 | -0.97 / -1.04 $ | %1.2 |
| H1 |kapanis-EMA50| > 3 ATR | 6.7 | -0.13 / -0.42 $ | %0.6 |
| H1 Bollinger(50) disi (2.5) | 2.7 | +0.10 / -0.53 $ | %0.4 |
| rejim (yatayda ters) 2.0 | 17.1 | -1.34 / -1.93 $ | %7.0 |

Filtreler islemi ve kaybi azaltiyor, arti yapmiyor; yatayda ters islem daha
kotu. Yeni surum yapilmadi. Testlerde iki donemde de arti olan cok islemli tek
kural seti surum 18 (surum 21 / 29 / 30).

## 36 - Altin Trend Kar (istek uzerine: "altinda bol islemli saglam kazanc veren bot")

`Experts/BTC_36_Altin_Trend_Kar.mq5` — XAUUSDm. Surum 35 iskeleti, altin ayarlari:
eklenince hemen H1 trend (EMA50) yonunde girer, her islem kapaninca yenisi;
islem +20 $ net / stop fiyatin %0.5'i (0.01 lot = 1 ons, ~18 $ risk); gun -60 $
ya da +300 $ olunca durur; TR 08:00-23:45, 23:45'te kapanir; piyasa kapaliysa
(hafta sonu) bekler.

### Test (`Tools/research/altin_bol.py`, `altin_bol.csv`, `altin_bol.txt`)

XAUUSD 1 dk 2022-01 .. 2026-12-10, hafta ici, 200 $ hesap, spread %0.01. 120 ayar
(H1 trend / tersi / M15 Bollinger ortaya donus / Bollinger kirilim; islem
+10/20/40 $; stop %0.1-0.5; gunluk zarar 30/60 $): 2022-24'te 108'i eksi.

| ayar | islem/gun | ort gun 2022-24 / 2025-26 |
|---|---|---|
| trend +10 $ stop %0.1 gunluk -60 (bol islem) | 35.2 | -21.04 / -25.60 $ |
| trend +10 $ stop %0.2 gunluk -60 | 14.7 | -3.31 / -4.23 $ |
| **trend +20 $ stop %0.5 gunluk -60 (surum 36)** | 3.5 | +0.44 / +1.60 $ |
| trend +40 $ stop %0.3 gunluk -30 (2022-24 en iyisi) | 2.8 | +1.05 / -0.99 $ |
| Bollinger(20, 2.5) ortaya donus +20 $ stop %0.5 | 1.2 | +0.09 / +0.23 $ |

- Surum 36 yillar: 2022 +0.83, 2023 +0.29, 2024 +0.22, 2025 -0.15, 2026 +3.51 $/gun.
  1-10 Aralik 2026: -18 $. Spread %0.006'da +0.71 / +2.21 $, %0.02'de -0.29 / -0.29 $.
- 1 ay para cekmeden: 200 $ hesap 57 baslangicin 6'sinda islem acamaz hale gelir
  (medyan 224 $); 500 $ hesapta 0/57.

## 37 - Altin 10 Islem (istek uzerine: "0.03 ayni anda 10 islem, kar hedefi 30 $, mikro analizle al cik")

`Experts/BTC_37_Altin_10_Islem.mq5` — XAUUSDm, HEDGE hesap gerekir. Her yeni 1 dk
mumda kapanan mumlara bakar (mikro sinyal, varsayilan: son 15 dk yonu; girdiden
son 5 dk / 1 dk EMA20-50 / 5 dk + H1 trend / H1 trend secilebilir). Acik islem
10'dan azsa o yonde 0.03 lot acar (mumda en fazla 1): TP +30 $ net (spread dahil,
~10 $ fiyat), stop TP mesafesinin 2 kati (~20 $ fiyat, ~60 $). Gunun kapanan +
acik kar/zarari -60 $ olunca ya da +300 $ olunca hepsini kapatir, o gun biter.
TR 08:00-23:45 (sunucu 05:00-20:45), 23:45'te kapanir. Eklenince ilk tikte son
kapanan mumun sinyaliyle hemen girer; gece eklenirse panelde "Gun sonu. Yeni
islem 05:00 sunucu (TR 08:00)" yazar.

### Test (`Tools/research/altin_10_acik.py`, `altin_10_acik.csv`, `altin_10_acik.txt`)

XAUUSD 1 dk 2022-01 .. 2026-12-10, hafta ici, spread %0.01 (~0.37 $). 7 sinyal
(son 5 dk, tersi, son 15 dk, 1 dk EMA20/50, 5 dk + H1 trend, H1 trend, rastgele)
x stop 0.5 / 1 / 2 kat x gunluk zarar 60 / 100 / 150 $: rastgele haric 54 ayarin
54'u de 2022-24'te eksi. 10 x 0.03 lot = 0.30 lot (30 ons): fiyat 2 $ ters
gidince gun -60 $.

| ayar | islem/gun | ort gun 2022-24 / 2025-26 | -L gun | +300 gun | 1-10 Ara |
|---|---|---|---|---|---|
| **son 15 dk, stop x2, gun -60 (surum 37)** | 12.3 | -1.41 / +3.18 $ | %76 | %16.5 | -206 $ |
| son 5 dk, stop x2, gun -60 | 13.9 | -6.19 / +0.91 $ | %71 | | -172 $ |
| H1 trend, stop x1, gun -150 | 11.6 | -3.17 / +4.56 $ | %63 | %33 | -913 $ |
| rastgele, stop x1, gun -60 | 22.1 | -15.21 / -32.06 $ | %71 | | -138 $ |
| 1 dk EMA, stop x2, gun -300 | 13.1 | +4.24 / +8.83 $ | %41 | | -653 $ |
| 1 dk EMA, stop x2, gun -1 000 | 18.4 | +21.62 / -23.76 $ | %9 | | -177 $ |

- Surum 37 yillar: 2022 -11.61, 2023 -4.18, 2024 +10.66, 2025 +1.83, 2026 +4.66 $/gun.
  Gun dagilimi: medyan -63 $, en kotu -250 $ (hizli mumda -60'in otesine kayar).
  Spread %0.006'da +2.62 / +5.92 $, %0.02'de -9.80 / -4.04 $.
- 22 islem gunu para cekmeden: 200 $ -> 112 baslangicin 89'unda kasa erir;
  500 $ -> 52/112; 1 000 $ -> 16/112 (medyan 919 $).
- Gunluk zarar 300 $ ile EMA ayari iki donemde de arti ama iki donem gorulerek
  bulundu; o genis grupta 2022-24'un en iyisi (zarar 1 000 $) 2025-26'da eksi.
- Ortalama gun ~0: gunlerin cogu -60 $, bazen +300 $. Gunde 300 $ yok. Sadece demo.

## 38 - Altin 10 dk Yon (istek uzerine: "mikro analizle en gec 10 dk'da yon bulmali")

`Experts/BTC_38_Altin_10dk_Yon.mq5` — surum 37 + sure siniri (`InpMaxHoldMin` = 10):
her islem 10 dk icinde TP'ye (+30 $) gitmezse 10. dakikada kapanir. Varsayilan
sinyal 1 dk EMA20/EMA50; girdiden son 5/15 dk yonu ya da tersi, H1 trend
secilebilir. Eklenince ilk tikte girer. Panelde "Sure siniri / en eski" satiri.

### Test (`Tools/research/altin_10dk.py`, `altin_10dk.txt`)

XAUUSD 1 dk 2022-01 .. 2026-12-10, islem saatleri, sonraki mumun acilisinda gir,
10. mumun kapanisinda cik. Altin 10 dk'da ortalama 1.0-1.3 $ (2022-24) / 2.4-4.4 $
(2025-26) gidiyor; spread %0.01 ile basabas dogruluk %59.2 / %55.8.

| yontem | 10 dk yon dogru 2022-24 / 2025-26 | islem basi $ (0.03 lot) |
|---|---|---|
| son 1 / 5 / 15 dk yonu | %49.0-49.5 / %48.9-49.3 | -0.63 .. -1.29 |
| son 1 / 5 / 15 dk tersi | %50.5-51.0 / %50.7-51.1 | -0.59 .. -1.13 |
| 1 dk EMA20/50 | %49.5 / %49.2 | -0.59 / -1.15 |
| H1 trend | %50.5 / %51.0 | -0.55 / -0.96 |
| LightGBM, hepsi (2025-26 hic gorulmemis) | %51.2 dogrulama / %51.4 | -0.70 / -1.04 |
| LightGBM, en emin %3 | %53.2 / %54.4 | -0.79 / -0.56 |
| lojistik, en emin %10 | %51.7 / %53.4 | -0.70 / -0.67 |

Bot (0.03 lot, en fazla 10 acik, en gec 10 dk, TP +30 $, gun -60 / +300 $):

| sinyal | islem/gun | ort gun 2022-24 / 2025-26 | -60 gun | 1-10 Ara |
|---|---|---|---|---|
| **1 dk EMA20/50 (surum 38)** | 70.2 | -56.17 / -20.46 $ | %92.9 | -331 $ |
| H1 trend | 71.6 | -55.92 / -26.95 $ | %93.2 | -638 $ |
| son 15 dk | 74.0 | -60.42 / -28.26 $ | %94.9 | -219 $ |
| LightGBM en emin %30 (2024-2.yari -52.36) | 76.7 | ogrenme / -45.38 $ | %87.5 | +160 $ |
| rastgele | 85.2 | -62.28 / -64.16 $ | %99.5 | -591 $ |

10 dk siniri her islemi spread'e boguyor: surum 37 (sure siniri yok) -1.41 / +3.18 $/gun.
Varsayilan sinyal: 2022-24'te EMA ile H1 trend esit (-56.17 / -55.92 $), istek mikro
analiz oldugu icin 1 dk EMA. Sadece demo.

## En cok kazancli gun: botlarin karsilastirmasi (istek: "test et, iyi en cok kazancli gun olan EA bul")

`Tools/research/en_iyi_gun.py`, `en_iyi_gun.csv`, `en_iyi_gun.txt`. 22 bot ayni veride, varsayilan
ayarlariyla, gun gun: altin 2022-02 .. 2026-11 hafta ici (1 255 gun, spread %0.01), BTC 2022-02 ..
2026-11 her gun (1 774 gun, spread %0.0136). Her gun 200 $ ile baslar (surum 18 ailesi: sabit 0.01 lot,
kapanan islemin gunu). Kazancli gun = gunun kari > 0. "Iyi" = ortalama gun 2022-24 ve 2025-26'da arti.

| bot | kazancli gun | zararli gun | ort gun 2022-24 / 2025-26 | en kotu gun | arti yil | 200 $ 1 ay biten | 1-10 Ara |
|---|---|---|---|---|---|---|---|
| **36 Altin Trend Kar** | **%51.2** | %48.8 | +0.44 / +1.60 $ | -59.5 $ | 4/5 | %8.9 | -18 $ |
| 34 Kucuk Kar (BTC) | %49.7 | %50.3 | +0.43 / +0.55 $ | -50.0 $ | 4/5 | %6.3 | +244 $ |
| 32/33 Hedef 300 (BTC) | %42.5 | %57.5 | +0.35 / +23.40 $ | -197 $ | 3/5 | %72.3 | +2 006 $ |
| 09 Hedef Avcisi +400 (BTC) | %37.1 | %62.9 | +3.45 / +22.47 $ | -197 $ | 4/5 | %71.7 | +1 015 $ |
| 21 Coklu Sembol (BTC+ETH) | %32.3 | %57.3 | +0.84 / +0.23 $ | -97 $ | 4/5 | %0 | +163 $ |
| 29 Bol Islem Rejim (BTC+ETH) | %30.8 | %59.6 | +1.40 / +0.74 $ | -108 $ | 5/5 | %1.3 | +155 $ |
| 30 Sinirsiz Rejim (BTC+ETH) | %28.9 | %61.5 | +3.61 / +1.57 $ | -253 $ | 5/5 | %19.9 | +329 $ |
| 18 Rejim Kollar (BTC) | %28.5 | %50.2 | +0.53 / +0.29 $ | -68 $ | 5/5 | %0 | +202 $ |
| 23 Altin Kisa Hedef | %49.9 | %50.1 | -2.53 / +7.12 $ | -200 $ | 2/5 | %69.6 | +12 $ |
| 35 Hemen Kucuk Kar (BTC) | %45.8 | %54.2 | -0.07 / -1.07 $ | -30 $ | 2/5 | %0.6 | -27 $ |
| 37 Altin 10 Islem | %20.8 | %79.2 | -1.41 / +3.18 $ | -250 $ | 3/5 | %68.8 | -206 $ |
| 38 Altin 10dk Yon | %7.1 | %92.9 | -56.17 / -20.46 $ | -231 $ | 0/5 | %95.5 | -331 $ |

Diger botlar (22, 24-28, 31) iki donemde de arti degil; tam liste `en_iyi_gun.txt`.
Arti olanlar icinde en cok kazancli gun surum 36 (%51); hicbir bot gunlerin %52'sinden fazlasinda
kazanmiyor. Ortalama gunu en yuksek olanlar (surum 9, 32/33) gunlerin %57-63'unde 197 $ kaybediyor
(her gun 200 $ yeniden yatirmak gerekir). En saglami surum 18 / 29 (5 yilin 5'i arti, 200 $ hesap
neredeyse hic bitmiyor) ama gunlerin cogunda islem kapanmiyor ve kazanc gunde 1 $ civari.

## 39 - Altin 8 Islem (istek uzerine: "0.03 lot ayni anda 8 islem, kar hedefi 20 dolar")

`Experts/BTC_39_Altin_8_Islem.mq5` — surum 38 iskeleti (sure siniri kapali, `InpMaxHoldMin` = 0):
her yeni 1 dk mumda 1 dk EMA20 / EMA50 yonunde, acik islem 8'den azsa 0.03 lot; TP +20 $ net
(~6.7 $ fiyat), stop TP x2 (~13.3 $ fiyat, ~40 $); gun (kapanan + acik) -150 $ ya da +300 $
olunca hepsini kapatir; TR 08:00-23:45.

### Test (`Tools/research/altin_8_acik.py`, `altin_8_acik.csv`, `altin_8_acik.txt`)

altin_10_acik.py simulasyonu, en fazla 8 pozisyon, TP +20 $. 8 sinyal x stop 0.5/1/2 x gunluk
zarar 60/100/150 $: rastgele haric 63 ayarin 63'u 2022-24'te eksi.

| ayar | islem/gun | ort gun 2022-24 / 2025-26 | arti gun | -L gun | 1-10 Ara |
|---|---|---|---|---|---|
| **1 dk EMA, stop x2, gun -150 (surum 39)** | 13.6 | -2.76 / -5.38 $ | %35 | %61 | -348 $ |
| 5 dk + H1 trend, stop x2, gun -100 | 11.8 | -2.99 / +2.94 $ | %28 | %71 | -505 $ |
| H1 trend, stop x2, gun -60 | 10.5 | -4.98 / -1.26 $ | %19 | %81 | -635 $ |
| son 15 dk, stop x2, gun -60 | 12.5 | -6.95 / -8.07 $ | %18 | %79 | +229 $ |
| rastgele, stop x2, gun -60 | 19.2 | -12.81 / -29.20 $ | %24 | %72 | +284 $ |

- Surum 39 yillar: 2022 -1.12, 2023 -27.47, 2024 +20.25, 2025 -2.39, 2026 -8.64 $/gun; en kotu gun -335 $.
- Spread %0.006'da +1.16 / +0.87 $, %0.02'de -13.02 / -22.75 $.
- 22 islem gunu para cekmeden: 200 $ -> 100/112 baslangicta kasa erir; 500 $ -> 73/112; 1 000 $ -> 46/112.
- Surum 37 (10 x +30 $) -1.41 / +3.18 $, surum 36 (+20 $, 0.01 lot, tek islem) +0.44 / +1.60 $. Sadece demo.

## 40 - Altin Sepet +20 (istek uzerine: "0.03 lot, 10 islemin toplam kari 20 dolar olunca kapanacak")

`Experts/BTC_40_Altin_Sepet_20.mq5` — surum 39 iskeleti: her islem 0.03 lot, ayni anda en fazla 10.
Acik islemlerin TOPLAM kar/zarari (spread dahil) +20 $ olunca hepsi birlikte kapanir, sonra yeni
sepet baslar. Tek islemde TP yok, sadece acil stop (100 $, ~33 $ fiyat). `InpOpenMode`:
KADEMELI (varsayilan) her yeni 1 dk mumda son 5 dk yonunde 1 islem ekler; HEPSI sepet bosken 10
islemi birden acar. `InpBasketStopUSD` sepet stopu (varsayilan 0 = yok). Gun (kapanan + acik)
-60 $ ya da +300 $ olunca hepsini kapatir; TR 08:00-23:45. Panelde "Sepet K/Z / hedef" ve
"Bugun islem / sepet (hedefle)".

### Test (`Tools/research/altin_sepet.py`, `altin_sepet.csv`, `altin_sepet.txt`)

Sepet K/Z fiyata gore dogrusal (0.03 lot x net yon x fiyat - giris toplami - spread); her 1 dk
mumda once acilis boslugu, sonra sepet stopu, sonra +20 $ hedefi kontrol edilir. 10 x 0.03 lot
sepette spread ~11 $, yani +20 $ net icin fiyatin ~31 $ brut lehte gitmesi gerekir.
2 acilis x 8 sinyal x sepet stopu 20/40/60/100/yok x gun -60/-150: rastgele haric 112 ayarin
112'si 2022-24'te eksi.

| ayar | sepet/gun | ort gun 2022-24 / 2025-26 | arti gun | -L gun | 1-10 Ara |
|---|---|---|---|---|---|
| **kademeli, son 5 dk, stop yok, gun -60 (surum 40)** | 2.0 | -17.37 / -28.52 $ | %29 | %51 | -441 $ |
| kademeli, son 15 dk, stop yok, gun -60 | 3.3 | -19.91 / -28.09 $ | %19 | %74 | -337 $ |
| kademeli, son 5 dk, sepet stop 40, gun -60 | 4.4 | -25.58 / -50.43 $ | %18 | %53 | -352 $ |
| kademeli, rastgele yon, stop yok, gun -60 | 1.1 | -16.18 / -27.12 $ | %30 | %43 | -2 $ |
| hepsi birden, 5 dk + H1, stop yok, gun -60 | 3.6 | -27.47 / -52.21 $ | %10 | %90 | -727 $ |
| hepsi birden, sepet stop 20, gun -60 | 8.0 | -60.20 / -60.09 $ | %0 | %100 | -480 $ |

- Sepetlerin hepsi +20 $ ile kapanir ama zarardaki sepet hedefe donmeden gunluk -60 $ sinirina
  carpar; rastgele yon de ayni sonucu verir (sinyalin ustunlugu yok).
- Surum 40 yillar: 2022 -13.44, 2023 -14.67, 2024 -23.65, 2025 -31.47, 2026 -25.29 $/gun; gun
  dagilimi %5/25/50/75/95: -75 / -63 / -60 / +6 / +94 $; en kotu gun -141 $.
- Spread %0.006'da -7.97 / -14.24 $, %0.02'de -29.65 / -44.84 $.
- 22 islem gunu para cekmeden: 200 $ -> 107/112 baslangicta kasa erir; 500 $ -> 68/112; 1 000 $ -> 12/112 (medyan 505 $).
- Surum 39 -2.76 / -5.38 $, surum 37 -1.41 / +3.18 $, surum 36 +0.44 / +1.60 $. Sadece demo.

## 41 - Altin Sepet Yon (istek uzerine: "yon konusunu gelistir, baya iyi yon bulsun")

`Experts/BTC_41_Altin_Sepet_Yon.mq5` — surum 40 sepeti aynen (0.03 lot x en fazla 10, acik islemlerin
toplam kari +20 $ olunca hepsi kapanir, gun -60 / +300 $, TR 08:00-23:45, HEDGE) + YON MOTORU. Her 1 dk
mum kapanisinda 8 gosterge hesaplanir: son 5 dk, son 15 dk, 1 dk EMA20/50, H1 EMA50, H4 EMA50, gunluk
EMA20, gunun VWAP'i (05:00'ten), bugunun acilisi. Panelde "Yon oyu (8 gosterge): AL x / SAT y" ve
"Trend H1 / H4 / Gun" oklari. `InpSignal` 13 yontemden birini secer (tek gosterge, Asya araligi
kirilimi, dunun yuksek/dusuk kirilimi, H1 trendde M5 RSI geri cekilmesi, H1+H4+gunluk uyumu, 8 gosterge
oylamasi; `InpVoteMin` en az oy farki). Varsayilan son 5 dk yonu.

### Test (`Tools/research/altin_yon.py`, `altin_yon.csv`, `altin_yon.txt`)

- Yon yarisi: sinyal yonunde 10 x 0.03 lot birden acilsa once +20 $ mi, once -60 $ mi? Basabas %75.
  15 yontemin hepsi %66.6-67.5 (2022-24) / %55.2-57.4 (2025-26); rastgele yon %67.0 / %57.0.
  Simetrik +-1.5 $ yon dogrulugu hepsinde %49.5-50.4 / %47.2-48.6 (rastgele %49.9 / %48.3).
- LightGBM (38 ozellik, ogrenme 2022-02..2024-06): ogrendigi veride %55.9, dogrulamada (2024 2. yari)
  %51.1, gormedigi 2025-26'da %49.8, 1-10 Aralik %48.7.
- Sepet botu, 60 kural ayarinin 60'i 2022-24'te eksi:

| yon (kademeli acilis) | ort gun 2022-24 / 2025-26 | -60 gun | 1-10 Ara |
|---|---|---|---|
| **son 5 dk (varsayilan, surum 40)** | -17.37 / -28.52 $ | %51 | -441 $ |
| H1 trend + M5 RSI geri cekilme | -19.07 / -25.24 $ | %74 | -616 $ |
| son 15 dk | -19.91 / -28.09 $ | %73 | -337 $ |
| 8 gosterge oylamasi (fark >= 8) | -21.38 / -27.37 $ | %65 | -366 $ |
| VWAP | -22.32 / -25.90 $ | %77 | -217 $ |
| dun kirilimi | -26.66 / -29.76 $ | %72 | -394 $ |
| H4 trend | -28.58 / -38.19 $ | %88 | -728 $ |
| her zaman AL | -28.41 / -45.30 $ | %89 | -616 $ |
| rastgele yon | -16.18 / -27.12 $ | %43 | -2 $ |

- Yon donunce sepeti kapatmak hizli yontemlerde -50 .. -63 $/gun (eklenmedi).
- Sonuc: altinda 1-2 $'lik hareketin yonunu hicbir yontem rastgeleden iyi bulmuyor; sepet +20 / gun -60
  yapisi (sepet basi ~11 $ spread) yon ne olursa olsun kaybediyor. Surum 36 (+0.44 / +1.60 $/gun) hala
  en iyisi. Sadece demo.

## 42 - Altin 8 Birden (istek uzerine: "0.03 lot ayni anda 8 tane islem acmiyor")

`Experts/BTC_42_Altin_8_Birden.mq5` — surum 39-41 her yeni 1 dk mumda 1 islem ekliyordu (8'e ~8 dk'da
ulasiyordu). Surum 42 sepet bosken yon yonunde 8 x 0.03 lot'u AYNI ANDA acar (tek tikte 8 emir; reddedilen
olursa 60 sn icinde ayni yonde tamamlanir). 8 islemin toplam kari (spread dahil) +20 $ olunca hepsi kapanir,
sonraki 1 dk mumda yeni sepet. Tek islemde TP yok, acil stop 100 $. Gun -60 / +300 $; TR 08:00-23:45; HEDGE.
Yon: gunun VWAP'i (05:00'ten) ustunde AL, altinda SAT; surum 41 yon motoru ve panel oyu aynen.

### Test (`Tools/research/altin_8_birden.py`, `altin_8_birden.csv`, `altin_8_birden.txt`)

altin_yon.py sepet simulasyonu, 8 islem birden (8 x 0.03 lotta ~8.8 $ spread). 15 yon x gun -60/-100/-150:
45 ayarin 45'i 2022-24'te eksi. Yon yarisi (once +20 $ mi, once -60 $ mi; basabas %75): yontemler
%68.1-68.9, rastgele %68.5.

| yon, gun -60 | sepet/gun | ort gun 2022-24 / 2025-26 | -60 gun | +300 gun | 1-10 Ara |
|---|---|---|---|---|---|
| **VWAP (surum 42)** | 3.9 | -19.59 / -42.58 $ | %87 | %11 | -337 $ |
| H4 trend | 3.9 | -24.36 / -43.49 $ | %88 | %10 | -629 $ |
| dun kirilimi | 3.3 | -24.82 / -39.08 $ | %73 | %8 | -272 $ |
| H1 trend | 3.8 | -24.91 / -41.78 $ | %88 | %10 | -641 $ |
| son 5 dk | 3.6 | -32.90 / -49.84 $ | %90 | %8 | -305 $ |
| rastgele | 3.6 | -30.86 / -45.80 $ | %90 | %9 | -791 $ |

- Surum 42 yillar: 2022 -25.02, 2023 -17.58, 2024 -16.61, 2025 -33.70, 2026 -52.28 $/gun; en kotu gun -304 $.
- Spread %0.006'da -10.67 / -32.74 $, %0.02'de -40.65 / -59.99 $.
- 22 islem gunu para cekmeden: 200 $ -> 106/112 baslangicta kasa erir; 500 $ -> 87/112; 1 000 $ -> 45/112.
- Gun -100 / -150 daha kotu (VWAP -29.81 / -38.27 $). Surum 40/41 -17.37 / -28.52 $, surum 36 +0.44 / +1.60 $. Sadece demo.

## 43 - Altin M1 Yon (istek uzerine: "M1'de calisiliyor yani bize dakikalik analizle yurumeli")

`Experts/BTC_43_Altin_M1_Yon.mq5` — surum 42 sepeti aynen (sepet bosken 8 x 0.03 lot ayni anda, 8 islemin
toplam kari +20 $ olunca hepsi kapanir, gun -60 / +300 $, TR 08:00-23:45, HEDGE). Yon SADECE 1 dk mumlardan.
Varsayilan "M1 uyum": son 5, 15, 30, 60 dakikanin yonu hepsi ayniysa o yon, biri farkliysa islem acmaz
(60 dk dusuyorken 5 dk'lik sicramada alis acmaz). Panelde "M1 yon 5 / 15 / 30 / 60 dk" oklari ve 8 M1 gosterge
oyu (son 5/15/30/60, EMA20/50, EMA50/200, 30 dk egim, Supertrend). `InpSignal` ile 16 M1 yontemi secilir.

### Test (`Tools/research/altin_m1_yon.py`, `altin_m1_yon.csv`, `altin_m1_yon.txt`)

altin_8_birden.py sepeti (8 x 0.03 lot birden, gun -60). 18 M1 yontemi (oylama 3 esikle): 18'i de 2022-24'te
eksi. Yon yarisi (once +20 $ mi, once -60 $ mi; basabas %75) M1 yontemlerinde %68.2-69.0, rastgele %68.5;
simetrik +-1.5 $ yon dogrulugu %49.6-50.6, rastgele %49.9.

| M1 yon | ort gun 2022-24 / 2025-26 | -60 gun | 1-10 Ara |
|---|---|---|---|
| **uyum 5/15/30/60 dk (surum 43)** | -26.53 / -46.94 $ | %89 | -664 $ |
| son 15 dk | -26.94 / -43.88 $ | %89 | -350 $ |
| oylama >= 6 | -27.64 / -38.97 $ | %89 | -693 $ |
| 30 dk egim | -27.66 / -41.60 $ | %89 | -300 $ |
| Supertrend | -29.31 / -45.16 $ | %89 | -295 $ |
| son 5 dk | -32.90 / -49.84 $ | %90 | -305 $ |
| rastgele | -30.86 / -45.80 $ | %90 | -791 $ |

- Surum 43 yillar: 2022 -32.99, 2023 -31.21, 2024 -15.97, 2025 -39.65, 2026 -54.91 $/gun; en kotu gun -327 $.
- Spread %0.006'da -19.09 / -36.17 $. 200 $ -> 107/112 baslangicta kasa erir; 1 000 $ -> 59/112.
- Surum 42 (gunun VWAP'i) -19.59 / -42.58 $, surum 36 +0.44 / +1.60 $. Sadece demo.

## 44 - Altin Stopsuz (istek uzerine: "stop koymadan ver surum")

`Experts/BTC_44_Altin_Stopsuz.mq5` — surum 43 aynen (sepet bosken 8 x 0.03 lot ayni anda, toplam +20 $ olunca hepsi
kapanir, yon M1 uyum 5/15/30/60 dk, yeni sepet TR 08:00-23:45, HEDGE) ama hic stop yok: islem stopu 0, sepet stopu 0,
gunluk zarar siniri 0. `InpCarryOpen` = true: gun sonunda acik sepet kapanmaz, gece ve hafta sonu dahil +20 $ olana kadar
tutulur (o sirada yeni sepet yok). Sepet kontrolu gun bitmis olsa da her tikte calisir. Gunluk +300 $ hedefi aynen.

### Test (`Tools/research/altin_stopsuz.py`, `altin_stopsuz.csv`, `altin_stopsuz.txt`)

Bot her 22 islem gunluk pencerede (11 gunde bir, 112 pencere) yeni hesaba eklendi; varlik (bakiye + mum icindeki en kotu
acik zarar) 0 olunca hesap biter (Exness stop out ~%0). 8 x 0.03 lot = 24 ons: fiyat ~8 $ ters giderse 200 $ biter.

| yon, mod | sepet kazanan | 200 $ hesap sifirlanan | 1 000 $ sifirlanan | 1-10 Ara 200 $ |
|---|---|---|---|---|
| **M1 uyum, hedefe kadar tut (surum 44)** | %99.5 | 112/112 (medyan 1. gun) | 94/112 (medyan 3. gun) | 0 $ |
| M1 uyum, gun sonu kapat | %94.2 | 110/112 (medyan 1. gun) | 90/112 (medyan 6. gun) | 0 $ |
| son 15 dk, hedefe kadar tut | %99.7 | 109/112 | 93/112 | 0 $ |
| oylama >= 6, hedefe kadar tut | %99.8 | 110/112 | 89/112 | 0 $ |
| rastgele, hedefe kadar tut | %99.6 | 110/112 | 103/112 | 0 $ |

- Sepetlerin %1'inde acik zarar -1 455 .. -5 506 $'i gecti; en kotu -92 029 $ (2024 sonunda acilan satis, altin yukselisinde hic donmedi).
- 19 Mart 2026: gun sonu kapatmada tek sepet gun icinde -8 426 $ gordu (altin gun icinde -200 $).
- Geri cekilmede giris (tepeden almamak; `altin_stopsuz_geri.py`): 8 cesit (EMA100 trend + 3 dk geri, 30+60 dk trend + 3/5 dk geri,
  15 dk tepeden 1/2/3 $ geri, EMA20'den en fazla 1.5/3 $ uzak) denendi; 200 $ hesap yine 64-69/69 + 42-43/43 sifirlandi, fark yok.
- Stopsuz hesap cogu zaman ilk gun sifirlaniyor. Surum 43 (gun -60 $) ve surum 36 (+0.44 / +1.60 $/gun) cok daha guvenli. Sadece demo.

## 45 - Altin Kar Kilidi (surum 44 testinde "kazaniyor ama en sonda patladi")

`Experts/BTC_45_Altin_Kar_Kilidi.mq5` — surum 44 aynen (stop yok, 8 x 0.03 lot ayni anda, toplam +20 $ olunca kapanir,
acik sepet gece / hafta sonu tutulur, M1 uyum yonu) + **kar kilidi**: botun kari (takildigindan beri kapanan + acik sepet)
`InpLockMinUSD` (100 $) olduktan sonra en yuksek karin `InpLockPct`'sine (%75) inerse hepsi kapanir ve bot durur. Panelde
"Kar kilidi: en yuksek / kilit" satiri; durunca "KAR KILIDI: +X $ korundu". BASLAT ya da botu kaldirip takmak sayimi sifirlar.
Para cekme / yatirma kilidi etkilemez. Ilk 100 $ kara kadar surum 44 gibi stopsuz.

Patlama (kullanicinin strateji testi, 1-13 Ara 2026, 200 $, kaldirac 1:200): 1 Ara +298 $, 2 Ara +272 $ (bakiye 916 $),
3 Ara TR 09:03 8 x 0.03 SAT 3648.4 -> altin 40 dk'da 3684.8 (+36 $) -> -872 $, stop out, bakiye -8 $. Altin ayni gun +131 $
gitti, girise ertesi sabah dondu (dayanmak icin ~3 150 $ gerekirdi). Testte kaldirac 1:200 oldugu icin 200 $ ile once 3 islem
acildi; hesap 1:2000, orada 8 islem hemen acilir.

### Test (`Tools/research/altin_kar_kilidi.py`, `altin_kar_kilidi.txt`; 200 $, 1:2000, 22 islem gunu, 112 pencere)

| koruma | 200 $ sifirlanan | karda biten | ort / pencere |
|---|---|---|---|
| yok (surum 44) | 112/112 | 0 | -200 $ |
| felaket stopu bakiyenin %50'si | 110/112 | 2 | -148 $ |
| **kar kilidi %75, 100 $ (surum 45)** | 49/112 | 63 (medyan +75 $) | -39 $ |
| kar kilidi %50, 100 $ | 49/112 | 63 | -50 $ |
| kilit + ertesi gun cekmeden devam | 112/112 | 0 | -200 $ |
| her sabah 200 $, ustunu cek (kilitsiz / kilitli) | 14.8 / 9.3 kez | - | -59 / -34 $/gun |

- 1-10 Aralik 2026: 200 $ -> 0 (kar 100 $'a ulasmadan bitti).
- Kilit kazanilani korur ama ortalamayi artiya cevirmez (her sepet ~8.8 $ spread, yon ~rastgele). Sadece demo.

## 46 - Altin Bakiyeye Gore (ilk sepette buyuk ters hareket)

`Experts/BTC_46_Altin_Bakiyeye_Gore.mq5` — surum 45 aynen (stop yok, sepet toplam +20 $, gece tutulur, M1 uyum yonu,
kar kilidi %75 / 100 $) + sepetteki islem sayisi bakiyeye gore: her `InpBalancePerTrade` (50 $) icin 1 islem, en az 1, en
fazla `InpMaxOpen` (8). 200 $ ile ilk sepet 4 x 0.03 (12 ons, ~16.7 $ ters harekete dayanir; 8 islemde ~8.3 $), bakiye 400 $
olunca 8 islem. Panelde "Acik / en fazla" bakiyeye gore sayiyi gosterir.

Kullanicinin demosu (14 Ara 2026, surum 44): 200 $ -> 14 sepet +20 $ (+282.64 $), bakiye 482.80 $; 15. sepet 8 x 0.03 SAT
-189 $, altin girisin ~8 $ ustunde; bakiye yetti, 200 $'la ilk sepette olsaydi biterdi.

| ayar (200 $, 1:2000, 22 islem gunu, 112 pencere) | sifirlanan | karda durdu | ort son |
|---|---|---|---|
| surum 44: hep 8, kilit yok | 112/112 | 0 | 0 $ |
| surum 45: hep 8 + kilit | 49/112 | 63 | 161 $ |
| **surum 46: 50 $ / islem + kilit** | 41/112 | 71 | 182 $ |
| 75 / 100 / 150 $ / islem + kilit | 40-41/112 | 71-72 | 186-190 $ |
| 50-150 $ / islem, kilit yok | 104-111/112 | 0 | 20-117 $ |

- 1-10 Aralik 2026: surum 46 200 $ -> 275 $ (kilit karda durdurdu); surum 44 / 45 0 $.
- Kayip azaliyor ama ortalama hala hafif eksi (-0.81 $/gun). Kilit calisinca kari cek. Sadece demo.

## 47 - Altin Kasa + Kendi Devam (istek: kilitten sonra kendi acilsin)

`Experts/BTC_47_Altin_Kasa_Devam.mq5` — surum 46 aynen (stop yok, sepet toplam +20 $, gece tutulur, M1 uyum yonu, kar kilidi
%75 / 100 $) + kilit calisinca `InpLockResumeMin` (1) dk sonra bot kendi yeni tura baslar (`InpAutoResume` = false: surum 46
gibi durur). Kilitlenen kar **kasa**ya girer ve bir daha riske girmez; her tur en fazla `InpRiskUSD` (200 $) kaybedebilir, kaybederse
hepsi kapanir ve bot tamamen durur (kasa korunur, BASLAT = sifirdan). Islem sayisi turdaki riskli paraya gore ((200 $ + tur kari)
/ 50 $, en fazla 8). Panelde "Kasa / tur kari (kilit)".

| kilitten sonra (200 $, 1:2000, 22 islem gunu, 112 pencere) | 200 $ ustu | 0-200 $ | sifir | ort son |
|---|---|---|---|---|
| bot durur, kar cekilir (surum 46) | 71 | 0 | 41 | 182 $ |
| 1 dk sonra kendi devam, kasa yok | 0 | 0 | 112 | 0 $ |
| **1 dk sonra kendi devam + kasa (surum 47)** | 31 | 40 | 41 | 131 $ |

- 1-10 Aralik 2026: surum 47 200 -> 75 $ (kilit +75 kasaya, sonra 200 $ gitti); surum 46 200 -> 275 $.
- Kendi devam ortalamada daha kotu: her yeni tur 200 $'i yeniden riske atiyor. Kilit calisinca kari cekmek en iyisi. Sadece demo.

## 48 - Altin RSI Geri Donus (istek: gunluk en cok kazanc ayarlari + yon gelistirme)

`Experts/BTC_48_Altin_RSI_Geri.mq5` — surum 47 aynen (stop yok, sepet gece tutulur, kar kilidi %75 / 100 $, kasa, kilitten 1 dk
sonra kendi devam) + yeni varsayilan yon `YON_RSI_GERI`: kapanan 1 dk mumda RSI(14) 75 ustu = SAT, 25 alti = AL, arada islem yok
(gunun ~%3'u dakikasi; panel "RSI 52 | 75 ustu SAT, 25 alti AL bekler" yazar). Ek secenekler: `YON_SICRAMA_GERI` (son 5 dk 4 $),
`YON_BOLLINGER_GERI` (20, 2), `YON_ORT240_GERI` (SMA240'tan 5 $). Islem sayisi (200 $ + tur kari) / 100 $ (200 $ = 2, 800 $+ = 8),
sepet hedefi +40 $.

Yon yarisi (`Tools/research/altin_en_iyi_yon.py` / `.txt`; stopsuz 8 islem, sinyalden sonra once +20 $ mi, once 200 $ kaybi mi;
basabas %90.9):

| yon | 2022-24 | 2025-26 |
|---|---|---|
| rastgele | %88.19 | %85.61 |
| uyum4 (surum 43-47) | %88.09 | %85.52 |
| EMA / Supertrend / egim / kirilim | %87.9-88.3 | %85.4-85.7 |
| devam (5 dk 4 $) | %87.23 | %84.90 |
| **RSI asiri uc geri donus** | **%89.37** | **%87.07** |
| 5 dk 4 $ geri donus | %88.83 | %86.24 |
| SMA240 5 $ geri donus | %89.27 | %86.02 |

Simetrik +-X $ (stoplu islem, `altin_simetrik_yon.py` / `.txt`): butun yontemler %50 alti (en iyi ~%49.5). Stoplu kenar da yok.

Ayar izgarasi (`altin_en_iyi_ayar.py` / `.txt` / `.csv`; 2304 ayar: 8 yon x 3 saat x 4 islem sayisi x 3 hedef x 4 kilit x 2 gunluk
cekim; 200 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $; gun basina net, 2022-24 / 2025-26):

| ayar | $/gun | 22 gunde 200 $ giden | 1-10 Ara 2026 |
|---|---|---|---|
| surum 44 gibi (uyum4, hep 8, +20 $, kilit yok) | -43.63 / -157.72 | 9.5 / 22.6 | -3 300 $ |
| surum 47 gibi (uyum4, 50 $/islem, +20 $, kilit) | -37.82 / -127.16 | 14.8 / 33.2 | -375 $ |
| surum 48 ayari, yon uyum4 | -3.20 / -20.60 | 3.9 / 17.5 | -1 076 $ |
| **surum 48 (RSI, 100 $/islem, +40 $, kilit)** | **-5.77 / -4.35** | **3.5 / 11.3** | **-580 $** |

- Iki donemde de arti olan ayar yok (0/2304). Az islem (100 $/islem) ve +40 $ hedef zarari en cok azaltiyor; saat, kilit ve gunluk
  cekim fark etmiyor (gurultu). RSI ayni ayarda rastgeleden 288 ayarin hepsinde iyi.
- Gunde ~2.45 sepet. Zarar azaldi ama kazanc yok: cok islem = cok zarar. Sadece demo.

## 49 - Altin Kademeli Giris (istek: girdigi yer kotu, bakiye yetmese hesap biterdi)

Kullanici surum 46'yi 14 Aralik 2026'da canli demoda calistirdi: 14/14 sepet hedefle kapandi, gun +267.80 $, bakiye 418.13 $.
Ama son sepet TR ~22:45'te altin 3667.5'ten 3660.5'e dustukten SONRA 7 islem birden SAT acti; altin 3669.6'ya cikti (~9 $ ters,
sepet ~-190 $), TR ~23:59'da 3658.5'e dusunce karda kapandi. ~10 $ daha cikis hesabi bitirecekti.

`Experts/BTC_49_Altin_Kademeli.mq5` — surum 48 aynen (stop yok, RSI asiri uc geri donus yonu, 100 $ / islem, kar kilidi, kasa,
kendi devam) + `InpOpenMode` = `ACILIS_TERSE_EKLE` (varsayilan): sepet `InpFirstTrades` (1) islemle acilir, fiyat en kotu
girisinden her `InpAddStepUSD` (6 $) ters gidince 1 islem eklenir (en fazla turdaki riskli para / 100 $: 200 $ = 2, 400 $ = 4),
gece tasinan sepete de. Sepet hedefi toplam +20 $. Panel: "Sepet 1/2, hedef +20.00 $, ekleme 3666.50".
Ornek (14 Aralik): 3660.5 SAT, 3666.5'te ekleme, ortalama 3663.5; 3669.6'da sepet ~-40 $ (surum 46 ~-190 $).

Test (`Tools/research/altin_kademeli.py` / `.txt` / `.csv`; 160 ayar, 200 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $):

| ayar | $/gun (2022-24 / 2025-26) | 22 gunde 200 $ giden | 1-10 Ara 2026 |
|---|---|---|---|
| surum 46 gibi (uyum4, 50 $/islem, hepsi birden, +20 $) | -37.82 / -127.16 | 14.8 / 33.2 | -375 $ |
| ayni + kademeli her 6 $ | -7.21 / -41.49 | 5.0 / 21.1 | +220 $ |
| surum 48 (RSI, 100 $/islem, hepsi birden, +40 $) | -5.77 / -4.35 | 3.5 / 11.3 | -580 $ |
| **surum 49 (RSI, 100 $/islem, 1 + her 6 $, +20 $)** | **-3.21 / -2.14** | **2.6 / 6.9** | **+240 $** |

- Kademeli giris "hepsi birden"den 160 ayarin %72-97'sinde iyi (adim 10 $ %97, 6 $ %91). RSI'da adim 2-10 $ -2.4 .. -6.0 $/gun.
- "Dipte satma" filtresi (uyum4 + RSI 30 / 70) cok az fark (-7.92 / -45.55 vs -8.06 / -52.43 $/gun). RSI yonu en iyi.
- Iki donemde de arti ayar yok (0/160): zarar ve batma azaldi, ama ortalama hala hafif eksi. Sadece demo.

## 50 - Altin Iki Islem (istek: son surum tek islem aciyor)

Kullanici surum 49'u 15 Aralik 2026 sabahi calistirdi: TR 08:01'de 3704.6'dan 1 SAT (altin gece 3670'ten 3707'ye cikmisti, RSI 75 ustu),
~30 dk sonra 3697.4'te +20 $ ile kapandi; sonra 3695.9'dan 1 AL acildi. "Iyi hos ta tek islem aciyor" dedi.

`Experts/BTC_50_Altin_Iki_Islem.mq5` — surum 49 aynen + `InpFirstTrades` = 2 (sepet 2 islemle ayni anda acilir, +20 $ icin fiyatin
~3.3 $ lehte gitmesi yeter), `InpAddStepUSD` = 3 (tur kari +100 $ olunca en fazla 3, +200 $'da 4 islem; ekler her 3 $ terste).
Ayni ayar surum 49'da girdilerden de yapilabilir (InpFirstTrades = 2, InpAddStepUSD = 3).

Test (`Tools/research/altin_kademeli_cok.py` / `.txt` / `.csv`; 252 ayar, RSI yonu, 200 $, kilitte kar cekilir):

| sepet acilisi | $/gun (2022-24 / 2025-26) | 22 gunde 200 $ giden | gunde islem | 1-10 Ara 2026 |
|---|---|---|---|---|
| surum 49: 1 islem + 6 $'da ekle | -3.21 / -2.14 | 2.6 / 6.9 | 4.9 | +240 $ |
| **surum 50: 2 islem + 3 $'da ekle** | **-6.07 / -2.54** | **3.2 / 7.7** | **7.7** | **-400 $** |
| 2 islem + 4 $, en fazla 4 (50 $/islem), islem basi +10 $ | -6.54 / -7.32 | 5.8 / 11.9 | 13.3 | -945 $ |
| surum 48: hepsi birden, +40 $ | -5.77 / -4.35 | 3.5 / 11.3 | 6.5 | -580 $ |

- Ilk islem sayisi arttikca zarar ve batma artiyor (252 ayarin ortalamasi, $/gun): 1 islem -4.08 / -11.46, 2 islem -6.73 / -14.22,
  3 islem -9.74 / -18.34, 4 islem -11.69 / -21.76, hepsi birden -17.78 / -43.40.
- Iki donemde de arti ayar yok (0/252). Daha cok islem isteniyorsa en az zararli adim 2 islem. Sadece demo.

## 51 - Altin Hizli Sepet (istek: bir mumda hemen +20 $, dakikalarca degil)

Kullanici: "Amac zaten bir mumda hemen 20 dolar kar toplamak, boyle dakikalarca degil; her mum asagi dik de inmez."

`Experts/BTC_51_Altin_Hizli_Sepet.mq5` — surum 50 aynen (stop yok, RSI asiri uc geri donus yonu, kar kilidi %75 / 100 $, kasa, kendi
devam, gece tasima) + `InpOpenMode` = HEPSI, `InpBalancePerTrade` = 0: sepet her zaman `InpMaxOpen` (8) x 0.03 lot ayni anda acilir;
+20 $ icin fiyatin ~1.2 $ (spread dahil) lehte gitmesi yeter. Ayni anda kac islem: `InpMaxOpen`.

Test (`Tools/research/altin_hizli_sepet.py` / `.txt` / `.csv`; 200 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $; RSI yonu):

| ayni anda | +20 $ medyan | 5 dk icinde | kazanan sepet | 200 $ gitmesi | $/gun (2022-24 / 2025-26) | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|
| **8 islem** | **2 dk** | **%67** | **%90.7** | **her ~11 sepette** | **-33.56 / -138.64** | **-1 775 $** |
| 6 islem | 3 dk | %59 | %91.7 | her ~12 sepette | -23.37 / -84.43 | -1 690 $ |
| 4 islem | 6 dk | %48 | %92.6 | her ~13 sepette | -14.64 / -45.13 | -1 210 $ |
| 2 islem | 16 dk | %33 | %93.7 | her ~16 sepette | -7.22 / -3.65 | -365 $ |
| 1 islem | 44 dk | %16 | %93.7 | her ~16 sepette | -1.61 / -4.27 | -40 $ |

- "Her mum dik inmez" dogru: 8 islemde 100 sepetin ~91'i dakikalar icinde +20 $. Ama ~9'u 200 $'i (ve kilitlenmemis tur karini)
  goturuyor; toplam eksi. 8 islem: gunde ~7.7 sepet / 68 islem, 22 gunde 200 $ 11.7 / 26.5 kez gitti.
- Ayni tablo uyum4 / 5 dk geri donus / rastgele yonde daha kotu (`altin_hizli_sepet.txt`). Islem sayisi azaldikca zarar azaliyor. Sadece demo.

## 52 - Altin Piyasaya Gore (istek: daha iyi surum)

Kullanici (surum 51'den sonra): "Ver daha iyi surum olarak."

Once surum 51'in neden zararda oldugu olculdu (4 test, hepsi `Tools/research/`):

- **Spread** (`altin_spread_etkisi`): yonsuz piyasada sepetin ortalama sonucu ~ -(odenen spread). 8 x 0.03 lot = 24 ons; sepet basina
  test spreadinde -9.59 $, panelde gorulen 0.20 $ spreadde -6.01 $, Raw hesapta -3.65 $, sifir spreadde -2.56 $. Sifir spreadde bile
  2025-26 eksi (-54.76 $/gun): altin yukselirken asiri uctan terse acilan sepetler daha cok 200 $ kaybediyor.
- **Her sepet kasaya** (`altin_her_sepet_kasa`): her kazanan sepetin kari hemen kasaya - yardim etmiyor (sepet basina -10.00 $, kilitte -9.59 $).
- **Sakin piyasa filtresi** (`altin_sakin_piyasa`): sepet sadece son 60 / 15 dk araligi kucukken acilir. Zarar azaliyor (8 islem, 60 dk
  < %35lik: -2.60 / -4.69 $/gun) ama gunde 0.3-0.8 sepet, +20 $ medyan 21-29 dk, RSI'da 1-10 Aralik 2026'da hic sepet yok: bot bos bekler.
- **Piyasaya gore islem sayisi** (`altin_piyasaya_gore`): islem = X / son 60 dk aralik $ (en az 1, en fazla 8). En iyisi X = 40.

`Experts/BTC_52_Altin_Piyasaya_Gore.mq5` — surum 51 aynen (stop yok, RSI asiri uc geri donus yonu, hepsi ayni anda, sepet +20 $,
kar kilidi %75 / 100 $, kasa, kendi devam) + sepet acilirken kapanan son 60 mumun en yuksek - en dusuk araligi olculur:
`islem = InpRangeUSDPerTrade (40) / aralik`, en az 1, en fazla `InpMaxOpen` (8). Aralik 5 $ = 8 islem, 10 $ = 4, 13 $ = 3, 20 $ = 2,
40 $ ve ustu = 1. Panelde "RSI / 60 dk aralik" satiri: `RSI 52 | 12.4 $ = 3 islem`. `InpRangeUSDPerTrade` 60 = daha hizli (medyan 6 dk),
0 = surum 51 gibi hep 8. Magic 20261490.

Test (`altin_piyasaya_gore.py` / `.txt` / `.csv`; 200 $, kilitte kar cekilir, 200 $ biterse yeniden 200 $; RSI yonu):

| islem sayisi | spread | $/gun (2022-24 / 2025-26) | +20 $ medyan | islem / gun | 200 $ gitmesi (22 gunde) | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|
| hep 8 (surum 51) | panel 0.20 $ | -19.32 / -95.88 | 2 dk | 70 | 10.6 / 23.1 | -1 040 $ |
| hep 2 | panel 0.20 $ | -5.82 / -1.86 | 15 dk | 7 | 3.2 / 7.7 | -115 $ |
| 30 / aralik | panel 0.20 $ | -1.67 / -10.66 | 18 dk | 13 | 4.5 / 6.9 | +110 $ |
| **40 / aralik (surum 52)** | **panel 0.20 $** | **-4.64 / -1.48** | **11 dk** | **23** | **6.5 / 7.3** | **+200 $** |
| 60 / aralik | panel 0.20 $ | -7.40 / -1.62 | 6 dk | 36 | 8.3 / 8.7 | -535 $ |
| hep 8 (surum 51) | test %0.01 | -33.56 / -138.64 | 2 dk | 68 | 11.7 / 26.5 | -1 775 $ |
| 40 / aralik (surum 52) | test %0.01 | -10.66 / -14.22 | 12 dk | 22 | 6.9 / 8.2 | -15 $ |

- Surum 51'e gore zarar 2022-24'te ~4, 2025-26'da ~65 kat az; sakinde 8 islem, hareketlide 1-2 islem.
- 5 dk geri donus / uyum4 / rastgele yonde piyasaya gore boy da eksi. 4 testteki 416 ayardan iki donemde de arti olan yok. Sadece demo.

Bekleme (kullanici TR 11:34: "Bekliyoruz hala", panel `RSI 53 | 75 ustu SAT, 25 alti AL bekler`, 0 islem): surum 52 sadece RSI(14)
75 ustu / 25 alti olunca sepet acar. `altin_rsi_esik.py` / `.txt`: gun icinde takilan bot ilk sinyali medyan 68 dk bekler (TR 11:00'de
30 dk icinde %26, 1 saat %43, 2 saat %66, 3 saat %79); dakikalarin %13'unde o gun hic sinyal gelmez. Esik 70/30: medyan 27 dk ama
-27.48 / -12.63 $/gun (75/25: -4.64 / -1.48); 65/35: 9 dk, -20.36 / -18.82; 60/40: 2 dk, -25.30 / -34.07. `altin_sinyal_bekleme.py` /
`.txt`: RSI 3-21 periyot ve Bollinger geri donusunde de medyan bekleme 30 dk ve alti olan her sinyal 2022-24'te -17 .. -35 $/gun.
Bekleme, surum 52'nin az kaybetme sebebi; daha hizli giris icin `InpRsiHigh` 70 / `InpRsiLow` 30 yapilabilir (daha cok zarar).

## 53 - Altin Biraz Hizli (istek: biraz hizli olsun, bu kadar beklemesin)

Kullanici surum 52'yi TR 11:34'te 0 islemle gosterdi ("Bekliyoruz hala"), sonra: "Biraz hizli olsun, bunu bu kadar mi bekleyecek."

`Experts/BTC_53_Altin_Biraz_Hizli.mq5` — surum 52 aynen (stop yok, hepsi ayni anda, sepet +20 $, kar kilidi, kasa, kendi devam) +
RSI esigi `InpRsiHigh` 72 / `InpRsiLow` 28 (52: 75 / 25) ve `InpRangeUSDPerTrade` 30 (52: 40): islem = 30 / son 60 dk aralik $
(3.5 $ = 8, 6 $ = 5, 10 $ = 3, 15 $ = 2, 30 $+ = 1). Esik gevseyince daha cok sepet acildigi icin sepet basina islem azaltildi. Magic 20261500.

Test (`Tools/research/altin_biraz_hizli.py` / `.txt` / `.csv`; sabit esik 75..70, gevseyen esik, X 40 / 30 / 20; 108 ayar):

| ayar | spread | ilk sepet medyan | 1 saat icinde | $/gun (2022-24 / 2025-26) | +20 $ medyan | islem / gun | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|---|
| surum 52 (75/25, 40) | panel 0.20 $ | 68 dk | %40 | -4.64 / -1.48 | 11 dk | 23 | +200 $ |
| 74/26, 40 | panel 0.20 $ | 57 dk | %46 | -3.33 / -4.30 | 11 dk | 26 | +380 $ |
| 73/27, 30 | panel 0.20 $ | 47 dk | %53 | -4.60 / -1.95 | 17 dk | 17 | +45 $ |
| **surum 53 (72/28, 30)** | **panel 0.20 $** | **39 dk** | **%60** | **-7.83 / +0.71** | **17 dk** | **19** | **+410 $** |
| 72/28, 40 | panel 0.20 $ | 39 dk | %60 | -12.95 / -4.99 | 11 dk | 33 | -674 $ |
| 70/30, 30 | panel 0.20 $ | 27 dk | %73 | -12.17 / -5.38 | 16 dk | 22 | +85 $ |
| surum 52 | test %0.01 | 68 dk | %40 | -10.66 / -14.22 | 12 dk | 22 | -15 $ |
| surum 53 | test %0.01 | 39 dk | %60 | -14.72 / -3.07 | 19 dk | 18 | +440 $ |

- "Ilk W dk 75/25, sonra gevset" sabit esikten iyi degil. Yakin ayarlar arasi fark gurultulu (birkac $/gun). Iki donemde de arti ayar yok. Sadece demo.

## 54 - Altin Kucuk Emir (istek: cok emir ama patlamamak)

Kullanici: "Sinyal buldu diyelim, tek emir mi acacak? Bizim amac cok emir ama patlamamak." (Surum 53 1-10 Aralik 2026'da sepetlerin
%81'ini 1 x 0.03 lot acardi.)

Hesabi bitiren emir SAYISI degil TOPLAM LOT: 8 x 0.01 = 0.08 lot, 2.7 x 0.03 kadar risk. `altin_kucuk_emir.py` / `.txt` / `.csv`
(36 ayar): stopsuz +20 $ sepetinde her ayarda her 12.5-17 sepetten 1'i +20 $'a varmadan 200 $'i bitiriyor; bu oran emir sayisina ve
lota bagli degil (+20 hedef / 200 $ risk orani). Lot buyudukce sepet hizlaniyor: gunde daha cok sepet, daha cok patlama ve spread.

`Experts/BTC_54_Altin_Kucuk_Emir.mq5` — surum 53 aynen (RSI 72/28, stop yok, hepsi ayni anda, +20 $, kar kilidi, kasa, kendi devam) +
`InpLot` 0.01 (her emir), `InpMinOrders` 3, `InpMaxOpen` 24: emir = 30 / son 60 dk aralik $, en az 3. Aralik 10 $ ve ustu = 3 emir
(0.03 lot, surum 53'un tek emri kadar risk), 6 $ = 5, 5 $ = 6, 3 $ = 10, 1.25 $ ve alti = 24. Tek emir hic yok. Magic 20261510.

| ayar (RSI 72/28) | $/gun panel 0.20 $ | $/gun test %0.01 | 200 $ gitmesi / 22 gun | +20 $ medyan | emir / sepet (1-10 Ara) | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|
| surum 53: 0.03 x (30 / aralik, 1..8) | -7.83 / +0.71 | -14.72 / -3.07 | 6.5 / 8.0 | 17 dk | 3.8 (1.3) | +410 $ |
| **surum 54: 0.01 x (30 / aralik, 3..24)** | **-1.71 / -1.10** | **-1.13 / -3.94** | **1.8 / 6.1** | **42 dk** | **4.0 (3.0)** | **+350 $** |
| 0.01 x (30 / aralik, 5..24) | -5.37 / +2.69 | -7.27 / -6.26 | 3.3 / 9.3 | 19 dk | 5.7 (5.0) | +820 $ |
| 0.01 x (60 / aralik, 3..24) | -10.42 / +2.06 | -13.70 / -5.21 | 5.1 / 7.2 | 25 dk | 8.2 (3.5) | +425 $ |
| 0.01 x hep 8 | -11.60 / -0.50 | -14.99 / -22.36 | 5.5 / 13.3 | 9 dk | 8 | +55 $ |
| 0.01 x hep 12 | -11.94 / -25.32 | -19.21 / -42.50 | 8.3 / 18.4 | 6 dk | 12 | -140 $ |

- Surum 54 test edilen ayarlarin en az kaybedeni ve en az patlayani, ama +20 $ daha yavas. `InpMinOrders` 5: 19 dk, daha cok patlama.
- Iki donemde de arti ayar yok; 200 $ 22 gunde 2-6 kez gidiyor. Sadece demo.

## 55 - Altin Bes Emir (istek: en dusuk 0.03 lot, 5 emir, girince uzun beklemesin)

Kullanici (surum 54'ten sonra: 3 x 0.01 lot, +20 $ medyan 42 dk): "En dusuk 0.03 lot; gerekirse emir sayisi 5 olmali. Maksat islem
girdik mi uzun sure beklememek."

`Experts/BTC_55_Altin_Bes_Emir.mq5` — surum 54 aynen (RSI 72/28, stop yok, hepsi ayni anda, +20 $, kar kilidi, kasa, kendi devam) +
`InpLot` 0.03, `InpMinOrders` = `InpMaxOpen` = 5, `InpRangeUSDPerTrade` 0: sinyalde hep 5 x 0.03 lot (0.15 lot), +20 $ icin ~1.5 $
hareket. Piyasaya gore 5..8 icin `InpMaxOpen` 8 + `InpRangeUSDPerTrade` 40. Magic 20261520.

Test (`Tools/research/altin_bes_emir.py` / `.txt` / `.csv`; 44 ayar; $/gun 2022-24 / 2025-26):

| ayar | +20 $ medyan | 5 dk icinde | $/gun panel 0.20 $ | $/gun test %0.01 | 200 $ gitmesi / 22 gun | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|
| **surum 55: 72/28, 5 x 0.03** | **4 dk** | **%55** | **-14.69 / -39.01** | **-30.09 / -74.61** | **10.5 / 21.2** | **-55 $** |
| 75/25, 5 x 0.03 | 4 dk | %57 | -12.03 / -36.86 | -19.14 / -61.17 | 7.6 / 15.4 | -1 520 $ |
| 72/28, 3 x 0.03 | 8 dk | %42 | -6.20 / -7.64 | -10.24 / -20.95 | 6.0 / 14.7 | -5 $ |
| surum 54: 72/28, 3+ x 0.01 | 42 dk | %16 | -1.71 / -1.10 | -1.13 / -3.94 | 1.8 / 6.1 | +350 $ |
| surum 51: 75/25, 8 x 0.03 | 2 dk | %70 | -19.32 / -95.88 | -33.56 / -138.64 | 10.6 / 23.1 | -1 040 $ |

- Her ~15 sepetten 1'i +20 $'a varmadan 200 $'i bitiriyor (emir sayisindan bagimsiz). 5 x 0.03 ile gunde ~9 sepet: 2025-26 kosulunda
  200 $ hemen her gun bir kez gidiyor. Hiz = risk. Iki donemde de arti ayar yok. Sadece demo.

## 56 - Altin En Gec 15 (istek: yine bekliyoruz)

Kullanici TR 15:25'te surum 55'i 0 islemle gosterdi (RSI 64, fiyat 40 dk yavas yukseldi, 72'ye ulasmadi): "Bekliyoruz hala".

`Experts/BTC_56_Altin_En_Gec_15.mq5` — surum 55 aynen (5 x 0.03 lot ayni anda, RSI 72/28, stop yok, +20 $, kar kilidi, kasa, kendi devam) +
`InpMaxWaitMin` 15: sepet yokken RSI 72 ustu / 28 alti 15 dk icinde gelmezse RSI tarafina gore girer (RSI 50 ve ustu SAT, alti AL).
Sayac bot eklenince, sepet kapaninca ve gun basinda (TR 08:00) baslar. Panel: `RSI 64 | 72/28 bekler, en gec TR 15:40'ta girer`;
acilista `5/5 SATIS acildi (RSI 64, 15 dk doldu)`. `InpMaxWaitMin` 0 = surum 55. Magic 20261530.

Test (`Tools/research/altin_hemen_gir.py` / `.txt` / `.csv`; 72 ayar; $/gun 2022-24 / 2025-26):

| ayar | ilk sepet | +20 $ medyan | $/gun panel 0.20 $ | $/gun test %0.01 | 200 $ gitmesi / 22 gun | 1-10 Ara 2026 |
|---|---|---|---|---|---|---|
| **surum 56: 5 x 0.03, en gec 15 dk** | **en fazla 15 dk** | **6 dk** | **-16.51 / -72.74** | **-47.64 / -125.81** | **14.7 / 28.4** | **-1 170 $** |
| surum 55: 5 x 0.03, sadece 72/28 | medyan 39 dk | 4 dk | -14.69 / -39.01 | -30.09 / -74.61 | 10.5 / 21.2 | -55 $ |
| 3 x 0.03, en gec 15 dk | en fazla 15 dk | 9 dk | -12.46 / -21.56 | -11.50 / -56.47 | 7.7 / 20.5 | -90 $ |
| 5 x 0.03, hep RSI tarafi | hemen | 6 dk | -29.85 / -100.32 | -42.15 / -137.71 | 17.2 / 31.5 | -165 $ |

- Bekleme kisaldikca gunde daha cok sepet; her 12-17 sepetten 1'i 200 $'i bitiriyor: 5 x 0.03 + en gec 15 dk ile 2025-26 kosulunda
  gunde 1'den fazla. Iki donemde de arti ayar yok. Sadece demo.

## 57 - Altin Yeni Tur (istek: test ettim, kasa korundu mu, yeni gunde islem acmiyor)

Kullanici surum 56'yi Strategy Tester'da 1-14 Ara 2026 calistirdi: panel "RISK BITTI, kasa +370.20 $ korundu", bakiye 355.17 $, bugun
-144.65 $, 0/5 acik: "yeni gunde islem acmiyor". Kasa korundu; bot surum 47'den beri bilerek duruyor: turun 200 $ risk parasi bitti, devam etmek
kasayi riske atar. BASLAT dugmesi Strategy Tester'da calismaz. Bakiyenin kasanin ~15 $ altinda kalmasi: 5 x 0.03 sepet hizli, kapanis sinirdan
sonraki tikte oluyor.

`Experts/BTC_57_Altin_Yeni_Tur.mq5` — surum 56 aynen + risk bitince:
- `InpNewRiskMinUSD` 50: hesaba en az 50 $ yatirilirsa (hesap gecmisindeki BALANCE kaydi; baska EA'nin kari sayilmaz) yeni tur kendi baslar,
  riske sadece yatan para girer (en fazla 200 $), eski bakiye korunur. Panel: `RISK BITTI, 355 $ korundu, para yat=devam`.
- `InpRestartNewDay` (varsayilan kapali): ertesi gun TR 08:00'de kasadan yeni 200 $ ile kendi baslar (Strategy Tester'da gunler boyu denemek icin).
- BASLAT eskisi gibi: sifirdan, kasa 0. Eski `BTC_51` log adlari duzeldi. Magic 20261540.

Test (`Tools/research/altin_yeni_gun.py` / `.txt` / `.csv`; 200 $ ile baslayan hesap, dis para yok, 22 islem gunluk 112 pencere, panel spreadi):

| risk bitince | 22 gun sonu medyan 2022-24 / 2025-26 | 200 $ ustu bitiren | 20 $ altinda biten | 1-10 Ara 2026 |
|---|---|---|---|---|
| **dur (surum 56, 57 varsayilan)** | **117 / 46 $** | **%35 / %16** | **%33 / %42** | **363 $** |
| ertesi gun kasadan 200 $ (`InpRestartNewDay`) | -5 / -6 $ | %3 / %5 | %93 / %95 | 220 $ |
| hemen kasadan 200 $ | -7 / -7 $ | %10 / %5 | %90 / %95 | -13 $ |

- Kasayi koruyan sey durmak; kasadan devam edince hesaplarin ~%94'u 22 gunde sifirlaniyor. 1-10 Aralik "dur" sonucu 363 $, kullanicinin
  1-14 Aralik tester sonucu 355.17 $ ile uyumlu. Para yatirip devam kasayi korur ama surum 56 sepeti 2025-26 kosulunda gunde ~1.3 kez 200 $
  kaybediyor (-72.74 $/gun). Sadece demo.

## 58 - Altin Koruma (istek: bot zarar etmeye basladi, guzel cozum bul)

Neden zarar: stopsuz +20 $ / 200 $ risk sepetinde her ~15 sepetten 1'i 200 $'i bitiriyor; gunde ne kadar cok sepet, o kadar cok 200 $ kaybi.
Surum 56-57'nin en gec 15 dk kurali yukselen piyasada SAT, dusen piyasada AL acarak bunu artiriyordu.

`Experts/BTC_58_Altin_Koruma.mq5` — surum 57 aynen (5 x 0.03 ayni anda, stop yok, +20 $, RSI 72/28, kar kilidi, kasa, para yatinca devam) +
- TREND KORUMA (`InpTrendGuardMin` 60, `InpTrendGuardPct` 0.25): son 60 dk fiyat %0.25'ten (3700 $'da ~9 $) fazla yukari gittiyse SAT,
  asagi gittiyse AL acmaz. Panel: `RSI 76, trend +0.31%: SAT yok`; "RSI / 60 dk trend" satiri `RSI 64 | +0.12%`.
- GUNLUK HEDEF `InpDailyTarget` 60 (57: 300): gun +60 $ olunca o gun yeni sepet yok, ertesi gun TR 08:00.
- KURTARMA (`InpRescueAtUSD` 150, `InpRescueTargetUSD` -50): sepet -150 $ gorurse hedef -50 $ olur, fiyat biraz donunce kucuk zararla cikar.
  Panel: `-120.00 $ / -50.00 $ kurtarma`.
- `InpMaxWaitMin` 0: en gec 15 dk zorla giris kapali (15 = surum 57 gibi).
Magic 20261550.

Test (`Tools/research/altin_zarar_cozum.py` / `.txt` / `.csv`; 5 x 0.03; $/gun 2022-24 / 2025-26):

| ayar | $/gun panel 0.20 $ | $/gun test %0.01 | 200 $ gitmesi / 22 gun | sepet / gun | 1-10 Ara 2026 |
|---|---|---|---|---|---|
| surum 56-57 (en gec 15 dk, gun +300) | -16.51 / -72.74 | -47.64 / -125.81 | 14.7 / 28.4 | 12.5 | -1170 $ |
| surum 56 + sadece gun +40 | -2.81 / -13.98 | | 3.2 / 4.4 | 2.2 | +30 $ |
| surum 55 + sadece trend koruma | -21.13 / -13.43 | | 8.5 / 10.2 | 5.6 | +415 $ |
| surum 56 + sadece kurtarma -150 -> -50 | -18.22 / -83.59 | | 14.5 / 30.1 | 14.5 | -828 $ |
| **surum 58 (hepsi, zorla giris yok, gun +60)** | **-7.04 / -2.20** | **-13.44 / -10.44** | **4.3 / 4.3** | **3.3** | **+315 $ (0 kez)** |

- En buyuk etki gunluk hedef (az sepet = az 200 $ kaybi); trend koruma 2025-26'da yardim ediyor, 2022-24'te etmiyor; kurtarma tek basina
  etkisiz. 720 satirin hicbiri iki donemde de arti degil. Bedeli: ilk sepet medyan 60 dk (%44'u 1 saat icinde), gunde ~3 sepet. Sadece demo.

## 59 - Altin Gun 300 (istek: gunluk en az 300 kazanmak)

Kullanici surum 58'i Strategy Tester'da gordu (1 Aralik +51.25 $, gun sonu): "Niye 60 dolar kar olunca duruyor, 300 olunca duracakti",
sonra "Gunluk 300 kazanmak en az".

`Experts/BTC_59_Altin_Gun_300.mq5` — surum 58 aynen (5 x 0.03 ayni anda, stop yok, +20 $, RSI 72/28, trend koruma, kurtarma, kasa) +
`InpDailyTarget` 300: gun (kapanan + acik) +300 $ olana kadar yeni sepet acar. Magic 20261560.

Test (`Tools/research/altin_gunluk_300.py` / `.txt` / `.csv`; her gunun kapanan kari; gun payi 2022-24 / 2025-26; panel spreadi):

| ayar | +300 olan gun | +60 olan gun | 200 $ giden gun | $/gun | 1-10 Ara 2026 |
|---|---|---|---|---|---|
| surum 58 (gun +60) | - | %44 / %42 | %18 / %17 | -7.04 / -2.20 | +315 $ |
| **surum 59 (gun +300)** | **%0 / %0.3** | **%40 / %44** | **%30 / %34** | **-14.97 / -14.17** | **+575 $** |
| surum 57 (en gec 15 dk), gun +300 | %0.3 / %0.2 | %41 / %32 | %49 / %69 | -16.51 / -72.74 | -1170 $ |
| 59 ama 5 x 0.10 lot, sepet +60 $ | %3.0 / %1.3 | %39 / %31 | %62 / %69 | -39.00 / -93.27 | +208 $ |
| 59 ama 5 x 0.15 lot, sepet +100 $ | %5.5 / %2.0 | %40 / %28 | %64 / %72 | -45.86 / -122.75 | -1138 $ |

- +300 $ = bir gunde 15 kayipsiz +20 $ sepet; 200 $ riskle neredeyse hic olmuyor (1-10 Aralik'ta hicbir ayarda 0/8 gun). Lot buyutmek
  +300 gununu biraz artiriyor ama gunlerin %60-70'inde 200 $ gidiyor. Hicbir ayar ortalamada arti degil. Sadece demo.

## 60 - Altin Bakiye Lot (istek: gunluk bunu 300 kazanacak ayar)

Kullanici surum 58'in Strategy Tester raporunu gonderdi (`XAUUSDm` M1, 1-14 Ara 2026, gercek tik, 1:200, 200 $, gun hedefi 500):
+841.47 $, 9 islem gunu, 50 sepet (42 kazanan); gunler +122 +58 +139 +29 +21 +52 +390 -97 +128. +344.76 $ tek sepetten: 9 Ara 19:00
sunucu (Fed karari dakikasi) acilan SAT sepeti fiyat 1 dk'da 25 $ dusunce. O olmadan gunde ~+55 $; 0.03 lotla 300 icin 3-6 kat lot gerekir.

`Experts/BTC_60_Altin_Bakiye_Lot.mq5` — surum 59 aynen (gun +300) + `InpLotPerBalanceUSD` 200 / `InpMaxLot` 0.15: her 200 $ bakiye icin
emir basi 0.03 lot (200 $ = 0.03, 400 $ = 0.06, 1000 $+ = 0.15). Lot k katina cikinca sepet hedefi (+20 $ x k), kurtarma, kar kilidi ve
turun riski (200 $ x k) de k kati: kasa korumasi zayiflar. Panel "Toplam lot" satiri `0.00 lot | sonraki 0.09`. Strategy Tester'da kaldirac
1:2000 olmali (1:200'de buyuk lota teminat yetmez). `InpLotPerBalanceUSD` 0 = surum 59. Magic 20261570.

Test (`Tools/research/altin_gun_300_lot.py` / `.txt` / `.csv`; hesap 200 $ ile baslar, dis para yok, risk bitince bot durur; 2022-24 / 2025-26):

| ayar | 1-10 Ara 2026 gunler | Ara toplam | 22 gun sonu < 20 $ | +300 olan gun | $/gun |
|---|---|---|---|---|---|
| surum 59 (hep 0.03) | +160 +40 +92 +60 +75 +80 +55 +12 | +575 $ | %48 / %35 | %0 / %0.1 | -3.41 / -0.94 |
| hep 0.06, risk 400 | +320 +80 +185 +120 +150 +160 +110 +25 | +1150 $ | %78 / %63 | %0.3 / %1.1 | -5.16 / -1.04 |
| hep 0.10, risk 667 | -200 (risk bitti, durdu) | -200 $ | %87 / %74 | %2.4 / %3.1 | -5.36 / -3.41 |
| **surum 60 (bakiyeye gore, en fazla 0.15)** | **+160 +50 +320 +40 +300 +300 +265 +68** | **+1502 $** | **%64 / %53** | **%1.8 / %2.0** | **-4.01 / -4.44** |

- Aralik'ta bakiye buyudukce gunde ~300'e cikiyor; 4 yillik testte her 22 gunluk pencerede risk en az bir kez bitiyor ve hesaplarin
  yarisindan fazlasi 20 $ altinda kaliyor. Ortalama gunde 300 $ yapan ayar yok (0/112 pencere). Sadece demo.

## 61 - Altin Trend Yonu (istek: yon fark yiyor, uzun test yap gorursun)

Uzun yon testi (`Tools/research/altin_yon_uzun.py` / `.txt` / `.csv` / `_yil.csv` / `_izgara.csv` / `_hesap.csv`): surum 58-60 sepeti
(5 x 0.03 ayni anda, stop yok, +20 $, kurtarma, kilit, gun +300, 200 $ biterse yeniden 200 $), Ocak 2022 - 10 Aralik 2026, 1255 islem
gunu. Giris ani hep M1 RSI 72/28; sadece yon degisir. $/gun, panel spreadi 0.20 $:

| yon | 2022 | 2023 | 2024 | 2025 | 2026 | 5 yil $/gun | 200 $ gitti | sepet/gun |
|---|---|---|---|---|---|---|---|---|
| RSI geri donus (surum 55) | -8.4 | -17.3 | -13.2 | -35.6 | -68.2 | -28.4 | 813 | 11.0 |
| + 60 dk trend koruma (surum 58-60) | -9.6 | -15.1 | -17.3 | -21.7 | -5.4 | -14.0 | 451 | 6.2 |
| RSI ters (momentum) | -28.5 | -12.5 | -26.6 | -86.1 | -172.1 | -64.6 | 1241 | 15.1 |
| o anki 4 saat trend yonu | -34.2 | -18.5 | -35.0 | -59.8 | -132.9 | -55.6 | 1149 | 14.3 |
| rastgele yon | -21.5 | -6.7 | -27.1 | -47.9 | -112.1 | -42.7 | 1005 | 12.9 |
| sadece 4 saat trend (%0.1 ustu) yonunde geri donus | -0.9 | +4.0 | +2.5 | +0.5 | +5.5 | +2.4 | 122 | 2.2 |
| **surum 61: sadece 2 saat trend (%0.1 ustu) yonunde geri donus** | **+2.5** | **+1.1** | **+0.8** | **+1.6** | **+4.9** | **+2.2** | **45** | **1.0** |

Zor test spreadinde (0.37 $) surum 61 -0.2 $/gun (yillar -0.9 +1.1 -3.3 -1.0 +3.4), surum 58-60 -24.2. Ayar 144 ayarlik izgaradan
secildi (60'i arti): avantaj kucuk, gelecekte de arti olacagi kesin degil.

`Experts/BTC_61_Altin_Trend_Yonu.mq5` — surum 60 aynen (5 emir ayni anda, stop yok, RSI 72/28, kurtarma, kasa, gun +300, lot bakiyeye
gore) + TREND YONU: her 1 dk mum kapanisinda son `InpTrendDirMin` (120) dk fiyat degisimi `InpTrendDirPct` (%0.10, ~3.7 $) ustu yukari
ise sadece AL (RSI 28 alti), asagi ise sadece SAT (RSI 72 ustu), arada sepet yok. 60 dk trend koruma kapali (`InpTrendGuardPct` 0).
Panel "RSI / 2 saat trend" satiri `RSI 64 | +0.15% AL`; durum satiri `2 saat yukari: RSI 28 alti AL bekler` / `2 saat yatay: sepet yok,
bekler` / `RSI 75 ama 2 saat yukari: SAT yok`. `InpTrendDirMin` 0 = surum 60; 240 = 4 saat (gunde ~2 sepet, zor testte -3.2 $/gun).
Magic 20261580.

Hesap testi (200 $ ile baslar, dis para yok, risk bitince durur; 22 islem gunluk pencereler 2022-24 / 2025-26; panel spreadi):

| ayar | $/gun | 22 gun sonu < 20 $ | risk bitti (durdu) | 1-10 Ara 2026 gunler |
|---|---|---|---|---|
| surum 60 | -4.01 / -4.44 | %64 / %53 | %100 / %100 | +160 +50 +320 +40 +300 +300 +265 +68 = +1502 |
| **surum 61 (lot bakiyeye gore)** | **+1.20 / +5.51** | **%36 / %37** | **%51 / %65** | **+100 +35 +20 +0 +20 +0 -35 +0 = +140** |
| surum 61, hep 0.03 | +0.95 / +1.74 | %33 / %28 | %49 / %65 | ayni (+140) |

- Yon cok fark ediyor: sadece trend yonundeki geri donus uzun vadede kaybi kesiyor. Bedeli: gunde ~1 sepet, bazen saatlerce bekler;
  Aralik'ta surum 60'tan cok daha az kar. Ortalama gunde 300 $ yapan ayar yine yok. Sadece demo.

## 62 - Altin Dusuk Spread (istek: zarar ediyor, test devam et)

Test (`Tools/research/altin_61_zarar.py` / `.txt` / `.csv` / `_ay.csv` / `_spread.csv`; surum 61 sepeti, Subat 2022 - 10 Aralik 2026,
200 $ biterse yeniden 200 $):

- Ay ay (panel spreadi): 59 ayin 21'i eksi (%36), en kotu ay -477.5 $, en fazla 2 ay ust uste eksi, ortalama +2.1 $/gun. 2026: Oca +470,
  Sub +435, Mar +30, Nis +68, May -165, Haz +115, Tem +72, Agu +22, Eyl +385, Eki -215, Kas -172, Ara (1-10) +140.
- 288 ayar (RSI 72/28 - 75/25, 2 / 4 saat trend, esik, sepet hedefi 20-60 $, kurtarma, 3 / 5 emir, risk 100 / 200 $) iki spreadde:
  2022-24'te iyi olan ayar 2025-26'da iyi degil (sira korelasyonu -0.18 panel, 0.23 zor). Ayar degistirmek guvenilir degil.
- Spread en buyuk etken:

| spread | $/gun | 200 $ gitti (5 yil) | eksi ay |
|---|---|---|---|
| yok | +4.03 | 38 | %36 |
| 0.11 $ | +2.92 | 42 | %34 |
| **0.20 $ (panel)** | **+2.06** | **45** | **%36** |
| 0.37 $ (zor test) | -0.05 | 54 | %46 |
| 0.55 $ | -1.39 | 60 | %53 |
| 0.74 $ | -3.40 | 70 | %56 |

`Experts/BTC_62_Altin_Dusuk_Spread.mq5` — surum 61 aynen + `InpMaxSpreadUSD` 0.30: alis-satis farki 0.30 $ ustundeyse yeni emir yok,
spread dusunce ayni sinyalle girer. Panel "Spread / limit" `0.20 $ / 0.30 $`, durum `Spread 0.45 $ > 0.30 $, bekleniyor`. Test sabit
spreadle yapildigi icin sinirin etkisi olculemiyor. Panel hep 0.30 $ ustu gosteriyorsa 0.40 yapin (0 = surum 61). Gun hedefi +300
aynen. Magic 20261590. Sadece demo.

## 63 - Altin En Yuksek Lot (istek: dosya ver, lotu en yuksege cek, dene)

Test (`Tools/research/altin_en_yuksek_lot.py` / `.txt` / `.csv`): 200 $ ile baslar, dis para yok, 200 $ tur riski biterse bot durur;
22 islem gunluk pencereler (Subat 2022 - Kasim 2026; 2022-24 / 2025-26), panel spreadi 0.20 $, sepet +20 $, kurtarma -150 -> -50,
kilit 100 $ / %75, gun +300. 1 dk mum icinde fiyat once ters ucu, sonra lehte ucu gezer.

| lot (5 emir toplam) | $/gun | 22 gun sonu < 20 $ | ortanca bitis gunu | 1-10 Ara 2026 |
|---|---|---|---|---|
| **0.15 (surum 62)** | **+0.95 / +2.68** | **%33 / %28** | - | **200 -> 340** |
| 0.30 | -2.36 / -3.11 | %42 / %40 | - | 200 -> 165 |
| 0.50 | -3.92 / -5.33 | %49 / %51 | - / 13. gun | 200 -> 158 |
| 1.00 | -5.43 / -8.67 | %59 / %91 | 8. / 3. gun | 200 -> 75 |
| EN YUKSEK (surum 63) | -7.97 / -8.64 | %72 / %86 | 5. / 3. gun | 200 -> 71 (1. gun) |

- Surum 58 yonuyle de ayni: EN YUKSEK %72 / %65 biter, ortanca 1. gun; 1 Aralik -200 $.
- Hicbir lotta gunde +300 $ olan gun yok.
- 1 Aralik 2026 EN YUKSEK: 5 sepet ayni dakikalarda +20 $ (0.95 -> 1.35 lot, sepet basina spread 19-27 $), sonra 1.45 lot SATIS:
  spread yuzunden kilit hemen -29 $ ile kapatti, sonra 1.3 lot SATIS -200 $: bakiye 71 $, bot durdu.
- Neden: 1 lotta +20 $ hedef sadece 0.20 $ fiyat hareketi, spread ile ayni boyda. Kazanc hizlanir ama her ters sepet 200 $ goturur.

`Experts/BTC_63_Altin_En_Yuksek_Lot.mq5` — surum 62 aynen + `InpMaxLotByMargin` (true), `InpMarginUsePct` 90, `InpMarginMaxLot` 50:
sepet acilirken emir basi lot = bos teminat x %90 / (1 lot teminati x emir sayisi). Panel "Toplam lot" satiri `0.00 lot | sonraki 5 x 0.19`,
durum `5/5 ALIS acildi (RSI 27), 0.19 lot, hedef +20 $`. Sepet hedefi, kurtarma, kilit, tur riski ve gun +300 lotla buyumez.
`InpMaxLotByMargin` false = surum 62. Strategy Tester'da kaldirac 1:2000 secin (1:200'de 200 $ ile 5 x 0.01). Broker stop out tur
riskinden once kapatabilir. Magic 20261600. Sadece demo.

## 64 - Altin Uc Kenar (istek: gunluk kara ulasacak ultra hizli bot, cok profesyonel analiz, en iyi sonucu bulana kadar durma)

Arastirma (`Tools/research/altin_pro_ozet.txt`, `pro_lib.py`, `altin_pro_aileler.py`, `altin_pro_saglamlik.py`, `altin_pro_ml.py`,
`altin_pro_portfoy.py`, `altin_64_ea_tekrar.py`): altin 1 dk Ara 2021 - 10 Ara 2026, secim sadece 2022-24, 2025 dogrulama, 2026 son test,
spread fiyatin %0.01'i (4 000 $'da 0.40 $), rastgele yon karsilastirmasi. Dis kaynaklar: gun ici momentum (Gao-Han-Li-Zhou 2018),
altin vadeli gece etkisi (Ma-Bouri-Xu-Zhou), altin saat etkisi (Donati-Jung tezi), ORB ve volatilite kirilimi.

| aile | ayar | 2022-24 arti | + 2025 arti | + 2026 arti |
|---|---|---|---|---|
| saat etkisi | 288 | 22 | 18 | 9 |
| gun ici momentum | 384 | 117 | 79 | 44 |
| acilis araligi kirilimi | 120 | 15 | 12 | 8 |
| volatilite kirilimi | 6 | 2 | 2 | 2 |
| RSI dakika scalp | 96 | 10 | 0 | 0 |
| Donchian kirilimi | 72 | 3 | 0 | 0 |

- LightGBM 15/30/60 dk yon tahmini: kazanma ~%50, 2026'da hepsi eksi. Hizli (dakika) bir kenar bulunamadi.
- Secilen 3 kenar (0.01 lot, yil $): K1 London +252 / +201 / +306 / +828 / +109, K2 kirilim +78 / +119 / +207 / +40 / +1844,
  K3 Asya -7 / +108 / +182 / +334 / +173; toplam +323 / +428 / +695 / +1202 / +2126 (2022 ... 2026). Gunde ~2.4 islem, islem 4-12 saat.
- EA tekrari (EA kurallari dakika dakika), 200 $, risk %1, en kucuk lot riski en fazla %10:

| baslangic | son | en buyuk dusus | +300 $ gun |
|---|---|---|---|
| 1 Oca 2022 -> 31 Ara 2024 | 1 362 $ | %44 | 0 |
| 1 Oca 2025 -> 10 Ara 2026 | 2 838 $ | %43 | 4 |
| 1 Oca 2026 -> 10 Ara 2026 | 107 $ | %52 | 0 |
| 1 Tem 2026 -> 10 Ara 2026 | 484 $ | %60 | 0 |
| 1 Ara 2026 -> 10 Ara 2026 | 211 $ | %39 | 0 |

- 6 aylik pencereler (2024-07 .. 2026-06 baslangic): 200 $ %67 kazancli (ortanca 598 $), 500 $ 24/24 kazancli (ortanca 1 140 $,
  is gunu basina +5.4 $), 2 000 $ 24/24 (ortanca 2 642 $). 200 $ altin icin kucuk: 0.01 lot bile islem basina 11-20 $ risk.
- Risk %2-3 ve en kucuk lot siniri %25-40 2022-24'te daha iyi degildi; 2024-07 sonrasi baslangiclarin 1/4-1/3'u 100 $ altina dustu.

`Experts/BTC_64_Altin_Uc_Kenar.mq5` — yeni bot, sepet / kurtarma / kilit yok. Her kenar gunde en fazla 1 islem, stop emirle birlikte gider.
Lot = bakiye x `InpRiskPct` (1) % / (stop mesafesi x 1 lotun degeri); 0.01 riski bakiyenin `InpMaxMinLotRiskPct` (10) %'sinden fazlaysa
o islem acilmaz. Gun hedefi `InpDailyTarget` +300 $ (islem gunu NY 17:00 - 17:00). Spread `InpMaxSpreadUSD` 0.80 $ ustundeyse 15 dk bekler.
Saatler New York saatiyle (ABD yaz saati otomatik): kis saatinde K1 karari TR 12:31, K1 kapanis TR 00:01, K2 seviyeleri TR 01:00'dan,
kapanis TR 00:55, K3 alis TR 02:30, kapanis TR 05:30 (yaz saatinde bir saat erken). Panel: bakiye, bugun kapanan, her kenarin durumu
(`AL > 3712.40 | SAT < 3690.10`, `AL acik +4.20 $`, `en kucuk lot riski 14.80 $ cok`), siradaki olay, NY / sunucu / TR saati.
Magic 20261611 (K1), 20261612 (K2), 20261613 (K3). Sunucu saati UTC olmali (Exness). Sadece demo.

**DUZELTME (16 Ara 2026):** arastirma verisinin Ara 2021 - Mar 2025 kismi UTC degil broker saatiydi (UTC+2/+3), Nis-Eyl 2025 karisik.
K1 ve K3'un saatleri 2022-24'te aslinda 2-3 saat kaymis saatlerde secildi. `Tools/research/altin_veri_utc.py` ile saat duzeltilince
(0.01 lot, yil $): 2022 -132, 2023 +141, 2024 +332, 2025 +1249, 2026 +2262; K1 2022-24 +4 / -2 / -4, K3 -146 / +74 / +14, yalniz K2 her yil arti.
Surum 64 varsayilan 200 $: 2022-24 -> 36 $, 2025 - 10 Ara 2026 -> 3 295 $, son 30 gun gunde +0.46 $. Yukaridaki tablo eski (kaymis) veriyle.

## 65 - Altin Kirilim 200 (istek: gunluk en az 200 kazanacak, ona gore ayarla)

Once veri duzeltildi: `Tools/research/altin_veri_utc.py` (Ara 2021 - Mar 2025 broker saati UTC+2/+3 idi; her gunun molasi NY 17:00'a hizalandi).
Duzeltilmis veriyle `altin_pro_aileler.py` / `altin_pro_saglamlik.py` yeniden kosuldu (`*_utc.csv`), adaylar `altin_65_secim.py` ile
komsu ayarlar ve rastgele yonla sinandi (zor spread, bp/gun A 2022-24 / B 2025 / C 2026, komsu ortalamasi):

| aile | kural | rastgele yon |
|---|---|---|
| Asya acilis momentumu (NY 18:00 + 30-90 dk) | 0.20 / 3.98 / 5.33 | -0.03 / 2.75 / 6.71 |
| NY acilis araligi kirilimi (08:30-09:30) | 1.49 / 0.47 / -2.59 | 0.19 / -0.01 / -2.49 |
| **gunluk volatilite kirilimi (Williams)** | **1.47 / 1.69 / 12.94** | -3.03 / -0.30 / 7.11 |
| gun sonu alisi (NY 13:00-16:00 -> 16:55) | -0.11 / 0.77 / -1.71 | - |

`Tools/research/altin_65_rapor.py` (EA kurallari dakika dakika, seans sonu kapanis, gun hedefi +200 $):

| hesap | 2022-24 | 2025 - 10 Ara 2026 | 1 Oca - 10 Ara 2026 | son 30 gun | +200 $ gun (2025-26) |
|---|---|---|---|---|---|
| 200 $ | 12 $ | 2 211 $ (dusus %68) | 1 649 $ | 130 $ | 2 |
| 500 $ | 880 $ | 2 352 $ | 2 263 $ | 396 $ | 2 |
| 1 000 $ | 1 301 $ | 4 490 $ (dusus %23) | 3 074 $ | 896 $ | 12 |

- 0.01 lot yil: 2022 +17, 2023 +75, 2024 +321, 2025 +230, 2026 +2003 $. Ortalama 200 $/gun icin 2024'te 1.6, 2025'te 2.4, 2026'da 0.24 lot gerekirdi.
- 200 $, risk %10-20: +200 $ gun 6 ayda 2-7'ye cikar, ama 2022-24 baslangiclarinin %23-63'u 50 $ altina duser.
- Islem gunlerinin %96'sinda 1 islem; giris gun basindan (NY 17:00) ortanca 4 saat sonra.

`Experts/BTC_65_Altin_Kirilim_200.mq5` — surum 64 iskeleti: `InpUseWilliams` true, `InpUseLondon` / `InpUseAsia` false, `InpDailyTarget` 200,
`InpRiskPct` 2, `InpMaxMinLotRiskPct` 25, yeni `InpCloseBeforeEndMin` 10 (broker seans tablosuna gore Cuma kapanisindan ve gunluk moladan
10 dk once acik islem kapanir, yeni islem acilmaz). Panel: K2 satirinda `AL > ... | SAT < ...` seviyeleri, durum `Bekliyor: K2 kirilim seviyesi`.
Kis saatinde seviyeler TR 01:00'da kurulur, islem en gec TR 00:55'te kapanir (yaz saatinde birer saat erken). Magic 20261622. Sunucu saati UTC olmali (Exness). Sadece demo.

## 66 - Altin Kirilim Hizli (istek: hizli islem bulmuyor; panel kisa ve dikkat cekici olsun)

Kullanicinin ekran goruntusu surum 63'tu (TR 10:19, "2 saat asagi: RSI 72 ustu SAT bekler", bugun 0 islem). Surum 65'in de ayni sorunu var:
gunde 1 islem, kirilim cogunlukla TR 02:00-08:00 arasi; bot TR 10:00'da takilirsa gunlerin %70'inde kirilim coktan olmustur ve o gun islem yok.

`Tools/research/altin_66_test.py` (saati duzeltilmis veri, zor spread %0.01, secim yalniz A 2022-24'e bakarak; B 2025, C 2026 dogrulama):

| ek kural | A 2022-24 | B 2025 | C 2026 | rastgele yon (A / B / C) | karar |
|---|---|---|---|---|---|
| gec takilma, NY 02:00 (TR 10:00 kis): ilk kirilim yonunde hemen gir, stop 0.5 R | +4.22 bp | +12.13 bp | +9.19 bp | -0.76 / +3.76 / -2.02 | **alindi** |
| stop olunca karsi yone 2. islem | -3.60 bp | +2.99 bp | -5.23 bp | -0.55 / -1.17 / -10.18 | alinmadi |
| stoptan sonra ayni yone tekrar giris | +1.11 bp | -0.36 bp | -19.58 bp | -2.62 / +2.98 / -5.00 | alinmadi |
| stop 0.3 R (0.5 yerine) | gunluk akista +0.73 $ (0.5 R: +1.02 $) | | | | alinmadi |

Gec giris NY 23:00 / 02:00 / 05:00'te A'da hep arti (+3.3 / +4.2 / +4.4 bp). "Fiyat hala seviyenin otesindeyse gir" filtresi A'da tutarli degil, alinmadi.

Her islem gunu TR 10:00'da (NY 02:00) 200 $ ile takilip o gun tek islem (risk %2 -> hep 0.01 lot):

| donem | islemli gun | takilir takilmaz | gunde | en iyi / en kotu gun | surum 65 ayni saatte islemli gun |
|---|---|---|---|---|---|
| 2022-24 | %97 | %60 | +1.02 $ | +82 / -49 $ | %37 |
| 2025 | %95 | %76 | +1.68 $ | +143 / -67 $ | %20 |
| 2026 (10 Ara'ya kadar) | %86 | %83 | +4.34 $ | +222 / -73 $ | %16 |
| son 30 gun (10 Kas - 10 Ara 2026) | %91 | %86 | **-1.86 $** | +100 / -73 $ | %9 |

- 0.01 lot riski siniri %25 -> %40: 2026'da dunku aralik cogu gun 100 $'in ustunde (son 30 gunde ortanca 129 $), %25 sinirla 200 $ hesap
  gunlerin %51'inde (son 30 gunde %36) islem acabiliyordu. Bedeli: tek stop 200 $'in %40'ina (80 $) kadar. Karsilastirma `altin_66_test_s0.5_c0.25.txt`.
- Surekli acik, 200 $, sinir %40: 2022-24 -> 628 $ (dusus %83), 2025 - 10 Ara 2026 -> 1 949 $ (dusus %68), son 30 gun -> 68 $. 1 000 $: 2025-26 -> 4 490 $.
- +200 $ gun: 200 $ ile 5 yilda 1 gun. Gunde en az 200 $ yine yok.

`Experts/BTC_66_Altin_Kirilim_Hizli.mq5` — yalniz kirilim kurali (K1/K3 kodu cikarildi). Yeni `InpLateEntry` true (gec baslayinca hemen gir),
`InpMaxMinLotRiskPct` 40, `InpDrawLevels` true (grafikte AL / SAT seviye cizgileri). Yeniden baslarsa bugun islem acildiysa tekrar acmaz.
Panel 272 x 276 (eski 300 x 396): koyu baslik, altin serit ve `S66` rozeti; buyuk BUGUN K/Z (kapanan + acik), +200 $ hedef cubugu; bakiye / varlik
tek satir; durum karti (renkli serit, `Gec basladi: SAT giriyor`, `SAT acik 0.01 lot +14.60 $` / `stop ... kapanis TR 00:55`, `Kirilim bekleniyor`);
AL / SAT seviye kartlari (fiyata uzaklik, `ilk kirilim`); DURDUR / KAPAT; alt satir TR saati, spread, toplam. Onizleme (tarayicida cizildi, MT5 degil):
`Tools/research/altin_66_panel_onizleme.png`. Magic 20261660. Sunucu saati UTC olmali (Exness). Sadece demo.

## 67 - Altin Tek Lot (istek: kazanc dusuk, gerekirse tek islem 1 lot gireriz)

200 $ hesapta 1 lot = 100 ons: fiyat 2 $ oynarsa 200 $. Kural: surum 66'nin yonu (islem gunu acilisi +- 0.25 x dunku aralik, ilk gecilen yon;
gec takilinca kirilim olduysa hemen), gunde tek islem, hedef net +200 $, stop net -180 $ (200 $'in %90'i), olmazsa NY 16:55 / seans sonu.

`Tools/research/altin_67_tek_lot.py` (saati duzeltilmis veri; her gun TR 10:00'da 200 $ ile takil; panel spread 0.20 $ / zor 0.37 $ fiyat;
rastgele = ayni giriste iki yonun ortalamasi; gunde $):

| lot | +200 $ gun (2022-24 / 2025 / 2026) | -180 $ gun | gunde $ panel spread | gunde $ zor spread | rastgele yon (panel) | sonuca ortanca dk |
|---|---|---|---|---|---|---|
| **1.00** | %44 / %43 / %46 | %56 / %57 / %54 | -13.5 / -16.9 / -5.0 | -21.1 / -32.4 / -23.9 | -14.6 / -17.7 / -16.0 | 15 / 2 / 0 |
| 0.50 | %46 / %49 / %49 | %54 / %51 / %51 | -4.7 / +4.6 / +6.1 | -12.4 / -1.5 / -9.7 | -4.4 / -11.5 / -2.6 | 63 / 13 / 2 |
| 0.30 | %46 / %51 / %45 | %51 / %49 / %55 | +0.9 / +12.3 / -8.1 | -1.2 / +7.7 / -12.9 | -4.4 / -5.5 / -8.1 | 152 / 43 / 10 |
| 0.10 | %19 / %37 / %42 | %20 / %41 / %57 | +9.4 / +0.7 / -19.2 | +8.7 / +0.3 / -20.8 | -1.5 / -2.1 / -6.5 | 741 / 390 / 132 |

- 1 lotta hedef ya da stop dakikalar icinde gelir; kirilim yonu 1 lotta rastgeleden anlamli iyi degil (2022-24 -13.5 / -14.6 $). Spread her islemde 20-37 $.
- Son 30 gun (10 Kas - 10 Ara 2026, 21 gun), 1 lot: %62 +200, gunde +55 $ (kucuk ornek).
- -180 $ gunden sonra hesapta ~20 $ kalir; ertesi gun 1 lot icin yeniden 200 $'a tamamlamak gerekir.
- Teminat: 1 lot 3 700 $ altinda 1:2000'de ~185 $; 200 $'da bot en fazla ~0.97 lot acar. Strateji Test Cihazinda 1:200 ile en fazla ~0.09 lot: 1:2000 ile test edin.

`Experts/BTC_67_Altin_Tek_Lot.mq5` — surum 66 iskeleti ve paneli (baslik ALTIN TEK LOT, rozet S67). Yeni `InpLot` 1.00, `InpTakeProfitUSD` 200,
`InpStopLossUSD` 180 (emre hedef ve stop fiyati olarak yazilir); `InpRiskPct` / `InpMaxMinLotRiskPct` / `InpWilStopX` yok. Durum kartinda acik islemin
hedef ve stop fiyati. Magic 20261670. Sunucu saati UTC olmali (Exness). Sadece demo.

## 68 - Altin Sifirla (istek: hedefe ulasinca sifirlama tusu koy)

`Experts/BTC_68_Altin_Sifirla.mq5` — surum 67 (tek islem, 1 lot, +200 $ hedef / -180 $ stop, kirilim yonu) + panelde ucuncu tus SIFIRLA.
Gun hedefi dolunca ya da gunun islemi bitince tus altin rengi yanar. Basinca onay sorar; bugunku kar / zarar sayaci o andan baslar (BUGUN 0.00 $,
alt satirda `sifir TR 10:24`), gunun islem hakki geri gelir, DURDUR kalkar. Bugun kirilim olduysa bot hemen ilk kirilim yonunde yeni islem acar,
olmadiysa kirilimi bekler. Acik islem varken calismaz. Sifirlama zamani terminal degiskeninde (`A68_SIFIRLA_<sembol>_<magic>`) saklanir; bot yeniden
baslarsa ayni gun yine o andan sayar; ertesi islem gunu kendiliginden sifirdan. Onizleme: `Tools/research/altin_68_panel_onizleme.png`. Magic 20261680.

`Tools/research/altin_68_sifirla.py` (saati duzeltilmis veri; her gun TR 10:00'da 200 $, 1 lot; her +200'den sonra ~1 dk icinde SIFIRLA, gunde en fazla 5 islem):

| | 2022-24 | 2025 | 2026 | son 30 gun |
|---|---|---|---|---|
| 1. islem: +200 orani, islem basina $ | %44, -13.5 | %43, -16.9 | %46, -4.9 | %62, +55.2 |
| SIFIRLA sonrasi 2. islem (rastgele yon) | %46, -5.6 (-10.8) | %39, -33.0 (-16.9) | %47, -2.0 (-32.8) | %46, -4.6 |
| 3. islem | %53, +21.4 | %39, -32.0 | %29, -70.4 | %33, -53.3 |
| gun ortalamasi, yalniz 1. islem | -13.5 $ | -16.9 $ | -4.9 $ | +55.2 $ |
| gun ortalamasi, her +200'den sonra SIFIRLA | -10.9 $ | -37.8 $ | -24.9 $ | +20.0 $ |
| +400 $ ve ustu gun | %11 | %6 | %6 | %10 |

Zor spread (0.37 $): yalniz 1. islem -21.1 / -32.4 / -23.9 $, SIFIRLA ile -27.7 / -61.3 / -50.6 $. SIFIRLA sonrasi her islem ayni yazi-tura;
2025-26'da gunu ortalamada kotulestirdi. Sadece demo.

## 69 - Altin Koruma (kullanici: "hesap sifirlaniyor boyle")

Surum 67/68 200 $ hesapta 1 lot acip stopu -180 $'a koyuyordu: tek kayip hesabin %90'i. `Tools/research/altin_69_koruma.py` (saati duzeltilmis veri;
kullanicinin akisi: her gun TR 10:00'da takil, gun sonunda 200 $ ustu cekilir, zararda para eklenmez; 22 islem gunluk pencereler, her gun bir pencere;
sifirlandi = bakiye 20 $ altina dustu) once bunu olctu: 1 lot +200 / -180 ile her pencerede hesap sifirlandi (%100 / %100 / %100).

Sonra ayni yonde (gun acilisi +- 0.25 x dunku aralik, ilk gecilen taraf, gec takilinca hemen) stop / hedef / risk payi tarandi: stop fiyatta 1-20 $ ya da
0.25 / 0.5 x dunku aralik, hedef 1-4 x stop ya da yok, risk bakiyenin %5-50'si (378 ayar x 2 spread). Ayar yalniz 2022-24 ile secildi (sifirlanan
pencere %5 ve alti, en yuksek kazanc): stop 0.5 x aralik, hedef 2 x stop, risk %25; 0.01 lot siniri %40 (%50 ile ayni kazanc, daha az sifirlama).
Fiyatta sabit stoplu (1-20 $) ayarlar 2026'da eksi kaldi.

| her gun TR 10:00, 200 $ | 2022-24 | 2025 | 2026 | son 30 gun |
|---|---|---|---|---|
| gunde $ (panel spread 0.20 $) | +2.20 | +1.78 | +2.55 | +2.66 |
| gunde $ (zor spread 0.37 $) | +1.88 | +1.76 | +2.49 | +2.61 |
| rastgele yon, gunde $ (panel) | -0.24 | +0.48 | -0.32 | +0.59 |
| 22 gunde hesabi 20 $ altina dusen pencere | %2.6 | %0 | %0 | %0 |
| 22 gunde islem acilan gun | 21.7 | 18.1 | 12.8 | 13 |
| 22 gun sonunda toplam (ortanca) | +16 $ | +33 $ | +44 $ | +56 $ |
| 0.01 lot siniri %25 / %33 / %50 ile gunde $ | +2.03 / +2.08 / +2.20 | +1.71 / +2.51 / +2.53 | +1.21 / +2.50 / +2.88 | |

- Hedefe ulasan islem %12 / %12 / %11, stop %35 / %29 / %29, gerisi NY 16:55'te kapanir; sonuc ortanca 9-14 saat. +200 $'lik gun yok.
- 200 $ bakiyede stop olursa zarar ortanca 44 / 41 / 46 $; %25'i (50 $) asan gun %0 / %10 / %39, en cok ~80 $ (%40).
- 2026'da aralik genis: 0.01 lot bile %40'tan fazla risk oldugu icin 22 gunun ~9'unda islem yok.

`Experts/BTC_69_Altin_Koruma.mq5` — surum 68 paneli (baslik ALTIN KORUMA, rozet S69; DURDUR / KAPAT / SIFIRLA). Yeni girdiler `InpRiskPct` 25,
`InpMaxMinLotRiskPct` 40, `InpWilStopX` 0.5, `InpTPxStop` 2.0 (0 = hedef yok); `InpLot` / `InpTakeProfitUSD` / `InpStopLossUSD` yok. Kirilim olunca
durum kartinda "0.01 lot: zarar en cok -46 $, hedef +92 $" gibi; 0.01 lot cok riskliyse nedeni. SIFIRLA zararli gunde calismaz ("hesap korumasi:
yeni islem yeni gun TR 01:00"). Magic 20261690. Sunucu saati UTC olmali (Exness). Sadece demo.

## 70 - Altin Her Gun (kullanici: "gene islem bulmuyor, cok bekliyor")

Surum 69 iki yerde beklir: bugunku kirilim henuz olmadiysa onu bekler; dunku aralik genisse (stop 0.5 x aralik, 0.01 lot bakiyenin %40'indan fazla
risk) o gun hic girmez. `Tools/research/altin_70_hemen.py` (saati duzeltilmis veri; her gun takil, 200 $ ustu cekilir, zararda para eklenmez,
22 islem gunluk pencereler; takilma TR 10:00 / 12:00 / 14:00 / 16:00 / 18:00):

- Takilinca kirilim olmus gun: TR 10:00 %60-86, TR 14:00 %83-93, TR 18:00 %91-97. Olmayan gunlerde ortanca 1-4.5 saat bekler; bunlarin
  %7-50'sinde o gun kirilim hic olmaz. Asil kayip genis gunlerde: surum 69 2026'da 22 gunun ancak 14'unde islem acti.
- Cozum: gun atlanmaz, stop kisalir (stop = en kisa (0.5 x aralik, 0.01 lotun bakiyenin %X'ini kaybettigi mesafe)).
- Kirilim yokken hemen girme kurallari (fiyat gun acilisina gore, son 60 dk, dunku yon) tersleri kadar: 2022-24 ortalama +1.63 / +1.44 / +1.45 $,
  tersi +1.35 $; kirilimi beklemek +1.97 $.

5 takilma saatinin ortalamasi, hedef 2 x stop, gunde $ / 22 gunde hesabi 20 $ altina dusen pencere / 22 gunde islem acilan gun:

| | surum 69 | **surum 70 (bekle, en cok zarar %33)** | surum 70 + InpEnterNow |
|---|---|---|---|
| 2022-24 | +1.98 / %1.3 / 21.1 | **+1.95 / %0 / 21.1** | +1.64 / %0 / 21.6 |
| 2025 | +0.82 / %0 / 17.9 | **+1.71 / %0 / 20.4** | +1.17 / %0.6 / 20.7 |
| 2026 | +4.21 / %0 / 14.3 | **+4.17 / %0 / 20.0** | +3.26 / %0 / 20.0 |
| son 30 gun | +0.01 / %0 / 14 | **+2.26 / %0 / 21** | -0.94 / %0 / 22 |
| zor spread 2022-24 / 2025 / 2026 | +1.76 / +0.63 / +4.14 | **+1.73 / +1.49 / +3.99** | +1.44 / +0.92 / +3.03 |

En cok zarar %25 / %33 / %40 (her saat ayri tablo dosyada): kazanc yakin, %40'ta sifirlanan pencere %1-10, %25 ve %33'te %0; 2022-24'te %33 >= %25.
+200 $'lik gun yok.

`Experts/BTC_70_Altin_Her_Gun.mq5` — surum 69 paneli (baslik ALTIN HER GUN, rozet S70). `InpMaxMinLotRiskPct` yerine `InpMaxLossPct` 33 (aralik genisse
stop bu kadara kisalir), yeni `InpEnterNow` false (true: takildigi gun ve SIFIRLA sonrasi kirilim yoksa fiyat gun acilisinin ustu AL / alti SAT;
gece acik kalinca yeni gunde kirilim beklenir). Durum kartinda "0.01 lot: zarar en cok -66 $, hedef +132 $" gibi. Magic 20261700. Sadece demo.

## 71 - Altin 50 Islem (kullanici: "gunde en az 50 saglam islem kovalamali")

`Tools/research/altin_71_elli.py` (saati duzeltilmis veri, 1274 islem gunu; TR 10:00'da ya da kirilim aninda baslar, ayni anda tek islem,
islem kapaninca sonraki M1 mumunda yenisi; 0.01 lot; ayar yalniz 2022-24 ile secildi). Denenen yon: kirilim yonu / tersi / son 5 dk yonu /
son 5 dk'nin tersi; stop sabit 0.5-5 $ ya da dunku aralik / 10-30; hedef 0.5 / 1 / 2 x stop; gunluk zarar siniri yok / 20 / 30 / 66 $.

- Gunde 50+ islem acan 72 ayarin hepsi her donemde eksi. Islem basina ~-0.09 / -0.10 $ (0.20 $ spreadin yarisi): islem sayisi arttikca kayip
  ayni oranda artar (kirilim yonu, 2022-24: gunde 10 islem +0.31 $, 24 islem -1.42 $, 49 islem -4.32 $, 81 islem -7.77 $, 155 islem -15.81 $).
- Sabit $ stop 2025-26'da (fiyat 3000-3800) islem sayisini patlatir (stop 1.5 $: 2026'da gunde 300 islem, -96 $); stop dunku araliga gore olmali.
- Kirilim yonu tersinden iyi (aralik / 20, hedef 2x: -5.78 / -9.24 / -4.84 $, tersi -8.20 / -14.38 / -18.72 $): yon isliyor ama spreadi karsilamiyor.

Secilen ayar (kirilim yonu, stop = aralik / 20, hedef 2 x stop, 0.01 lot), gunluk zarar siniri 66 $ (200 $'in %33'u):

| | islem/gun | 50+ islemli gun | gunde $ (panel 0.20 $) | gunde $ (zor 0.37 $) | eksi gun | en kotu gun |
|---|---|---|---|---|---|---|
| 2022-24 | 74.0 | %59 | -5.78 | -13.31 | %67 | -52.7 $ |
| 2025 | 69.7 | %53 | -8.36 | -19.52 | %65 | -72.0 $ |
| 2026 | 55.6 | %45 | -3.19 | -13.80 | %56 | -78.7 $ |
| son 30 gun | 48.4 | %43 | -5.45 | -15.14 | %52 | -72.6 $ |

Sinir 20 $: islem 65 / 47 / 28 (2025-26'da cogu gun 50'ye varmadan durur), -5.05 / -6.12 / -6.89 $. Sinir yok: en kotu gun -150 / -262 $.
+200 $'lik gun yok. 22 islem gununde ortalama kayip ~70-185 $.

`Experts/BTC_71_Altin_Elli_Islem.mq5` — surum 70 paneli (baslik ALTIN 50 ISLEM, rozet S71, alt satirda bugunku islem sayisi). Girdiler `InpLot` 0.01,
`InpStopDiv` 20, `InpTPxStop` 2, `InpDailyLossPct` 33 (gun basi bakiyesine gore; bakiye dustukce sinir da kuculur), `InpMaxTradesDay` 400. Yon surum
66-70 kirilimi; kirilimdan sonra son giris NY 16:30'a (TR 00:30) kadar seri. Kapanis olayi gec gelirse ayni mumda yeniden girmez. SIFIRLA yalniz
karli / basabas gunde. Magic 20261710. Sunucu saati UTC olmali (Exness). Sadece demo.

## 72 - Altin Video Sepet (kullanici: video "boyle bot lazim bize, banko kazandiran")

Video (32 sn, TikTok, telefon MT5, XAUUSDm): bakiye 5.49 -> 8.25 -> 14.90 -> 32.17 -> 62.71 -> 161.18 -> 361.58 -> 684.72 $, telefon saati
5:04 -> 5:07 (kesilmis). Sepetler: 4 x 0.01 SAT, 8+ x 0.01 AL, 9+ x 0.02 SAT, 9+ x 0.03 AL, 9+ x 0.03 SAT, 9+ x 0.04 SAT, ~20-25 x 0.08 AL.
Toplam lot ~1 lot / 100-200 $ bakiye; her sepet bakiyenin %50-157'si kazaninca kapanir; stop gorunmuyor: 361.58 $'da AL sepeti -227.53 $'a
indi (ozsermaye 134 $), sonra +173.86 $ ile kapandi. 5.49 $'da 0.04 lot 1:2000 ile acilmaz (en cok 0.01): hesap sinirsiz kaldiracli.
Fiyat ~5083: duzeltilmis veride yalniz 26 Ocak - 13 Mart 2026 (altinin 5602 tepe yaptigi oynak donem).

`Tools/research/altin_72_video.py` (saati duzeltilmis veri, 1274 islem gunu; sepet tek pozisyon gibi: toplam lot = bakiye / X $, hedef +T x
bakiye, stop -S x bakiye, kapaninca sonraki mumda yenisi; yon kirilim / son mum / son 5 dk / son mumun tersi / rastgele; panel spread):

- Video: 5.49 $ ile baslayip 684.72 $'a varmak (gun icinde, sinirsiz kaldirac, stop yok) her yon ve lotta denemelerin %0-2'si; gerisinde
  hesap sifirlanir. Hedef %100'de sepet kazanma %40-53 (ikiye katla ya da sifirla yarisi, spread aleyhte): 7 kez ust uste ~%0.5.
- Gun testi (her gun TR 10:00'da 200 $, 1:2000, +200 $ ya da 20 $ altinda biter): 240 ayarin 7'si 2022-24'te arti, hicbiri her donemde arti.

| 1 lot / 200 $, hedef %100, stop yok | 2022-24 | 2025 | 2026 | son 30 gun | video donemi |
|---|---|---|---|---|---|
| kirilim yonu: gunde $ | -6.70 | -47.84 | -6.52 | +54.55 | -46.77 |
| +200 gun / 200 $ giden gun | %37 / %63 | %30 / %70 | %38 / %62 | %50 / %50 | %35 / %65 |
| rastgele yon: gunde $ | -26.62 | -35.29 | +16.43 | +72.73 | +47.35 |

Sepet hedefi kuculdukce (videodaki gibi kucuk karla cok sepet) daha kotu: hedef %10 gunde -80 $, 200 $ giden gun %72. Lot kuculdukce
(1 lot / 1000 $) 2022-25'te +7 $ ama 2026'da -44 $. Ayni is surum 67'de 1 lot tek emirle: toplam lot ayni oldukca 10 emir ya da 1 emir farksiz.

`Experts/BTC_72_Altin_Video_Sepet.mq5` — surum 71 paneli (baslik ALTIN VIDEO SEPET, rozet S72). Girdiler `InpOrders` 10, `InpUSDPerLot` 200
(en cok bos teminatin %90'i), `InpBasketTargetPct` 100, `InpBasketStopPct` 100, `InpDirMode` (kirilim / son mum / son 5 dk / son mumun tersi),
`InpDailyLossPct` 90, `InpDailyTarget` 200 (0 = videodaki gibi durmadan katlar). Her emre ayni hedef / stop fiyati; EA yedek olarak sepet
toplamini da izler; KAPAT tum sepeti kapatir. Magic 20261720. Sunucu saati UTC olmali (Exness). Sadece demo.

## 73 - Altin Video Birebir (kullanici: "kar edecek oyle aynisini yap botun")

Surum 72'nin videodan tek farki: videoda emirler sepete birer birer eklenir (ayni sepette 5083.574 / 5083.488 / 5083.181 / 5082.915 gibi
farkli fiyatlar). Surum 73 ilk emri acar, sonra InpAddEverySec 2 saniyede bir ayni yonde, ayni hedef / stop fiyatiyla InpOrders 10'a kadar
ekler (fiyat hedefe ya da stopa cok yaklasirsa ya da teminat yetmezse eklemeyi birakir). Toplam lot, hedef, stop, yon surum 72 ile ayni.

`Tools/research/altin_73_birebir.py` (1 dk veride emirler ayni anda sayilir; 1 lot / 200 $, hedef bakiyenin %100'u, stop yok, panel spread):

- Durmadan katlarsa (video gibi, gun hedefi yok), her gun TR 10:00'da 200 $: gunlerin %99.9-100'unde ayni gun bakiye sifirlanir
  (ortalama 1.9 sepette). Gun icinde bakiyenin bir an ulastigi en yuksek: 400+ $ %30-38, 800+ $ %14-17, 1600+ $ %5-9, 3200+ $ %2-4 -
  video boyle bir anda kesilmis olabilir. Yon fark etmiyor (kirilim, son mum, son 5 dk, ters, rastgele hepsi ayni).
- Gunler boyu katlama (para cekmeden, en cok 22 islem gunu): %96-99'u sifirlanir (ortanca 1. gun), 1 000 $'a bir an dokunan %7-13,
  10 000 $'a varan %0-1.2.
- +200'de durursa (varsayilan): surum 72'nin sonucu: +200 gun %37 / %30 / %38, 200 $ giden gun %63 / %70 / %62, gunde -6.70 / -47.84 / -6.52 $.

`Experts/BTC_73_Altin_Video_Birebir.mq5` — surum 72 paneli (baslik ALTIN VIDEO BIREBIR, rozet S73; durum kartinda "AL sepeti 4/10 emir").
Yeni girdi `InpAddEverySec` 2 (0 = hepsi ayni anda, surum 72 gibi). EA sepet toplamini da izler: toplam kar hedefe ulasinca hepsini kapatir.
Magic 20261730. Sunucu saati UTC olmali (Exness). Sadece demo.

## 74 - Altin Kazanan Sepet (kullanici: "kaybediyor, bu kazanani yap")

Video kuralinin (sepet bakiyeyi ikiye katla / sifirla, surum 72-73) testte arti ayari yok: 240 ayarin hicbiri her donemde arti degil,
durmadan katlayinca gunlerin %99.9-100'unde ayni gun sifirlanir. Testte arti kalan tek kural surum 70: gunun ilk Williams kirilimi yonunde
gunde tek islem, stop 0.5 x dunku aralik (0.01 lotta bakiyenin %33'unu asarsa kisalir), hedef 2 x stop, lot = bakiye x %25 / stop riski.
Surum 74 bu kurali videodaki gibi cok emirli sepetle acar; toplam lot ayni oldugu icin sonuc surum 70 ile ayni.

`Tools/research/altin_74_kazanan.py`: ayni kural para CEKMEDEN katlanirsa (bot surekli acik, kirilim aninda girer, panel spread):

| risk | 2022-24 (200 $ ->) | 2025 | 2026 | son 30 gun | video donemi (26 Ocak - 13 Mart 2026) |
|---|---|---|---|---|---|
| %5 | 457 $ | 16 $ | 1375 $ | 19 $ | 1207 $ |
| %25 | 17 $ | 17 $ | 102 $ | 19 $ | 3302 $ |

200 $ ile 0.01 lot bile cogu gun bakiyenin %10-33'u risk: kucuk bakiyede "risk %5" de fiilen 0.01 lot. Her ay basi 200 $ ile (risk %25):
ortanca ay sonu 174 / 183 / 174 $, 200 ustu biten ay %31 / %50 / %33. Surum 70 testi (gunde +1.7 / +4.2 $) 22 islem gunluk pencerelerde
200 $ ustunu her gun cekerek olculdu; bir yil boyunca katlayinca uzun kayip serileri (islem basina %25-33 risk) 200 $'i bitiriyor.
Ortalama arti ama tipik ay eksi: kazanc birkac iyi aydan geliyor. +200 $'lik gun yok.

`Experts/BTC_74_Altin_Kazanan_Sepet.mq5` — surum 73 paneli (baslik ALTIN KAZANAN SEPET, rozet S74). Girdiler `InpRiskPct` 25, `InpMaxLossPct` 33,
`InpWilStopX` 0.5, `InpTPxStop` 2, `InpOrders` 10 (toplam lot en cok bu kadar emre esit bolunur, 0.01'in altina inmez), `InpAddEverySec` 1.
Kirilimi bekler (InpLateEntry: kirilim olduysa takilinca hemen); gunde tek sepet, yeniden baslatinca da; SIFIRLA yalniz karli / basabas gunde.
Magic 20261740. Sunucu saati UTC olmali (Exness). Sadece demo.

## 75 - Altin Profesyonel (kullanici: "profesyonel calis biraz")

`Tools/research/altin_75_pro.py` -> `altin_75_pro.txt` (motor `altin_75_motor.py`; saati duzeltilmis veri, 2022-01 .. 2026-12-10).
Secim yalniz A = 2022-24 ile yapildi; B = 2025, C = 2026 ve D = son 30 gun secimde hic kullanilmadi. Sonuclar 0.01 lot (1 $ fiyat = 1 $), panel spread.

1. Temel kural (surum 70/74, gun acilisi +- 0.25 x dunku aralik, stop 0.5 x aralik, hedef 2 x stop): gunde +0.43 / -1.07 / +7.41 $, son 30 gun -3.23,
   2022-26 t 1.46 (t 2'nin altinda: kazanc sans eseri olabilir duzeyde kucuk).
2. Tarama: 9 600 kirilim ayarinin %48.1'i uc donemde de arti (kural yoksa beklenen ~%12.5): kirilim etkisi gercek ama kucuk.
   1 920 seans acilis araligi kirilimi (Asya, Tokyo, Londra, NY 08:20, NY 09:30) %13.4: sans duzeyi.
3. Walk-forward (her yil yalniz onceki yillara gore en iyi ayar): 2023-26 t 0.36-1.15, sabit surum 70 kurali t 1.48. Ayar avciligi ise yaramiyor.
4. 2022-24'teki ortalama etki (tek zirve degil): giris TR 10:00 veya sonrasi, stop 0.75-1.0 x aralik, hedef yok, K 0.25-0.4, filtre yok.
   2025 ve 2026 ayni yonu gosteriyor. Dar / genis gun, trend ve dunku yon filtreleri donemden doneme yer degistiriyor; basabas ve iz suren stop iyilestirmiyor.
5. Kelly orani %5-9. Surum 70/74'un %25-33 riski Kelly'nin 3-5 kati: islem basina log buyume -2.0 / -4.0 % (S74), yani kar cekilmezse kazanan kuralla bile bakiye erir.

| kural (0.01 lot) | 2022-24 $/gun | 2025 | 2026 | son 30 gun | 2022-26 t | arti ay | en kotu ay |
|---|---|---|---|---|---|---|---|
| S74 (gun basindan) | +0.43 | -1.07 | +7.41 | -3.23 | 1.46 | %58 | -339 $ |
| S75 (TR 10:00, K 0.3, stop 0.75, hedefsiz) | +0.64 | +2.32 | +6.56 | +7.46 | 2.33 | %57 | -139 $ |
| S75 zor spread (0.37 $) | +0.56 | +2.19 | +6.40 | +7.33 | 2.17 | | |

200 $ gunluk duzen (her gun 200 ustu cekilir, para eklenmez, 22 islem gunluk pencere, zarar siniri %33; risk belirtilmeyen satirlar %25):

| kural | 2022-24 $/gun | 2025 | 2026 | 50 $'a inen pencere (2022-24 / 2025 / 2026) |
|---|---|---|---|---|
| S74 gun basindan | +1.48 | -0.28 | +2.86 | %30 / %49 / %54 |
| S74 TR 10:00 takili | +0.48 | +3.12 | +2.68 | %29 / %30 / %55 |
| S75 (%25 risk) | +0.38 | +4.42 | +5.42 | %17 / %21 / %57 |
| S75 (EA'nin %5 riski) | +0.51 | +2.77 | +5.40 | %2 / %16 / %57 |

Not: surum 70 testindeki "%0 sifirlanma" bakiyenin 30 $ altina dusunce islem acilmamasindan geliyordu; burada bakiyenin bir ara 50 $'a
(200 $'in %75 kaybi) inmesi sayildi. +200 $'lik gun hicbirinde yok.

Cekmeden katlama, 1 Ocak'tan yil sonuna (S75, panel spread): 1 000 $ / %5 risk -> 916 / 616 / 1525 / 2994 / 2630 $ (2022..2026), hicbir yil %75 kayip yok,
ort. en buyuk dusus %48; %3 risk -> 1032 / 815 / 1299 / 2104 / 2531 $ (dusus %34). 200 $ ile her riskte 5 yilin 2'sinde 50 $'a iner (0.01 lot zorunlu).
Gunde ortalama 200 $ icin 2025 gibi bir yilda ~0.86 lot (%5 riskle ~64 000 $), 2026 gibi bir yilda ~0.30 lot (~43 000 $) gerekir.

`Experts/BTC_75_Altin_Profesyonel.mq5` — surum 74 paneli (baslik ALTIN PROFESYONEL, rozet S75). Girdiler `InpWilK` 0.30, `InpWilStopX` 0.75,
`InpTPxStop` 0 (hedef yok, NY 16:55 = TR 00:55 kapanir), `InpStartNY` 120 (NY 02:00 = TR 10:00 kis / 09:00 yaz; once giris yok),
`InpRiskPct` 5, `InpMaxLossPct` 33, `InpOrders` 10, `InpAddEverySec` 1. TR 10:00'dan sonra fiyat AL seviyesinin ustundeyse AL, SAT seviyesinin
altindaysa SAT, arada ise bekler; gunde tek sepet; SIFIRLA yalniz karli / basabas gunde. Magic 20261750. Sunucu saati UTC olmali (Exness). Sadece demo.

## 76 - Altin Kar Sonrasi (kullanici: "4 dk beklesin kar sonrasi adam akilli isleme girsin")

Surum 75'te hedef yok (islem TR 00:55'e kadar acik), kar sonrasi yeniden giris icin hedef gerekir. `Tools/research/altin_76_kar_sonrasi.py`
(saati duzeltilmis veri, secim yalniz 2022-24): hedef m x stop (0.5-3), hedef gelince W dk (0 / 1 / 4 / 10 / 30) bekle, sonra yeniden gir:
ayni seviye (ayni yonde, kirilim hala gecerliyse), her iki seviye, ya da kosulsuz ayni yon; stopla kapaninca o gun yeni islem yok; gunde en cok N islem.

| ayar (bekleme 4 dk, 0.01 lot) | 2022-24 $/gun | 2025 | 2026 | son 30 gun | gunde islem |
|---|---|---|---|---|---|
| Surum 75 (hedef yok, 1 islem) | +0.64 | +2.32 | +6.56 | +7.46 | 0.93 |
| hedef 1.5, ayni seviye, en cok 5 (secilen) | +0.73 | +1.82 | +6.00 | +7.16 | 1.03 |
| hedef 1.0, ayni seviye, en cok 10 | +0.60 | +1.98 | +7.05 | +8.11 | 1.17 |
| hedef 0.5, ayni seviye, en cok 50 | +0.40 | +1.17 | +5.40 | +7.64 | 1.68 |

Hedef 1.5 x stop (~1.1 x dunku aralik) gunlerin ancak ~%11'inde gelir: yeniden giris seyrek. Kucuk hedef daha cok islem ama daha az kar.
Yeniden giris kurallari ve gunluk sinir (3-50) arasinda 2022-24 farki 0.01 $'dan az; en temkinli kural (ayni seviye) secildi. Bekleme suresinin etkisi kucuk.
200 $ gunluk duzen (22 islem gunu, 0.01 lot): secilen +0.59 / +2.28 / +4.60 $/gun, son 30 gun +6.83 (surum 75 +0.51 / +2.78 / +5.39 / +6.36);
bakiyenin bir ara 50 $'a indigi pencere %1.5 / %16 / %50 (surum 75 %1.6 / %16 / %57). En kotu gun -66 $, +200 $'lik gun yok.

`Experts/BTC_76_Altin_Kar_Sonrasi.mq5` — surum 75 paneli (baslik ALTIN KAR SONRASI, rozet S76). Yeni girdiler `InpReentryWaitMin` 4,
`InpMaxBaskets` 5; `InpTPxStop` 1.5 (0 = surum 75 gibi hedefsiz). Kar sonrasi panelde "Kar alindi: N dk bekliyor", sonra "Yeniden giris:
AL seviyesi bekleniyor"; ust satirda bugunku sepet ve emir sayisi. Sepet sayimi gecmisten yapilir (yeniden baslatinca da). Magic 20261760.
Sunucu saati UTC olmali (Exness). Sadece demo.

## 77 - Altin Gunluk 1000 (kullanici: "gunluk bu kadar hizli bir bota en az 1000 dolar kazanmali")

200 $ hesapla gunde +1000 $ bakiyenin 5 kati demek. Bunun tek yolu buyuk lot ve stopun bakiyenin tamami olmasi: her gun bir piyango bileti.
`Tools/research/altin_77_gunluk_1000.py` (saati duzeltilmis veri, 2022-26, 1274 gun): her gun 200 $ ile tek islem, stop -190 $ (10 $ pay),
hedef +1000 $; +1000 gelirse cekilir, 200 giderse ertesi gun yeniden 200. Giris surum 75 kirilimi (TR 10:00 sonrasi). Lot 1:2000 teminatla sinirli.
Iki dakika ici yol (motor yolu ve stop-once kotu yol) neredeyse ayni sonucu verdi.

| lot (panel spread) | +1000 gunu | 200 $ kaybi | 2022-24 $/gun | 2025 | 2026 | 2022-26 |
|---|---|---|---|---|---|---|
| sabit 0.05 | %0.4 | %10 | +2.9 | +12.3 | +41.6 | +12.2 |
| sabit 0.10 (ortalamasi en iyi) | %1.1 | %30 | +5.3 | +11.3 | +12.8 | +8.0 |
| sabit 0.30 | %6.7 | %65 | +2.4 | +26.9 | -34.3 | +0.3 |
| sabit 1.00 | %13.8 | %78 | -19.7 | +23.0 | +7.0 | -6.0 |
| hedef = 0.25 x aralik (secilen, +1000 en sik) | %14.2 | %79 | -11.5 | +9.2 | -4.2 | -5.9 |
| hedef = 0.5 x aralik | %12.7 | %76 | -12.4 | +19.7 | +10.0 | -1.7 |
| hedef = 1.0 x aralik | %6.9 | %63 | +1.7 | +23.5 | +10.1 | +7.7 |

+1000 ne kadar sik gelirse 200 $ o kadar sik gidiyor. Rastgele yuruyuste hedefin stoptan once gelme olasiligi 190 / 1190 = %16, ortalama ~0 eksi spread;
sonuclar buna cok yakin. Ters yon ya da rastgele yonle fark sans duzeyinde. Secilen ayarla hedefe medyan 66 dk, stopa 9 dk. 22 islem gunluk aylarda net
medyan -286 $ (kotu %10 -2610, iyi %10 +2150), yeniden yatirilan 200'ler medyan 3400 $, aylarin %59'u eksi, +1000 gunu medyan 3.
Gunde ORTALAMA 1000 $ icin (surum 75 kirilimi, 0.01 lotta gunde $ ile): 2026 gibi yilda 1.5 lot (tek zararli islem ~10 800 $, %5 riskle ~217 000 $),
2025 gibi yilda 4.3 lot (~318 000 $). Strategy Tester 1:200'de en buyuk lot ~0.1: hedef 1000 $ icin 100 $ fiyat hareketi gerekir.

`Experts/BTC_77_Altin_Gunluk_1000.mq5` — surum 76 tabanli (baslik ALTIN GUNLUK 1000, rozet S77). Yeni girdiler `InpDayTargetUSD` 1000,
`InpDayRiskUSD` 190 (bakiyeden fazlaysa bakiye - 10), `InpTargetXRange` 0.25, `InpFixedLot` 0 (0.10 = ortalamasi en iyi); `InpMaxBaskets` 1,
emirler ayni anda (`InpAddEverySec` 0). Bekleme satirinda lot, hedef ve stop ($ ve fiyat mesafesi). Zararli gunden sonra SIFIRLA calismaz: gunde tek bilet.
Magic 20261770. Sunucu saati UTC olmali (Exness). Sadece demo; gercek parayla kumar.

Kahin testi (kullanici: "200 $ ile 1 saatte 1000'e ulasiyorlar, yonu iyi olan bot gunde 5000 bile yapar"). `Tools/research/altin_77_kahin.py`:
200 $, stop -190 $ (bakiyenin tamami), 1:2000'de en buyuk lot (~1 lot), gunde tek islem, 2022-26. Yonu kusursuz bilen hayali botlar:

| yon | +1000 gunu | 200 $ kaybi | gunde $ | +5000 gunu |
|---|---|---|---|---|
| rastgele | %13.8 | %79 | -12 | %1.4 |
| kirilim (surum 77) | %14.9 | %78 | +1 | %1.8 |
| gun sonu fiyatini bilir (%100 dogru gun yonu) | %19.7 | %73 | +58 | %2.9 |
| 1 saat sonraki fiyati bilir | %27.6 | %66 | +153 | %3.2 |
| hangi yonun hedefe once varacagini bilir (ust sinir) | %29.7 | %63 | +178 | %3.2 |

Gun yonu dogru olsa bile gunlerin %82'sinde fiyat once en az 1.9 $ aleyhte gidiyor: 1 lotta bu 190 $, yani bakiyenin tamami. Hesabi bitiren yon degil,
200 $'a gore lotun buyuklugu. Rastgele yonle de gunlerin ~%10'unda +1000 bir saat icinde geliyor (videolardaki ekran goruntuleri bunlar; kaybeden
%79 gorunmuyor). Kirilim yonunun dogrulugu: 1 saat sonra %48.7, gun sonunda %51.3 (2022-26).

## 78 - Altin 1 Saat (kullanici: "200 dolar kasayla adamlar 1 saat demeden 1000 dolara ulasiyor ... ver es")

`Tools/research/altin_78_bir_saat.py` (saati duzeltilmis veri, 2022-26, her gun TR 10:00 - 22:00 her saat basi eklenme): eklenince hemen giris,
1:2000'de en buyuk lot (~1 lot), hedef +1000 $, stop -190 $; 1 saat siniri ya da TR 00:55'e kadar. Yon kurallari giris aninda bilinen bilgiyle.
Secim: kullanici 1 saat istedi, 1 saat sinirlilar arasinda yalniz 2022-24 deneme basina $ ile.

| yon (1 saat siniri) | 2022-24 $ | 2025 | 2026 | son 30 gun | 2022-26 | +1000 | 200 $ kaybi |
|---|---|---|---|---|---|---|---|
| fiyat gun acilisinin ustu AL / alti SAT (secilen) | -12.2 | -9.3 | -13.9 | +6.9 | -12.0 | %8.7 | %76 |
| son 60 dk yonu | -13.6 | -12.3 | -30.2 | -23.5 | -16.6 | %8.4 | %77 |
| son 60 dk tersi | -15.9 | -6.1 | -8.2 | +44.4 | -12.5 | %8.4 | %76 |
| son 15 dk yonu | -14.0 | -18.3 | -29.8 | -31.0 | -17.9 | %8.4 | %77 |
| son 15 dk tersi | -15.5 | -0.1 | -8.6 | +51.9 | -11.2 | %8.4 | %76 |
| rastgele | -18.8 | +0.6 | -24.9 | +6.3 | -16.2 | %8.4 | %77 |

Hepsi eksi ve rastgeleyle ayni bantta. 1 saat siniri +1000'i %14'ten %8.7'ye indirir, 200 $ kaybini %84'ten %76'ya; 1 saat dolunca kapananlar
(%15) ortalama +303 $. Zor spread -28.1 $. Her gun TR 10:00'da eklenip 22 gun: net medyan -514 $, yeniden yatirilan 200'ler medyan 3400 $, aylarin %62'si eksi.

`Experts/BTC_78_Altin_1_Saat.mq5` — surum 77 tabanli (baslik ALTIN 1 SAAT 1000, rozet S78). `InpWilK` 0 (AL ve SAT seviyesi = gun acilisi, kirilim
beklemez), `InpFixedLot` 0 = en buyuk lot (bos teminatin %90'i), yeni `InpMaxHoldMin` 60, en gec giris TR 22:00 (`InpWilLastEntryNY` 840).
Acik sepette panel "sure N dk kaldi" gosterir. Magic 20261780. Sunucu saati UTC olmali (Exness). Sadece demo; gercek parayla kumar.
