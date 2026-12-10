//+------------------------------------------------------------------+
//|                                     BTC_Breakout_Scalper_EA.mq5  |
//|        Tick-tabanli mikro kirilim scalper'i (cok islemli)        |
//+------------------------------------------------------------------+
//
// REFERANS VIDEODAN CIKARILANLAR (64 sn, MT5 mobil, BTCUSD.m)
// ----------------------------------------------------------
//   - Sembol BTCUSD, her islem 0.10 lot, sadece BUY.
//   - Ayni anda 3-6 pozisyon acik; girisler birbirinden ~2-5 $ arali
//     ve fiyat yukari kirdikca yenileri aciliyor (piramit gibi).
//   - Her pozisyon sabit TP ile kapaniyor: +3.10 .. +3.80 $
//     (0.10 lot BTC'de 1 $ fiyat = 0.10 $ kar -> TP ~ 31-38 $ fiyat).
//   - Yaklasik her 4-5 saniyede bir yeni islem (ticket 1000891 -> 1000972
//     iki dakikada).
//   - Ekrandaki durum yazisi: "Scanning... / Checking for breakouts... /
//     Found entry... / Running..." -> bu EA ayni durumlari grafikte
//     Comment() ile gosterir.
//   - Marjin hesabindan videodaki hesap ~1:500 kaldiracli; bu EA 1:2000
//     icin de calisir (kaldirac broker'da hesap acarken secilir, EA
//     kaldiraci DEGISTIREMEZ - sadece okur ve gosterir).
//
// STRATEJI
// --------
//   1) Son InpLookbackSec saniyenin tick'lerinden en yuksek/en dusuk
//      bid tutulur.
//   2) Bid, bu pencerenin tepesini InpBreakoutPrice kadar asarsa BUY
//      kirilimi; dibini asagi kirarsa SELL kirilimi.
//   3) Trend filtresi: InpTrendTF uzerindeki EMA - fiyat EMA'nin
//      ustunde ve EMA yukseliyorsa sadece BUY, tersi ise sadece SELL.
//      (InpDirection = BuyOnly ile videodaki gibi sadece alis.)
//   4) Yeni islem icin: acik pozisyon sayisi < InpMaxPositions,
//      mevcut herhangi bir girise uzaklik >= InpMinGapPrice, son
//      islemden beri >= InpCooldownSec, spread <= InpMaxSpreadPrice,
//      ve islemden sonra marjin seviyesi >= InpMinMarginLevel.
//   5) Her pozisyonun kendi sabit TP'si (InpTPPrice) ve guvenlik SL'si
//      (InpSLPrice) vardir. Martingale YOK, kayiptan sonra lot artirma YOK.
//   6) Sepet guvenligi: tum pozisyonlarin toplam floating zarari
//      bakiyenin InpBasketMaxLossPct %'sine ulasirsa hepsi kapanir.
//      Gunluk hedef / gunluk zarar limiti istege bagli.
//
// ONEMLI UYARI
// ------------
// 1:2000 kaldirac marjini kucultur, RISKI DEGIL. 50 $ hesapta 0.10 lot
// BTC ile 6 pozisyon acikken BTC'nin 80 $ dusmesi (dakikalar icinde
// olagan) hesabin ~%100'unu siler. Videodaki gibi surekli kazanma,
// fiyatin 2 dakika boyunca tek yonde yukselmesinden kaynaklanir.
// Once DEMO'da ve Strategy Tester'da "Every tick based on real ticks"
// ile deneyin.
//+------------------------------------------------------------------+
#property copyright "Educational BTC Breakout Scalper EA"
#property version   "1.00"
#property strict

#include <Trade\Trade.mqh>

enum ENUM_DIR_MODE
{
   DIR_AUTO     = 0, // Auto: EMA trendi yonunde (alis veya satis)
   DIR_BUY_ONLY = 1, // Sadece BUY (videodaki gibi)
   DIR_SELL_ONLY= 2  // Sadece SELL
};

