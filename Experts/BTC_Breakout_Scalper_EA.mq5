//+------------------------------------------------------------------+
//|                                     BTC_Breakout_Scalper_EA.mq5  |
//|        Tick-tabanli mikro kirilim scalper'i (cok islemli)  v1.10 |
//+------------------------------------------------------------------+
//
// v1.10 - HATA DUZELTMELERI
// -------------------------
//   - Yardimci fonksiyonlar kullanildiklari yerden ONCE tanimlandi,
//     eski derleyici surumlerinde bile sorunsuz derlenir.
//   - "input group", "#property strict" ve ArrayRemove kaldirildi
//     (eski MT5 build'lerinde derleme hatasi veriyordu); tick penceresi
//     sabit boyutlu dairesel tampona alindi.
//   - Mesafeler otomatik olceklenir (InpAutoScale): girdiler BTC ~60.000 $
//     icin $ fiyat cinsinden; baska sembolde/fiyatta orantili kuculur ya
//     da buyur. Eskiden EURUSD/XAUUSD grafiginde SL negatif fiyata
//     dusup her tick'te "invalid stops" hatasi uretiyordu.
//   - Netting hesapta artik baslatmayi REDDETMEZ; tek pozisyonla calisir.
//   - Doldurma modu (FOK/IOC/RETURN) sembolden elle okunur
//     ("unsupported filling mode" hatasi icin).
//   - Emir oncesi SL/TP; bid/ask + broker stops level'e gore kontrol
//     edilir, gecersizse emir gonderilmez ("invalid stops" icin).
//   - Lot; min/max/step ve serbest marjine gore ayarlanir
//     ("invalid volume" / "not enough money" icin).
//   - Emir hatasindan sonra 10 sn beklenir, gunluk dosya hata ile dolmaz.
//   - Sembol islem modu (kapali / sadece kapat / sadece alis) kontrol edilir.
//
// STRATEJI (videodan)
// -------------------
//   Son InpLookbackSec saniyenin tepesi InpBreakoutPrice kadar kirilinca
//   BUY (dibi kirilinca SELL). EMA trend filtresi. Ayni anda en fazla
//   InpMaxPositions pozisyon, girisler arasi InpMinGapPrice, islemler
//   arasi InpCooldownSec. Her pozisyon sabit TP + guvenlik SL.
//   Martingale YOK.
//
// UYARI: 30 gunluk gercek BTC verisiyle yapilan simulasyonda bu strateji
// tum ayarlarda zarar etti (README'ye bakin). Sadece DEMO'da kullanin.
//+------------------------------------------------------------------+
#property copyright "Educational BTC Breakout Scalper EA"
#property version   "1.10"

#include <Trade\Trade.mqh>

enum ENUM_BRK_DIR
{
   BRK_DIR_AUTO = 0, // Auto: EMA trendi yonunde
   BRK_DIR_BUY  = 1, // Sadece BUY (videodaki gibi)
   BRK_DIR_SELL = 2  // Sadece SELL
};

enum ENUM_BRK_LOT
{
   BRK_LOT_FIXED   = 0, // Sabit lot
   BRK_LOT_PER_100 = 1  // Her 100 $ bakiye icin InpLotPer100
};

//--- Genel
input ulong           InpMagic            = 20261210;     // Magic number
input string          InpComment          = "BTC-BRK";    // Emir yorumu
input ENUM_BRK_DIR    InpDirection        = BRK_DIR_AUTO; // Islem yonu
//--- Lot
input ENUM_BRK_LOT    InpLotMode          = BRK_LOT_FIXED;// Lot modu
input double          InpFixedLot         = 0.10;         // Sabit lot (video: 0.10)
input double          InpLotPer100        = 0.02;         // Her 100 $ bakiye icin lot
input double          InpMaxLot           = 1.00;         // Islem basina maksimum lot
//--- Mesafeler ($ fiyat, BTC ~60.000 $ icin)
input bool            InpAutoScale        = true;         // Mesafeleri fiyata gore olcekle
input double          InpRefPrice         = 60000.0;      // Mesafelerin yazildigi referans fiyat
input int             InpLookbackSec      = 20;           // Kirilim penceresi (saniye)
input double          InpBreakoutPrice    = 1.0;          // Pencere tepesini/dibini asma miktari
input double          InpMinRangePrice    = 5.0;          // Pencerede min. fiyat araligi
input double          InpMinGapPrice      = 2.0;          // Mevcut girislere min. uzaklik
input double          InpMaxSpreadPrice   = 25.0;         // Maksimum spread
input double          InpTPPrice          = 35.0;         // Take profit (0.10 lot BTC'de ~3.5 $)
input double          InpSLPrice          = 60.0;         // Stop loss (0 = yok, ONERILMEZ)
input double          InpBEStartPrice     = 0.0;          // Basabas tetik (0 = kapali)
input double          InpBELockPrice      = 3.0;          // Basabasta kilitlenecek kar
//--- Giris
input int             InpMaxPositions     = 6;            // Ayni anda maksimum pozisyon
input int             InpCooldownSec      = 3;            // Iki islem arasi min. saniye
//--- Trend
input bool            InpUseTrend         = true;         // EMA trend filtresi
input ENUM_TIMEFRAMES InpTrendTF          = PERIOD_M1;    // Trend zaman dilimi
input int             InpEMAPeriod        = 50;           // EMA periyodu
//--- Risk
input double          InpMinMarginLevel   = 300.0;        // Islem sonrasi min. marjin seviyesi %
input double          InpBasketMaxLossPct = 30.0;         // Sepet zarari bakiyenin %'si -> hepsini kapat (0 = kapali)
input int             InpLossPauseSec     = 60;           // SL / sepet stopu sonrasi bekleme (sn)
input double          InpDailyTargetUSD   = 0.0;          // Gunluk kar hedefi $ (0 = kapali)
input double          InpDailyMaxLossUSD  = 0.0;          // Gunluk max zarar $ (0 = kapali)
input int             InpSlippagePoints   = 300;          // Maksimum kayma (point)

//--- Global
#define BUF_SIZE 8192
CTrade   trade;
int      g_emaHandle  = INVALID_HANDLE;
long     g_bufTime[BUF_SIZE];
double   g_bufBid[BUF_SIZE];
int      g_bufHead    = 0;     // bir sonraki yazilacak indeks
int      g_bufCount   = 0;
datetime g_lastOpen   = 0;
datetime g_pauseUntil = 0;
datetime g_errorUntil = 0;
bool     g_hedging    = true;
string   g_status     = "Starting...";
double   g_todayPL    = 0.0;
datetime g_todayPLAt  = 0;

//+------------------------------------------------------------------+
//| Yardimcilar                                                        |
//+------------------------------------------------------------------+
bool IsOurs()
{
   return (PositionGetInteger(POSITION_MAGIC) == (long)InpMagic &&
           PositionGetString(POSITION_SYMBOL) == _Symbol);
}

int CountOurs()
{
   int c = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t > 0 && IsOurs()) c++;
   }
   return c;
}

double DistScale(double price)
{
   if(!InpAutoScale || InpRefPrice <= 0.0 || price <= 0.0) return 1.0;
   return price / InpRefPrice;
}

double NormalizePrice(double p)
{
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(ts > 0.0) p = MathRound(p / ts) * ts;
   return NormalizeDouble(p, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS));
}

double StopsDistance()
{
   double pt    = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   long   stops = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   long   frz   = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_FREEZE_LEVEL);
   long   lvl   = (stops > frz) ? stops : frz;
   return (double)(lvl + 5) * pt;
}

void SetupFilling()
{
   int fm = (int)SymbolInfoInteger(_Symbol, SYMBOL_FILLING_MODE);
   if((fm & SYMBOL_FILLING_FOK) == SYMBOL_FILLING_FOK)      trade.SetTypeFilling(ORDER_FILLING_FOK);
   else if((fm & SYMBOL_FILLING_IOC) == SYMBOL_FILLING_IOC) trade.SetTypeFilling(ORDER_FILLING_IOC);
   else                                                     trade.SetTypeFilling(ORDER_FILLING_RETURN);
}

double NormalizeLot(double lot)
{
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   lot = MathFloor(lot / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   int digits = (int)MathMax(0.0, MathCeil(-MathLog10(step)));
   return NormalizeDouble(lot, digits);
}

double CalcLot()
{
   double lot = InpFixedLot;
   if(InpLotMode == BRK_LOT_PER_100)
      lot = AccountInfoDouble(ACCOUNT_BALANCE) / 100.0 * InpLotPer100;
   if(InpMaxLot > 0.0 && lot > InpMaxLot) lot = InpMaxLot;
   return NormalizeLot(lot);
}

void CloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      if(!trade.PositionClose(t))
         Print("Kapatma hatasi #", t, ": ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
   }
}