enum ENUM_LOT_MODE
{
   LOT_FIXED    = 0, // Sabit lot (InpFixedLot)
   LOT_PER_100  = 1  // Bakiye orantili: her 100 $ icin InpLotPer100 lot
};

//--- Genel
input group "=== Genel ==="
input ulong           InpMagic            = 20261210;     // Magic number
input string          InpComment          = "BTC-BRK";    // Emir yorumu
input ENUM_DIR_MODE   InpDirection        = DIR_AUTO;     // Islem yonu

//--- Lot
input group "=== Lot ==="
input ENUM_LOT_MODE   InpLotMode          = LOT_FIXED;    // Lot modu
input double          InpFixedLot         = 0.10;         // Sabit lot (video: 0.10)
input double          InpLotPer100        = 0.02;         // Her 100 $ bakiye icin lot
input double          InpMaxLot           = 1.00;         // Islem basina maksimum lot

//--- Giris (kirilim)
input group "=== Giris ==="
input int             InpLookbackSec      = 20;           // Kirilim penceresi (saniye)
input double          InpBreakoutPrice    = 1.0;          // Pencere tepesini/dibini asma miktari ($ fiyat)
input double          InpMinRangePrice    = 5.0;          // Pencerede min. fiyat araligi (olu piyasada islem yok)
input int             InpMaxPositions     = 6;            // Ayni anda maksimum pozisyon
input double          InpMinGapPrice      = 2.0;          // Mevcut girislere min. uzaklik ($ fiyat)
input int             InpCooldownSec      = 3;            // Iki islem arasi min. saniye
input double          InpMaxSpreadPrice   = 25.0;         // Maksimum spread ($ fiyat)

//--- Trend filtresi
input group "=== Trend filtresi ==="
input bool            InpUseTrend         = true;         // EMA trend filtresi kullan
input ENUM_TIMEFRAMES InpTrendTF          = PERIOD_M1;    // Trend zaman dilimi
input int             InpEMAPeriod        = 50;           // EMA periyodu

//--- Cikis
input group "=== Cikis ==="
input double          InpTPPrice          = 35.0;         // Take profit ($ fiyat; 0.10 lotta ~3.5 $)
input double          InpSLPrice          = 60.0;         // Stop loss ($ fiyat; 0 = yok - ONERILMEZ)
input double          InpBEStartPrice     = 0.0;          // Basabas tetik ($ fiyat kar; 0 = kapali)
input double          InpBELockPrice      = 3.0;          // Basabasta kilitlenecek kar ($ fiyat)

//--- Risk
input group "=== Risk ==="
input double          InpMinMarginLevel   = 300.0;        // Islem sonrasi min. marjin seviyesi %
input double          InpBasketMaxLossPct = 30.0;         // Sepet floating zarari bakiyenin %'si -> hepsini kapat (0 = kapali)
input int             InpLossPauseSec     = 60;           // Sepet stopundan / SL'den sonra bekleme (sn)
input double          InpDailyTargetUSD   = 0.0;          // Gunluk kar hedefi $ (0 = kapali)
input double          InpDailyMaxLossUSD  = 0.0;          // Gunluk max zarar $ (0 = kapali)
input int             InpMinLeverage      = 0;            // Hesap kaldiraci bundan dusukse islem acma (0 = kontrol yok)

//--- Global
CTrade   trade;
int      g_emaHandle = INVALID_HANDLE;
long     g_tickTime[];   // ms
double   g_tickBid[];
datetime g_lastOpen   = 0;
datetime g_pauseUntil = 0;
string   g_status     = "Starting...";