double TodayClosedPL()
{
   // en fazla 10 sn'de bir hesapla (gecmis sorgusu agir)
   if(TimeCurrent() - g_todayPLAt < 10) return g_todayPL;
   g_todayPLAt = TimeCurrent();

   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   dt.hour = 0; dt.min = 0; dt.sec = 0;
   datetime dayStart = StructToTime(dt);
   double pl = 0.0;
   if(HistorySelect(dayStart, TimeCurrent() + 60))
   {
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
   }
   g_todayPL = pl;
   return pl;
}

bool DailyLimitsOk()
{
   if(InpDailyTargetUSD <= 0.0 && InpDailyMaxLossUSD <= 0.0) return true;
   double pl = TodayClosedPL();
   if(InpDailyTargetUSD > 0.0 && pl >= InpDailyTargetUSD)   { g_status = "Gunluk hedef tamam"; return false; }
   if(InpDailyMaxLossUSD > 0.0 && pl <= -InpDailyMaxLossUSD) { g_status = "Gunluk zarar limiti"; return false; }
   return true;
}

// +1 yukari trend, -1 asagi trend, 0 belirsiz / veri yok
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

void PushTick(long ms, double bid)
{
   g_bufTime[g_bufHead] = ms;
   g_bufBid[g_bufHead]  = bid;
   g_bufHead = (g_bufHead + 1) % BUF_SIZE;
   if(g_bufCount < BUF_SIZE) g_bufCount++;
}

// Son tick HARIC, pencere icindeki tepe/dip. false = yeterli veri yok
bool WindowHiLo(long nowMs, double &hi, double &lo)
{
   long cutoff = nowMs - (long)InpLookbackSec * 1000;
   hi = -DBL_MAX; lo = DBL_MAX;
   int used = 0;
   bool full = false;
   for(int k = 2; k <= g_bufCount; k++)   // k=1 son tick
   {
      int idx = (g_bufHead - k + BUF_SIZE) % BUF_SIZE;
      if(g_bufTime[idx] < cutoff) { full = true; break; }
      if(g_bufBid[idx] > hi) hi = g_bufBid[idx];
      if(g_bufBid[idx] < lo) lo = g_bufBid[idx];
      used++;
   }
   // pencerenin tamami gorulmeli (en eski tick cutoff'tan once) ve en az 3 tick
   return (full && used >= 3);
}

//+------------------------------------------------------------------+
//| Pozisyon yonetimi                                                  |
//+------------------------------------------------------------------+
void ManagePositions(double bid, double ask)
{
   double floating = 0.0;
   int    count    = 0;
   double pt       = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   double sc       = DistScale(bid);
   double minDist  = StopsDistance();

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);

      if(InpBEStartPrice <= 0.0) continue;
      long   type = PositionGetInteger(POSITION_TYPE);
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL);
      double tp   = PositionGetDouble(POSITION_TP);
      if(type == POSITION_TYPE_BUY && bid - open >= InpBEStartPrice * sc)
      {
         double newSL = NormalizePrice(open + InpBELockPrice * sc);
         if(newSL < bid - minDist && (sl == 0.0 || newSL > sl + pt))
            trade.PositionModify(t, newSL, tp);
      }
      else if(type == POSITION_TYPE_SELL && open - ask >= InpBEStartPrice * sc)
      {
         double newSL = NormalizePrice(open - InpBELockPrice * sc);
         if(newSL > ask + minDist && (sl == 0.0 || newSL < sl - pt))
            trade.PositionModify(t, newSL, tp);
      }
   }

   if(count > 0 && InpBasketMaxLossPct > 0.0)
   {
      double limit = AccountInfoDouble(ACCOUNT_BALANCE) * InpBasketMaxLossPct / 100.0;
      if(floating <= -limit)
      {
         Print("Sepet stopu: floating ", DoubleToString(floating, 2), " -> hepsi kapatiliyor");
         CloseAll();
         g_pauseUntil = TimeCurrent() + InpLossPauseSec;
      }
   }
}