//+------------------------------------------------------------------+
int OnInit()
{
   if((ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Alert("BTC_Breakout_Scalper: HEDGING hesap gerekli (ayni sembolde birden fazla pozisyon).");
      return INIT_FAILED;
   }
   if(InpTPPrice <= 0 || InpMaxPositions < 1 || InpLookbackSec < 2)
   {
      Alert("BTC_Breakout_Scalper: gecersiz girdi (TP>0, MaxPositions>=1, LookbackSec>=2).");
      return INIT_PARAMETERS_INCORRECT;
   }

   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(200);
   trade.SetTypeFillingBySymbol(_Symbol);
   trade.SetAsyncMode(false);

   if(InpUseTrend)
   {
      g_emaHandle = iMA(_Symbol, InpTrendTF, InpEMAPeriod, 0, MODE_EMA, PRICE_CLOSE);
      if(g_emaHandle == INVALID_HANDLE)
      {
         Alert("BTC_Breakout_Scalper: EMA olusturulamadi.");
         return INIT_FAILED;
      }
   }

   ArrayResize(g_tickTime, 0, 4096);
   ArrayResize(g_tickBid,  0, 4096);

   // Restart sonrasi cooldown icin: en yeni acik pozisyonun zamani
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      datetime ot = (datetime)PositionGetInteger(POSITION_TIME);
      if(ot > g_lastOpen) g_lastOpen = ot;
   }

   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_emaHandle != INVALID_HANDLE) IndicatorRelease(g_emaHandle);
   Comment("");
}

//+------------------------------------------------------------------+
void OnTimer() { ShowStatus(); }

//+------------------------------------------------------------------+
//| Pozisyon bu EA'ya ve bu sembole mi ait? (PositionGetTicket sonrasi)|
//+------------------------------------------------------------------+
bool IsOurs()
{
   return (PositionGetInteger(POSITION_MAGIC) == (long)InpMagic &&
           PositionGetString(POSITION_SYMBOL) == _Symbol);
}

//+------------------------------------------------------------------+
void OnTick()
{
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick)) return;

   // 1) Tick penceresine ekle, eskileri at
   long nowMs = (long)tick.time_msc;
   if(nowMs <= 0) nowMs = (long)tick.time * 1000;
   int n = ArraySize(g_tickTime);
   ArrayResize(g_tickTime, n + 1, 4096);
   ArrayResize(g_tickBid,  n + 1, 4096);
   g_tickTime[n] = nowMs;
   g_tickBid[n]  = tick.bid;

   long cutoff = nowMs - (long)InpLookbackSec * 1000;
   int drop = 0;
   while(drop < ArraySize(g_tickTime) - 1 && g_tickTime[drop] < cutoff) drop++;
   if(drop > 0)
   {
      ArrayRemove(g_tickTime, 0, drop);
      ArrayRemove(g_tickBid,  0, drop);
   }

   // 2) Acik pozisyonlari yonet (basabas + sepet stopu)
   ManagePositions(tick);

   // 3) Yeni giris
   TryEntry(tick);
}

//+------------------------------------------------------------------+
void ManagePositions(const MqlTick &tick)
{
   double floating = 0.0;
   int    count    = 0;
   double point    = SymbolInfoDouble(_Symbol, SYMBOL_POINT);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);

      if(InpBEStartPrice > 0)
      {
         long   type  = PositionGetInteger(POSITION_TYPE);
         double open  = PositionGetDouble(POSITION_PRICE_OPEN);
         double sl    = PositionGetDouble(POSITION_SL);
         double tp    = PositionGetDouble(POSITION_TP);
         if(type == POSITION_TYPE_BUY && tick.bid - open >= InpBEStartPrice)
         {
            double newSL = NormalizePrice(open + InpBELockPrice);
            if(newSL < tick.bid - StopsDistance() && (sl == 0 || newSL > sl + point))
               trade.PositionModify(t, newSL, tp);
         }
         else if(type == POSITION_TYPE_SELL && open - tick.ask >= InpBEStartPrice)
         {
            double newSL = NormalizePrice(open - InpBELockPrice);
            if(newSL > tick.ask + StopsDistance() && (sl == 0 || newSL < sl - point))
               trade.PositionModify(t, newSL, tp);
         }
      }
   }

   if(count > 0 && InpBasketMaxLossPct > 0)
   {
      double limit = AccountInfoDouble(ACCOUNT_BALANCE) * InpBasketMaxLossPct / 100.0;
      if(floating <= -limit)
      {
         Print("Sepet stopu: floating ", DoubleToString(floating, 2), " <= -", DoubleToString(limit, 2), " -> hepsi kapatiliyor");
         CloseAll();
         g_pauseUntil = TimeCurrent() + InpLossPauseSec;
      }
   }
}