//+------------------------------------------------------------------+
//| Yeni giris                                                         |
//+------------------------------------------------------------------+
void TryEntry(double bid, double ask, long nowMs)
{
   bool tester = (MQLInfoInteger(MQL_TESTER) != 0);
   if(!tester && (!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED)))
   { g_status = "AutoTrading (Algo Trading) kapali"; return; }

   long tradeMode = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE);
   if(tradeMode == SYMBOL_TRADE_MODE_DISABLED || tradeMode == SYMBOL_TRADE_MODE_CLOSEONLY)
   { g_status = "Sembolde islem kapali"; return; }

   datetime now = TimeCurrent();
   if(now < g_errorUntil) return;
   if(now < g_pauseUntil) { g_status = "Paused (loss cooldown)..."; return; }
   if(!DailyLimitsOk()) return;

   double sc = DistScale(bid);
   if(ask - bid > InpMaxSpreadPrice * sc) { g_status = "Scanning... (spread yuksek)"; return; }

   double hi, lo;
   if(!WindowHiLo(nowMs, hi, lo)) { g_status = "Scanning..."; return; }
   if(hi - lo < InpMinRangePrice * sc) { g_status = "Scanning..."; return; }

   g_status = "Checking for breakouts...";
   bool brkUp   = (bid > hi + InpBreakoutPrice * sc);
   bool brkDown = (bid < lo - InpBreakoutPrice * sc);
   if(!brkUp && !brkDown) return;

   bool allowBuy  = (InpDirection != BRK_DIR_SELL) && (tradeMode != SYMBOL_TRADE_MODE_SHORTONLY);
   bool allowSell = (InpDirection != BRK_DIR_BUY)  && (tradeMode != SYMBOL_TRADE_MODE_LONGONLY);
   if(InpUseTrend)
   {
      int trend = TrendDir(bid);
      if(trend <= 0) allowBuy  = false;
      if(trend >= 0) allowSell = false;
   }

   bool isBuy = true;
   if(brkUp && allowBuy)         isBuy = true;
   else if(brkDown && allowSell) isBuy = false;
   else return;

   double price = isBuy ? ask : bid;

   // pozisyon sayisi, aralik, cooldown
   int maxPos = g_hedging ? InpMaxPositions : 1;
   int count  = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      if(MathAbs(PositionGetDouble(POSITION_PRICE_OPEN) - price) < InpMinGapPrice * sc)
      { g_status = "Running..."; return; }
   }
   if(count >= maxPos) { g_status = "Running..."; return; }
   if(now - g_lastOpen < InpCooldownSec) { g_status = "Running..."; return; }

   // lot + marjin
   double lot = CalcLot();
   if(lot <= 0.0) return;
   ENUM_ORDER_TYPE otype = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double needMargin = 0.0;
   if(!OrderCalcMargin(otype, _Symbol, lot, price, needMargin) || needMargin <= 0.0)
   { g_status = "Marjin hesaplanamadi"; return; }
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double usedAfter = AccountInfoDouble(ACCOUNT_MARGIN) + needMargin;
   if(needMargin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE)) { g_status = "Yetersiz marjin"; return; }
   if(InpMinMarginLevel > 0.0 && equity / usedAfter * 100.0 < InpMinMarginLevel)
   { g_status = "Marjin seviyesi limiti"; return; }

   // SL / TP - kapanis fiyatina (buy: bid, sell: ask) gore stops level kontrolu
   double minDist = StopsDistance();
   double tpDist  = InpTPPrice * sc;
   double slDist  = (InpSLPrice > 0.0) ? InpSLPrice * sc : 0.0;
   double sl = 0.0, tp = 0.0;
   if(isBuy)
   {
      tp = NormalizePrice(MathMax(price + tpDist, bid + minDist));
      if(slDist > 0.0) sl = NormalizePrice(MathMin(price - slDist, bid - minDist));
      if(sl < 0.0) sl = 0.0;
   }
   else
   {
      tp = NormalizePrice(MathMin(price - tpDist, ask - minDist));
      if(slDist > 0.0) sl = NormalizePrice(MathMax(price + slDist, ask + minDist));
      if(tp <= 0.0) { g_status = "TP gecersiz"; return; }
   }

   g_status = "Found entry...";
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      g_lastOpen = now;
      g_status   = "Running...";
   }
   else
   {
      Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(),
            " | lot=", DoubleToString(lot, 2), " fiyat=", DoubleToString(price, _Digits),
            " sl=", DoubleToString(sl, _Digits), " tp=", DoubleToString(tp, _Digits));
      g_status     = "Emir hatasi " + IntegerToString((int)rc);
      g_errorUntil = now + 10;
   }
}