//+------------------------------------------------------------------+
void TryEntry(const MqlTick &tick)
{
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { g_status = "AutoTrading kapali"; return; }

   if(TimeCurrent() < g_pauseUntil) { g_status = "Paused (loss cooldown)..."; return; }

   if(InpMinLeverage > 0 && AccountInfoInteger(ACCOUNT_LEVERAGE) < InpMinLeverage)
   { g_status = "Kaldirac dusuk"; return; }

   if(!DailyLimitsOk()) return;

   int n = ArraySize(g_tickBid);
   if(n < 5) { g_status = "Scanning..."; return; }

   double spread = tick.ask - tick.bid;
   if(spread > InpMaxSpreadPrice) { g_status = "Scanning... (spread yuksek)"; return; }

   // Pencerenin (son tick haric) tepe ve dibi
   double hi = -DBL_MAX, lo = DBL_MAX;
   for(int i = 0; i < n - 1; i++)
   {
      if(g_tickBid[i] > hi) hi = g_tickBid[i];
      if(g_tickBid[i] < lo) lo = g_tickBid[i];
   }
   if(hi - lo < InpMinRangePrice) { g_status = "Scanning..."; return; }

   g_status = "Checking for breakouts...";

   bool brkUp   = tick.bid > hi + InpBreakoutPrice;
   bool brkDown = tick.bid < lo - InpBreakoutPrice;
   if(!brkUp && !brkDown) return;

   // Yon izinleri
   bool allowBuy  = (InpDirection != DIR_SELL_ONLY);
   bool allowSell = (InpDirection != DIR_BUY_ONLY);
   if(InpUseTrend)
   {
      int trend = TrendDir(tick.bid);
      if(trend <= 0) allowBuy  = false;
      if(trend >= 0) allowSell = false;
   }

   ENUM_ORDER_TYPE type = ORDER_TYPE_BUY;
   if(brkUp && allowBuy)         type = ORDER_TYPE_BUY;
   else if(brkDown && allowSell) type = ORDER_TYPE_SELL;
   else return;

   // Pozisyon sayisi / araliklar / cooldown
   int    count = 0;
   double price = (type == ORDER_TYPE_BUY) ? tick.ask : tick.bid;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      if(MathAbs(PositionGetDouble(POSITION_PRICE_OPEN) - price) < InpMinGapPrice)
      { g_status = "Running..."; return; }
   }
   if(count >= InpMaxPositions) { g_status = "Running..."; return; }
   if(TimeCurrent() - g_lastOpen < InpCooldownSec) { g_status = "Running..."; return; }

   // Lot ve marjin kontrolu
   double lot = CalcLot();
   if(lot <= 0) return;

   double needMargin = 0.0;
   if(!OrderCalcMargin(type, _Symbol, lot, price, needMargin)) return;
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double usedAfter = AccountInfoDouble(ACCOUNT_MARGIN) + needMargin;
   if(needMargin > AccountInfoDouble(ACCOUNT_MARGIN_FREE)) { g_status = "Yetersiz marjin"; return; }
   if(usedAfter > 0 && equity / usedAfter * 100.0 < InpMinMarginLevel) { g_status = "Marjin seviyesi limiti"; return; }

   // SL / TP
   double minDist = StopsDistance();
   double tpDist  = MathMax(InpTPPrice, minDist);
   double slDist  = (InpSLPrice > 0) ? MathMax(InpSLPrice, minDist) : 0.0;
   double sl = 0, tp = 0;
   if(type == ORDER_TYPE_BUY)
   {
      tp = NormalizePrice(price + tpDist);
      if(slDist > 0) sl = NormalizePrice(price - slDist);
   }
   else
   {
      tp = NormalizePrice(price - tpDist);
      if(slDist > 0) sl = NormalizePrice(price + slDist);
   }

   g_status = "Found entry...";
   bool ok = (type == ORDER_TYPE_BUY) ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                                      : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   if(ok && (trade.ResultRetcode() == TRADE_RETCODE_DONE || trade.ResultRetcode() == TRADE_RETCODE_PLACED))
   {
      g_lastOpen = TimeCurrent();
      g_status = "Running...";
   }
   else
      Print("Emir hatasi: ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
}