//+------------------------------------------------------------------+
//| Grafik durumu                                                      |
//+------------------------------------------------------------------+
void ShowStatus()
{
   if(MQLInfoInteger(MQL_TESTER) != 0 && MQLInfoInteger(MQL_VISUAL_MODE) == 0) return;
   int    count    = 0;
   double floating = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   string txt = "BTC Breakout Scalper v1.10\n";
   txt += "Bot: " + g_status + "\n";
   txt += "Leverage: 1:" + IntegerToString(AccountInfoInteger(ACCOUNT_LEVERAGE)) + "\n";
   txt += "Balance: " + DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2)
        + "   Equity: " + DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2)
        + "   Free margin: " + DoubleToString(AccountInfoDouble(ACCOUNT_MARGIN_FREE), 2) + "\n";
   txt += "Positions: " + IntegerToString(count) + " / " + IntegerToString(g_hedging ? InpMaxPositions : 1)
        + "   Floating: " + DoubleToString(floating, 2) + "\n";
   txt += "Today closed P/L: " + DoubleToString(TodayClosedPL(), 2);
   Comment(txt);
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpTPPrice <= 0.0 || InpMaxPositions < 1 || InpLookbackSec < 2 || InpFixedLot <= 0.0)
   {
      Print("BTC_Breakout_Scalper: gecersiz girdi (TP>0, MaxPositions>=1, LookbackSec>=2, Lot>0).");
      return INIT_PARAMETERS_INCORRECT;
   }

   g_hedging = ((ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING);
   if(!g_hedging)
      Print("UYARI: Hesap HEDGING degil - ayni anda sadece 1 pozisyon acilacak.");

   string sym = _Symbol;
   StringToUpper(sym);
   if(StringFind(sym, "BTC") < 0)
      Print("UYARI: Bu EA BTCUSD icin ayarlandi. Bu sembolde mesafeler fiyata gore olceklenir (InpAutoScale).");

   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   if(InpUseTrend)
   {
      g_emaHandle = iMA(_Symbol, InpTrendTF, InpEMAPeriod, 0, MODE_EMA, PRICE_CLOSE);
      if(g_emaHandle == INVALID_HANDLE)
      {
         Print("BTC_Breakout_Scalper: EMA olusturulamadi, hata ", GetLastError());
         return INIT_FAILED;
      }
   }

   g_bufHead = 0; g_bufCount = 0;
   g_lastOpen = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      datetime ot = (datetime)PositionGetInteger(POSITION_TIME);
      if(ot > g_lastOpen) g_lastOpen = ot;
   }

   Print("BTC_Breakout_Scalper basladi. Sembol=", _Symbol, " kaldirac=1:", AccountInfoInteger(ACCOUNT_LEVERAGE),
         " hedging=", (g_hedging ? "evet" : "hayir"), " olcek=", DoubleToString(DistScale(SymbolInfoDouble(_Symbol, SYMBOL_BID)), 4));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_emaHandle != INVALID_HANDLE) IndicatorRelease(g_emaHandle);
   Comment("");
}

void OnTimer()
{
   ShowStatus();
}

void OnTick()
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk)) return;
   if(tk.bid <= 0.0 || tk.ask <= 0.0) return;

   long nowMs = (long)tk.time_msc;
   if(nowMs <= 0) nowMs = (long)tk.time * 1000;
   PushTick(nowMs, tk.bid);

   ManagePositions(tk.bid, tk.ask);
   TryEntry(tk.bid, tk.ask, nowMs);
}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0) return;
   if(!HistoryDealSelect(trans.deal)) return;
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != (long)InpMagic) return;
   g_todayPLAt = 0; // gunluk P/L'i yeniden hesaplat
   if(HistoryDealGetInteger(trans.deal, DEAL_REASON) == DEAL_REASON_SL &&
      HistoryDealGetDouble(trans.deal, DEAL_PROFIT) < 0.0)
      g_pauseUntil = TimeCurrent() + InpLossPauseSec;
}
//+------------------------------------------------------------------+