//+------------------------------------------------------------------+
//| +1 = yukari trend, -1 = asagi trend, 0 = belirsiz                  |
//+------------------------------------------------------------------+
int TrendDir(double bid)
{
   if(g_emaHandle == INVALID_HANDLE) return 0;
   double ema[];
   ArraySetAsSeries(ema, true);
   if(CopyBuffer(g_emaHandle, 0, 0, 3, ema) < 3) return 0;
   if(bid > ema[0] && ema[0] > ema[2]) return  1;
   if(bid < ema[0] && ema[0] < ema[2]) return -1;
   return 0;
}

//+------------------------------------------------------------------+
double CalcLot()
{
   double lot = InpFixedLot;
   if(InpLotMode == LOT_PER_100)
      lot = AccountInfoDouble(ACCOUNT_BALANCE) / 100.0 * InpLotPer100;
   lot = MathMin(lot, InpMaxLot);

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0) step = 0.01;
   lot = MathFloor(lot / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   if(lot > vmax) lot = vmax;
   return NormalizeDouble(lot, 8);
}

//+------------------------------------------------------------------+
double StopsDistance()
{
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   long   lvl   = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   return (lvl + 2) * point;
}

double NormalizePrice(double p)
{
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(ts > 0) p = MathRound(p / ts) * ts;
   return NormalizeDouble(p, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS));
}

//+------------------------------------------------------------------+
void CloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      trade.PositionClose(t);
   }
}

//+------------------------------------------------------------------+
//| Bugunku kapanmis islemlerin net kari (gecmisten canli okunur)      |
//+------------------------------------------------------------------+
double TodayClosedPL()
{
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   dt.hour = 0; dt.min = 0; dt.sec = 0;
   datetime dayStart = StructToTime(dt);
   if(!HistorySelect(dayStart, TimeCurrent() + 60)) return 0.0;

   double pl = 0.0;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
      pl += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
          + HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
   return pl;
}

bool DailyLimitsOk()
{
   if(InpDailyTargetUSD <= 0 && InpDailyMaxLossUSD <= 0) return true;
   double pl = TodayClosedPL();
   if(InpDailyTargetUSD > 0 && pl >= InpDailyTargetUSD)  { g_status = "Gunluk hedef tamam"; return false; }
   if(InpDailyMaxLossUSD > 0 && pl <= -InpDailyMaxLossUSD) { g_status = "Gunluk zarar limiti"; return false; }
   return true;
}

//+------------------------------------------------------------------+
//| SL ile kapanan islemden sonra bekleme                              |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_REASON) == DEAL_REASON_SL &&
      HistoryDealGetDouble(trans.deal, DEAL_PROFIT) < 0)
      g_pauseUntil = TimeCurrent() + InpLossPauseSec;
}

//+------------------------------------------------------------------+
void ShowStatus()
{
   int    count = 0;
   double floating = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   Comment(StringFormat(
      "BTC Breakout Scalper\n"
      "Bot: %s\n"
      "Leverage: 1:%d\n"
      "Balance: %.2f   Equity: %.2f   Free margin: %.2f\n"
      "Positions: %d / %d   Floating: %.2f\n"
      "Today closed P/L: %.2f",
      g_status,
      (int)AccountInfoInteger(ACCOUNT_LEVERAGE),
      AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY),
      AccountInfoDouble(ACCOUNT_MARGIN_FREE),
      count, InpMaxPositions, floating,
      TodayClosedPL()));
}
//+------------------------------------------------------------------+
