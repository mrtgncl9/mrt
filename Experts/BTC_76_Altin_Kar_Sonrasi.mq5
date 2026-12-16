//+------------------------------------------------------------------+
//|                                     BTC_76_Altin_Kar_Sonrasi.mq5 |
//|   ALTIN: SURUM 75 + HEDEF, KAR SONRASI 4 DK BEKLE, YENIDEN GIR S76 |
//+------------------------------------------------------------------+
//
// ISTEK (16 Aralik 2026): "4 dk beklesin kar sonrasi adam akilli isleme girsin". Test: Tools/research/altin_76_kar_sonrasi.py.
// KURAL: surum 75 girisi (TR 10:00 = NY 02:00'dan sonra fiyat gun acilisi + 0.3 x dunku araligin ustundeyse AL, alti SAT; stop 0.75 x
//  dunku aralik, 0.01 lotta bakiyenin InpMaxLossPct %33'unu asarsa o kadara kisalir). YENI: hedef InpTPxStop 1.5 x stop. Sepet hedefle
//  (karla) kapaninca InpReentryWaitMin 4 dk bekler, sonra AYNI YONDE ve yalniz kirilim hala gecerliyse (fiyat ayni seviyenin otesindeyse)
//  yeni sepet acar; degilse fiyat geri gelene kadar bekler (TR 00:30'a kadar). Sepet zararla kapaninca o gun yeni sepet yok.
//  Gunde en cok InpMaxBaskets 5 sepet. TR 00:55 kapanis. Risk %5 (200 $'da 0.01 lot), en cok 10 emir 1 sn arayla.
// TEST (0.01 lot, panel spread; secim yalniz 2022-24): hedef 1.5 x stop 2022-24'te en iyisi; yeniden giris kurallari (ayni seviye /
//  her iki seviye / kosulsuz ayni yon) ve gunluk sinir (3-50) arasinda fark 0.01 $'dan az. Gunde +0.73 / +1.82 / +6.00 $ (2022-24 / 2025 /
//  2026), son 30 gun +7.16 (surum 75: +0.64 / +2.32 / +6.56 / +7.46). Hedef gunlerin ~%11'inde gelir: gunde ortalama 1.04 islem.
//  Bekleme 0 / 1 / 4 / 10 / 30 dk arasinda fark kucuk. Kucuk hedef daha cok islem ama daha az kar: hedef 0.5 x stop gunde ~1.7 islem,
//  +0.40 / +1.17 / +5.40 $.
//  200 $ gunluk duzen (200 ustu her gun cekilir, 22 islem gunu): +0.59 / +2.28 / +4.60 $/gun, son 30 gun +6.83 (surum 75 +0.51 / +2.78 /
//  +5.39 / +6.36); bakiyenin bir ara 50 $'a indigi pencere %1.5 / %16 / %50 (surum 75 %1.6 / %16 / %57). En kotu gun -66 $, +200 $ gun yok.
//  Sadece demo.
// PANEL: surum 75 paneli, baslik ALTIN KAR SONRASI, rozet S76; kar sonrasi "Kar alindi: N dk bekliyor"; ust satirda sepet ve emir sayisi.
// Sunucu saati UTC olmali (Exness); degilse InpServerGMTOffset.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Micro"
#property version   "76.00"
#property strict

#include <Trade/Trade.mqh>

//--- Risk ve gun
input double InpRiskPct          = 5.0;     // ISLEM BASINA ZARAR: bakiyenin %'si (yarim Kelly civari); 200 $'da 0.01 lot bile fazlasi -> 0.01
input double InpMaxLossPct       = 33.0;    // EN COK ZARAR (0.01 lotta): bakiyenin %'si; aralik genisse stop bu kadara kisalir
input double InpWilStopX         = 0.75;    // Stop = bu x dunku aralik (testte 0.75-1.0 en iyi; surum 70: 0.5)
input double InpTPxStop          = 1.5;     // Hedef = bu x stop (0 = hedef yok, TR 00:55'te kapanir; kar sonrasi giris icin hedef gerekir)
input int    InpOrders           = 10;      // SEPETTEKI EMIR: toplam lot en cok bu kadar emre bolunur (videodaki gibi)
input int    InpAddEverySec      = 1;       // EMIRLER TEK TEK: her bu kadar saniyede bir eklenir; 0 = hepsi ayni anda
input int    InpReentryWaitMin   = 4;       // KAR SONRASI BEKLEME (dk): sepet karla kapaninca bekler, kirilim hala gecerliyse ayni yonde yeniden girer
input int    InpMaxBaskets       = 5;       // GUNDE EN COK SEPET; zararla kapanan sepetten sonra o gun yeni sepet yok
input double InpDailyTarget      = 200.0;   // GUN HEDEFI: kapanan kar bu $'a ulasinca yeni sepet yok
input double InpDailyLossUSD     = 0.0;     // Gun zarari bu $'a ulasinca yeni islem yok (0 = yok)
input double InpMaxSpreadUSD     = 0.80;    // Spread bu $'dan fazlaysa giris 15 dk'ya kadar beklenir, olmazsa o gun atlanir
input int    InpServerGMTOffset  = 0;       // Sunucu saati - UTC (saat). Exness = 0
input int    InpCloseBeforeEndMin = 10;     // Broker seansi (Cuma kapanisi, gunluk mola) bitmeden bu kadar dk once acik islem kapanir

//--- Kirilim
input double InpWilK             = 0.30;    // Gun acilisi +- k x dunku aralik
input int    InpWilLastEntryNY   = 990;     // En gec giris NY dakika (990 = 16:30 = TR 00:30 kis)
input int    InpWilExitNY        = 1015;    // Kapanis NY dakika (1015 = 16:55 = TR 00:55 kis / 23:55 yaz)
input int    InpStartNY          = 120;     // GIRIS BASLANGICI NY dakika (120 = 02:00 = TR 10:00 kis / 09:00 yaz); once giris yok

//--- Genel
input int    InpMagic            = 20261760;
input string InpComment          = "ALTIN-KAR-SONRASI-76";
input int    InpSlippagePoints   = 1000;
input bool   InpShowPanel        = true;
input bool   InpDrawLevels       = true;    // Grafikte AL / SAT seviye cizgileri
input int    InpPanelX           = 12;
input int    InpPanelY           = 28;
input bool   InpStyleChart       = true;

CTrade   trade;
string   g_status     = "";
string   g_status2    = "";
color    g_statusClr  = C'150,158,178';
double   g_dpi        = 1.0;
bool     g_panelOn    = false;
bool     g_userPaused = false;
datetime g_errorUntil = 0;

datetime g_tdStart    = 0;        // islem gunu baslangici (sunucu saati, NY 17:00)
double   g_dayOpen    = 0.0;
double   g_prevH      = 0.0;
double   g_prevL      = 0.0;
bool     g_wilReady   = false;
bool     g_done       = false;    // bugunku islem bitti (acildi ya da kalici atlandi)
bool     g_late       = false;    // gec basladi: kirilim takilmadan once olmus
bool     g_opened     = false;    // bugun islem acildi
string   g_info       = "";
datetime g_firstTry   = 0;        // spread beklemesi baslangici
int      g_wilDir     = 0;
double   g_dayPL      = 0.0;
double   g_allPL      = 0.0;
int      g_allN       = 0;
datetime g_plAt       = 0;
datetime g_allAt      = 0;
bool     g_plDirty    = true;
bool     g_nearEnd    = false;
datetime g_retryAt    = 0;        // seviye kurulamadiysa yeniden deneme zamani
datetime g_resetAt    = 0;        // SIFIRLA zamani (bugunku sayac bu andan baslar)
int      g_dayTrades  = 0;        // bugun acilan emir sayisi
int      g_baskets    = 0;        // bugun acilan sepet (gecmisten)
double   g_lastBPL    = 0.0;      // son sepetin kapanan kar / zarari
datetime g_lastClose  = 0;        // son sepetin kapanis zamani
int      g_lastDir    = 0;        // son sepetin yonu
int      g_closedSeen = 0;        // kapanisi islenen sepet sayisi
datetime g_reAt       = 0;        // kar sonrasi yeniden giris en erken
int      g_posN       = 0;        // acik sepetteki emir sayisi
double   g_basketBal  = 0.0;      // sepet acilirken bakiye (hedef / stop bundan)
int      g_bPlan      = 0;        // sepette acilacak emir sayisi
int      g_bAdded     = 0;        // sepete eklenen emir (0 = ekleme yok)
int      g_bDir       = 0;
double   g_bStep      = 0.01;     // emir lotu = (g_bQ + (sira < g_bR ? 1 : 0)) x g_bStep
int      g_bQ         = 0;
int      g_bR         = 0;
double   g_bTP        = 0.0;
double   g_bSL        = 0.0;
datetime g_bLastAdd   = 0;
datetime g_lastActBar = 0;        // son acilis / kapanisin M1 mumu (sonraki islem yeni mumda)

const string PNL = "A76PNL_";
string ResetGV() { return "A76_SIFIRLA_" + _Symbol + "_" + IntegerToString(InpMagic); }   // SIFIRLA zamani (terminal degiskeni)
#define PNL_W 272
#define PNL_H 276

color  CLR_BG      = C'14,17,26';
color  CLR_CARD    = C'24,29,42';
color  CLR_BORDER  = C'48,56,76';
color  CLR_HEAD    = C'20,24,36';
color  CLR_GOLD    = C'236,184,52';
color  CLR_TEXT    = C'232,236,244';
color  CLR_MUTED   = C'128,138,160';
color  CLR_TRACK   = C'38,45,62';
color  CLR_GREEN   = C'38,206,140';
color  CLR_RED     = C'244,88,88';
color  CLR_ORANGE  = C'245,166,35';
color  CLR_YELLOW  = C'242,212,72';
color  CLR_BLUE    = C'96,156,255';
color  CLR_GBG     = C'18,48,40';
color  CLR_RBG     = C'58,24,30';
color  CLR_DIM     = C'34,40,54';

//+------------------------------------------------------------------+
//| Yardimcilar                                                        |
//+------------------------------------------------------------------+
string TR(string s)
{
   StringReplace(s, "{i}", ShortToString(0x0131));
   StringReplace(s, "{I}", ShortToString(0x0130));
   StringReplace(s, "{s}", ShortToString(0x015F));
   StringReplace(s, "{S}", ShortToString(0x015E));
   StringReplace(s, "{g}", ShortToString(0x011F));
   StringReplace(s, "{G}", ShortToString(0x011E));
   StringReplace(s, "{u}", ShortToString(0x00FC));
   StringReplace(s, "{U}", ShortToString(0x00DC));
   StringReplace(s, "{o}", ShortToString(0x00F6));
   StringReplace(s, "{O}", ShortToString(0x00D6));
   StringReplace(s, "{c}", ShortToString(0x00E7));
   StringReplace(s, "{C}", ShortToString(0x00C7));
   return s;
}

void SetStatus(string s, string s2, color c) { g_status = s; g_status2 = s2; g_statusClr = c; }

string Money(double v, bool sign)
{
   string s = DoubleToString(MathAbs(v), 2) + " $";
   if(v < 0.0)       return "-" + s;
   if(sign && v > 0) return "+" + s;
   return s;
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

int LotDigits(double step)
{
   if(step <= 0.0) return 2;
   return (int)MathMax(0.0, MathCeil(-MathLog10(step) - 1e-9));
}

// 1 lotta 1.0 fiyat hareketi kac $
double ValuePerPrice1(bool isBuy, double price)
{
   double p = 0.0;
   ENUM_ORDER_TYPE ot = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double move = isBuy ? price + 1.0 : price - 1.0;
   if(OrderCalcProfit(ot, _Symbol, 1.0, price, move, p) && p != 0.0) return MathAbs(p);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv > 0.0 && ts > 0.0) return tv / ts;
   return 0.0;
}

bool TradingAllowed()
{
   if(MQLInfoInteger(MQL_TESTER) != 0) return true;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { SetStatus("Algo Trading kapal{i}", "MT5 {u}st men{u}den Algo Trading'i a{c}{i}n", CLR_RED); return false; }
   return true;
}

// bu anki islem seansinin (broker seans tablosu) bitmesine kac dakika var; bilinmiyorsa ya da gece yarisini asiyorsa 100000
int MinToSessionEnd()
{
   datetime now = TimeCurrent();
   MqlDateTime t;
   TimeToStruct(now, t);
   int sec = t.hour * 3600 + t.min * 60 + t.sec;
   datetime f = 0, to = 0;
   for(uint i = 0; i < 10; i++)
   {
      if(!SymbolInfoSessionTrade(_Symbol, (ENUM_DAY_OF_WEEK)t.day_of_week, i, f, to)) break;
      int fs = (int)((long)f % 86400);
      int ts = (int)((long)to);
      if(ts <= fs) ts = 86400;
      if(sec >= fs && sec < ts)
      {
         if(ts >= 86400) return 100000;
         return (ts - sec) / 60;
      }
   }
   return 100000;
}

//+------------------------------------------------------------------+
//| New York saati (ABD yaz saati: Mart 2. pazar - Kasim 1. pazar)     |
//+------------------------------------------------------------------+
datetime NthSunday(int y, int mon, int nth)
{
   MqlDateTime t;
   t.year = y; t.mon = mon; t.day = 1; t.hour = 0; t.min = 0; t.sec = 0;
   datetime d1 = StructToTime(t);
   MqlDateTime t2;
   TimeToStruct(d1, t2);
   int first = 1 + (7 - t2.day_of_week) % 7;
   t.day = first + 7 * (nth - 1);
   return StructToTime(t);
}

int NYOffsetSec(datetime utc)                       // NY - UTC (saniye)
{
   MqlDateTime t;
   TimeToStruct(utc, t);
   datetime a = NthSunday(t.year, 3, 2) + 7 * 3600;   // 02:00 EST = 07:00 UTC
   datetime b = NthSunday(t.year, 11, 1) + 6 * 3600;  // 02:00 EDT = 06:00 UTC
   if(utc >= a && utc < b) return -4 * 3600;
   return -5 * 3600;
}

datetime SrvToNY(datetime srv)
{
   datetime utc = srv - (datetime)(InpServerGMTOffset * 3600);
   return utc + (datetime)NYOffsetSec(utc);
}

datetime NYToSrv(datetime ny)
{
   datetime utc = ny + 5 * 3600;
   utc = ny - (datetime)NYOffsetSec(utc);
   return utc + (datetime)(InpServerGMTOffset * 3600);
}

int NYMin(datetime srv)
{
   MqlDateTime t;
   TimeToStruct(SrvToNY(srv), t);
   return t.hour * 60 + t.min;
}

int SessOf(int nyMinute) { return (nyMinute - 1020 + 2880) % 1440; }   // 0 = NY 17:00 (islem gunu basi)
int SessMin(datetime srv) { return SessOf(NYMin(srv)); }

datetime TDStart(datetime srv)                      // bu anin islem gunu baslangici (NY 17:00), sunucu saati
{
   datetime ny = SrvToNY(srv);
   datetime d  = ny - (datetime)((long)ny % 86400);
   datetime s  = d + 17 * 3600;
   if(ny < s) s -= 86400;
   return NYToSrv(s);
}

datetime SrvAtNY(int nyMinute)                      // bugunku islem gununde NY saati nyMinute (sunucu saati)
{
   datetime nyStart = SrvToNY(g_tdStart);
   return NYToSrv(nyStart + (datetime)(SessOf(nyMinute) * 60));
}

string NYText(datetime srv) { return TimeToString(SrvToNY(srv), TIME_MINUTES); }
string TRText(datetime srv) { return TimeToString(srv - (datetime)(InpServerGMTOffset * 3600) + 3 * 3600, TIME_MINUTES); }
string TRAtNY(int nyMinute) { return TRText(SrvAtNY(nyMinute)); }
string NYHM(int nyMinute)
{
   return IntegerToString(nyMinute / 60, 2, '0') + ":" + IntegerToString(nyMinute % 60, 2, '0');
}

// T anindaki ya da sonraki ilk M1 mumu (5 dk tolerans); yoksa -1
int BarAtOrAfter(datetime T, int tolSec)
{
   int s = iBarShift(_Symbol, PERIOD_M1, T, false);
   if(s < 0) return -1;
   int nb = Bars(_Symbol, PERIOD_M1);
   while(s + 1 < nb && iTime(_Symbol, PERIOD_M1, s + 1) >= T) s++;
   while(s >= 0 && iTime(_Symbol, PERIOD_M1, s) < T) s--;
   if(s < 0) return -1;
   if(tolSec > 0 && iTime(_Symbol, PERIOD_M1, s) - T > tolSec) return -1;
   return s;
}

//+------------------------------------------------------------------+
//| Islemler                                                           |
//+------------------------------------------------------------------+
// botun acik pozisyonu (ticket) ya da 0
// acik sepet: toplam kar / zarar ve lot, yon, stop, ilk acilis zamani; donus ilk bilet (0 = sepet yok), g_posN emir sayisi
ulong MyPos(double &pl, int &dir, double &sl, double &lot, datetime &pt)
{
   pl = 0.0; dir = 0; sl = 0.0; lot = 0.0; pt = 0;
   ulong first = 0; g_posN = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      pl  += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      lot += PositionGetDouble(POSITION_VOLUME);
      datetime tt = (datetime)PositionGetInteger(POSITION_TIME);
      if(first == 0)
      {
         first = t;
         dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
         sl  = PositionGetDouble(POSITION_SL);
         pt  = tt;
      }
      else if(tt < pt) pt = tt;
      g_posN++;
   }
   return first;
}

// bugunku kapanan kar ve bugun islem acildi mi
int UpdateDayPL()
{
   int cnt = 0;
   g_dayPL = 0.0;
   datetime from = (g_resetAt > g_tdStart) ? g_resetAt : g_tdStart;   // SIFIRLA bugun basildiysa o andan
   if(g_tdStart <= 0 || !HistorySelect(from, TimeCurrent() + 60)) { g_dayTrades = 0; return 0; }
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) cnt++;
      else g_dayPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
   g_dayTrades = cnt;
   return cnt;
}

void UpdateAllPL()
{
   g_allPL = 0.0; g_allN = 0;
   if(!HistorySelect(0, TimeCurrent() + 60)) return;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) { g_allN++; continue; }
      g_allPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
   g_plDirty = true;                                // HistorySelect secimi degisti: gun kari yeniden
}

// bugunku sepetler gecmisten: 120 sn'den uzun araliklarla gelen giris kumeleri ayri sepet; son sepetin yonu, kari, kapanis zamani
void ScanBaskets()
{
   g_baskets = 0; g_lastBPL = 0.0; g_lastClose = 0; g_lastDir = 0;
   datetime from = (g_resetAt > g_tdStart) ? g_resetAt : g_tdStart;
   if(g_tdStart <= 0 || !HistorySelect(from, TimeCurrent() + 60)) return;
   datetime lastIn = 0;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol || HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      datetime tt = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN)
      {
         if(lastIn == 0 || tt - lastIn > 120)
         {
            g_baskets++; g_lastBPL = 0.0; g_lastClose = 0;
            g_lastDir = (HistoryDealGetInteger(d, DEAL_TYPE) == DEAL_TYPE_BUY) ? 1 : -1;
         }
         lastIn = tt;
      }
      else
      {
         g_lastBPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
         if(tt > g_lastClose) g_lastClose = tt;
      }
   }
   g_plDirty = true;                                // HistorySelect secimi degisti
}

// sepet kapaninca: karla kapandiysa InpReentryWaitMin dk sonra ayni yonde yeniden giris hakki; zararla kapandiysa bugun bitti
void AfterBasket()
{
   if(g_baskets == 0) return;
   g_opened = true;
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) > 0) { g_done = true; return; }          // sepet acik
   if(g_closedSeen >= g_baskets || g_lastClose == 0) return;              // bu kapanis islendi / kapanis gecmise henuz gelmedi
   g_closedSeen = g_baskets;
   if(g_lastBPL > 0.0 && g_baskets < InpMaxBaskets)
   {
      g_done = false; g_firstTry = 0; g_lastActBar = 0; g_bAdded = 0;
      g_reAt = g_lastClose + InpReentryWaitMin * 60;
      g_info = "kar al{i}nd{i} " + Money(g_lastBPL, true) + ", TR " + TRText(g_reAt) + "'dan sonra ayn{i} y{o}nde";
      Print("Sepet ", g_baskets, " karla kapandi (", DoubleToString(g_lastBPL, 2), " $): ", InpReentryWaitMin, " dk sonra (TR ", TRText(g_reAt),
            ") kirilim hala gecerliyse ", (g_lastDir > 0 ? "AL" : "SAT"), " yonunde yeni sepet");
   }
   else
   {
      g_done = true;
      g_info = (g_lastBPL > 0.0) ? "g{u}nl{u}k sepet s{i}n{i}r{i} (" + IntegerToString(InpMaxBaskets) + ")" : "sepet zararla kapand{i}, bug{u}n yeni sepet yok";
      Print("Sepet ", g_baskets, " kapandi (", DoubleToString(g_lastBPL, 2), " $): bugun yeni sepet yok");
   }
}

double OrderLot(int k) { return NormalizeDouble((g_bQ + (k < g_bR ? 1 : 0)) * g_bStep, LotDigits(g_bStep)); }

bool DayStopped()
{
   if(InpDailyTarget > 0.0 && g_dayPL >= InpDailyTarget) return true;
   if(InpDailyLossUSD > 0.0 && g_dayPL <= -InpDailyLossUSD) return true;
   return false;
}

// stop mesafesi = en kisa (InpWilStopX x dunku aralik, 0.01 lotun bakiyenin InpMaxLossPct'ini kaybettigi mesafe); 0 = hesaplanamadi
double StopDist(bool isBuy, double price)
{
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   if(vmin <= 0.0) vmin = 0.01;
   double vpp = ValuePerPrice1(isBuy, price);
   double s = (g_prevH - g_prevL) * InpWilStopX;
   if(vpp <= 0.0 || s <= 0.0) return 0.0;
   double cap = AccountInfoDouble(ACCOUNT_BALANCE) * InpMaxLossPct / 100.0 / (vmin * vpp);
   return (cap < s) ? cap : s;
}

// toplam lot = bakiye x InpRiskPct / (stop x 1 lot degeri), en az 0.01, en cok bos teminatin %90'i; en cok InpOrders emre esit bolunur
bool RiskLots(bool isBuy, double price, double slDist, int &n, int &q, int &r, double &step, double &total, string &why)
{
   why = ""; n = 0; q = 0; r = 0; total = 0.0;
   step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   if(vmin <= 0.0) vmin = step;
   double vpp = ValuePerPrice1(isBuy, price);
   if(vpp <= 0.0 || slDist <= 0.0) { why = "lot hesaplanamad{i}"; return false; }
   double lot = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiskPct / 100.0 / (slDist * vpp);
   if(lot < vmin) lot = vmin;
   double m1 = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, 1.0, price, m1) && m1 > 0.0)
   {
      double mx = AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.9 / m1;
      if(lot > mx) lot = mx;
   }
   int steps = (int)MathFloor(lot / step + 1e-9);
   if(steps * step < vmin - 1e-9) { why = "teminat yetersiz"; return false; }
   n = (InpOrders < 1) ? 1 : InpOrders;
   int nmax = (int)MathFloor(steps * step / vmin + 1e-9);
   if(n > nmax) n = nmax;
   if(n < 1) n = 1;
   q = steps / n; r = steps % n;
   if(vmax > 0.0 && (q + 1) * step > vmax) { q = (int)MathFloor(vmax / step + 1e-9); r = 0; }
   total = (q * n + r) * step;
   return true;
}

bool OpenBasket(int dir, string tag)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   double price = (dir > 0) ? tk.ask : tk.bid;
   string why = "";
   double slDist = StopDist(dir > 0, price);
   int n = 0, q = 0, r = 0; double step = 0.01, total = 0.0;
   double vpp = ValuePerPrice1(dir > 0, price);
   if(slDist <= 0.0) why = "stop hesaplanamad{i}";
   if(why != "" || !RiskLots(dir > 0, price, slDist, n, q, r, step, total, why))
   {
      g_info = why; g_done = true;
      Print("Sepet acilmadi (", TR(why), ")");
      return true;
   }
   double tpDist = slDist * InpTPxStop;
   double minD = StopsDistance() + (tk.ask - tk.bid);
   if(slDist < minD) slDist = minD;
   if(InpTPxStop > 0.0 && tpDist < minD) tpDist = minD;
   double sl = NormalizePrice((dir > 0) ? price - slDist : price + slDist);
   double tp = (InpTPxStop > 0.0) ? NormalizePrice((dir > 0) ? price + tpDist : price - tpDist) : 0.0;   // 0 = hedef yok
   g_bQ = q; g_bR = r; g_bStep = step;
   trade.SetExpertMagicNumber(InpMagic);
   int done = 0; uint rc = 0;
   int now_n = (InpAddEverySec > 0) ? 1 : n;          // tek tek: once 1 emir, gerisi AddToBasket ile
   for(int i = 0; i < now_n; i++)
   {
      string cm = InpComment + " " + tag + " " + IntegerToString(i + 1) + "/" + IntegerToString(n);
      double lt = OrderLot(i);
      bool ok = (dir > 0) ? trade.Buy(lt, _Symbol, 0.0, sl, tp, cm) : trade.Sell(lt, _Symbol, 0.0, sl, tp, cm);
      rc = trade.ResultRetcode();
      if(!ok || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL)) break;
      done++;
   }
   if(done == 0)
   {
      SetStatus("Emir hatas{i}: " + IntegerToString((long)rc), "30 sn sonra yeniden dener", CLR_RED);
      Print("Emir hatasi ", rc, " ", trade.ResultRetcodeDescription());
      g_errorUntil = TimeCurrent() + 30;
      return false;
   }
   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   string side = (dir > 0) ? "AL" : "SAT";
   g_opened = true; g_done = true; g_dayTrades += done; g_basketBal = bal;
   g_bPlan = n; g_bAdded = (done < now_n) ? n : done; g_bDir = dir; g_bTP = tp; g_bSL = sl; g_bLastAdd = TimeCurrent();
   g_lastActBar = iTime(_Symbol, PERIOD_M1, 0);
   g_info = side + " sepeti a{c}{i}ld{i}";
   Print(tag, ": ", side, " sepeti ", n, " emir, toplam ", DoubleToString(total, 2), " lot", (InpAddEverySec > 0 ? " (" + IntegerToString(InpAddEverySec) + " sn arayla)" : ""),
         " @ ", DoubleToString(price, _Digits),
         (tp > 0.0 ? ", hedef " + DoubleToString(tp, _Digits) + " (+" + DoubleToString(tpDist * vpp * total, 2) + " $)" : ", hedef yok (NY " + NYHM(InpWilExitNY) + " kapanir)"), ", stop ",
         DoubleToString(sl, _Digits), " (-", DoubleToString(slDist * vpp * total, 2), " $, bakiyenin %",
         DoubleToString(100.0 * slDist * vpp * total / MathMax(1.0, bal), 0), "), TR ", TRText(TimeCurrent()),
         (done < now_n ? ", emir hatasi " + IntegerToString((long)rc) : ""));
   g_plDirty = true;
   return true;
}

void CloseMine(string why)
{
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) == 0) return;
   trade.SetExpertMagicNumber(InpMagic);
   int k = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      if(trade.PositionClose(t)) k++;
   }
   if(k > 0)
   {
      Print("Sepet kapatildi (", why, "), ", k, " emir, K/Z ", DoubleToString(pl, 2), " $");
      g_info = "sepet kapand{i} " + Money(pl, true);
      g_plDirty = true;
   }
}

//+------------------------------------------------------------------+
//| Islem gunu                                                         |
//+------------------------------------------------------------------+
void DrawLevels();
double LevelUp() { return g_dayOpen + InpWilK * (g_prevH - g_prevL); }
double LevelDn() { return g_dayOpen - InpWilK * (g_prevH - g_prevL); }

void NewDay()
{
   g_tdStart = TDStart(TimeCurrent());
   g_done = false; g_late = false; g_opened = false; g_info = ""; g_firstTry = 0; g_closedSeen = 0; g_reAt = 0; g_baskets = 0;
   g_wilDir = 0; g_wilReady = false; g_dayOpen = 0.0; g_prevH = 0.0; g_prevL = 0.0;
   // gun acilisi: islem gunu baslangicindan sonraki ilk mum
   int s0 = BarAtOrAfter(g_tdStart, 0);
   if(s0 >= 0 && iTime(_Symbol, PERIOD_M1, s0) < g_tdStart + 86400)
   {
      g_dayOpen = iOpen(_Symbol, PERIOD_M1, s0);
      int sp = s0 + 1;
      int nb = Bars(_Symbol, PERIOD_M1);
      if(sp < nb)
      {
         datetime ps = TDStart(iTime(_Symbol, PERIOD_M1, sp));
         double hh = 0.0, ll = 0.0; int cnt = 0;
         for(int j = sp; j < nb && j < sp + 2000; j++)
         {
            if(iTime(_Symbol, PERIOD_M1, j) < ps) break;
            double hj = iHigh(_Symbol, PERIOD_M1, j), lj = iLow(_Symbol, PERIOD_M1, j);
            if(cnt == 0 || hj > hh) hh = hj;
            if(cnt == 0 || lj < ll) ll = lj;
            cnt++;
         }
         if(cnt >= 60 && hh > ll) { g_prevH = hh; g_prevL = ll; g_wilReady = true; }
      }
   }
   // yeniden baslatma: bugunku islem sayisi ve kar / zarar gecmisten
   UpdateDayPL(); ScanBaskets(); AfterBasket();     // yeniden baslatma: bugunku sepetler gecmisten
   g_lastActBar = 0;
   g_plDirty = false; g_plAt = TimeCurrent();
   DrawLevels();
   Print("Islem gunu (NY 17:00 = TR ", TRText(g_tdStart), "): acilis ", DoubleToString(g_dayOpen, _Digits), ", dunku aralik ",
         DoubleToString(g_prevH - g_prevL, 2), " $, AL > ", DoubleToString(LevelUp(), 2), ", SAT < ", DoubleToString(LevelDn(), 2),
         ", giris TR ", TRAtNY(InpStartNY), " - ", TRAtNY(InpWilLastEntryNY));
}

//+------------------------------------------------------------------+
//| Kural                                                              |
//+------------------------------------------------------------------+
bool SpreadOK(double &spr)
{
   MqlTick tk;
   spr = 999.0;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   spr = tk.ask - tk.bid;
   return (InpMaxSpreadUSD <= 0.0 || spr <= InpMaxSpreadUSD);
}

bool CanEnter()
{
   if(g_userPaused || DayStopped() || g_nearEnd) return false;
   if(TimeCurrent() < g_errorUntil || !TradingAllowed()) return false;
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || TimeCurrent() - tk.time > 120) return false;
   return true;
}

// bu M1 mumunda bu botun bir islemi (acilis / kapanis) oldu mu
bool DealThisBar()
{
   datetime b = iTime(_Symbol, PERIOD_M1, 0);
   if(b <= 0 || !HistorySelect(b, TimeCurrent() + 60)) return false;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol || HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      if((datetime)HistoryDealGetInteger(d, DEAL_TIME) >= b) return true;
   }
   return false;
}

void Breakout(int sm)
{
   if(g_done) return;
   if(!g_wilReady) { g_info = "d{u}nk{u} aral{i}k yok"; return; }
   if(sm > SessOf(InpWilLastEntryNY)) { g_done = true; g_info = "bug{u}n k{i}r{i}l{i}m olmad{i}"; return; }
   if(sm < SessOf(InpStartNY)) return;                                // TR 10:00'dan once giris yok (testte erken kirilimlar zayif)
   if(g_baskets > 0 && TimeCurrent() < g_reAt) return;                // kar sonrasi bekleme
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return;
   g_wilDir = 0;
   if(g_baskets > 0)                                                  // yeniden giris: yalniz ayni yonde, kirilim hala gecerliyse
   {
      if(g_lastDir > 0 && tk.bid > LevelUp()) g_wilDir = 1;
      if(g_lastDir < 0 && tk.bid < LevelDn()) g_wilDir = -1;
   }
   else                                                               // ilk sepet: fiyatin konumu (seviyenin ustu AL, alti SAT)
   {
      if(tk.bid > LevelUp()) g_wilDir = 1;
      else if(tk.bid < LevelDn()) g_wilDir = -1;
   }
   if(g_wilDir == 0) return;                                          // fiyat seviyelerin arasinda: bekle
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) > 0) return;
   if(!CanEnter()) return;
   double spr;
   if(!SpreadOK(spr))
   {
      if(g_firstTry == 0) g_firstTry = TimeCurrent();
      g_info = "spread " + DoubleToString(spr, 2) + " $ y{u}ksek, bekler";
      if(TimeCurrent() - g_firstTry > 15 * 60) { g_done = true; g_info = "spread y{u}ksek kald{i}, bug{u}n yok"; }
      return;
   }
   OpenBasket(g_wilDir, g_baskets > 0 ? "yeniden" : "kirilim");
}

// videodaki gibi: sepete her InpAddEverySec saniyede bir emir eklenir (ayni hedef / stop fiyati)
void AddToBasket()
{
   if(g_bAdded <= 0 || g_bAdded >= g_bPlan) return;
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) == 0) { g_bAdded = 0; return; }   // sepet kapandi
   if(TimeCurrent() - g_bLastAdd < InpAddEverySec) return;
   if(g_userPaused || g_nearEnd || TimeCurrent() < g_errorUntil || !TradingAllowed()) return;
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return;
   double price = (g_bDir > 0) ? tk.ask : tk.bid;
   double close = (g_bDir > 0) ? tk.bid : tk.ask;
   double minD = StopsDistance() + (tk.ask - tk.bid);
   // fiyat hedefe ya da stopa cok yaklastiysa ekleme biter
   if((g_bDir > 0 && ((g_bTP > 0.0 && g_bTP - price < minD) || (g_bSL > 0.0 && close - g_bSL < minD))) ||
      (g_bDir < 0 && ((g_bTP > 0.0 && price - g_bTP < minD) || (g_bSL > 0.0 && g_bSL - close < minD)))) { g_bAdded = g_bPlan; return; }
   double m1 = 0.0;
   double lt = OrderLot(g_bAdded);
   if(OrderCalcMargin(g_bDir > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lt, price, m1) && m1 > AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.95)
   { g_bAdded = g_bPlan; return; }
   trade.SetExpertMagicNumber(InpMagic);
   string cm = InpComment + " " + IntegerToString(g_bAdded + 1) + "/" + IntegerToString(g_bPlan);
   bool ok = (g_bDir > 0) ? trade.Buy(lt, _Symbol, 0.0, g_bSL, g_bTP, cm) : trade.Sell(lt, _Symbol, 0.0, g_bSL, g_bTP, cm);
   uint rc = trade.ResultRetcode();
   g_bLastAdd = TimeCurrent();
   if(!ok || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL))
   {
      Print("Sepete ekleme hatasi ", rc, " ", trade.ResultRetcodeDescription(), " (", g_bAdded, "/", g_bPlan, " emirde kaldi)");
      g_bAdded = g_bPlan; return;
   }
   g_bAdded++; g_dayTrades++;
   g_plDirty = true;
}

// yedek: emirlerin hedef / stop fiyati kacirilirsa sepeti EA kapatir


// kapanis: NY 16:55; onceki gunden kalan her sey kapanir
void TimeExit(int sm)
{
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) == 0) return;
   if(TDStart(pt) != g_tdStart) { CloseMine("onceki gunden kaldi"); return; }
   if(sm >= SessOf(InpWilExitNY)) CloseMine("NY " + NYHM(InpWilExitNY));
}

// durum karti: 1. satir ne oluyor, 2. satir ne zaman / neden
void AutoStatus(int sm)
{
   if(TimeCurrent() < g_errorUntil) return;
   if(!TradingAllowed()) return;
   double pl, sl, lot; int dir; datetime pt;
   ulong t = MyPos(pl, dir, sl, lot, pt);
   MqlTick tk;
   bool fresh = SymbolInfoTick(_Symbol, tk) && tk.bid > 0.0 && TimeCurrent() - tk.time <= 600 &&
                (MQLInfoInteger(MQL_TESTER) != 0 || TimeTradeServer() - tk.time <= 600);
   if(t == 0 && !fresh) { SetStatus("Piyasa kapal{i} / fiyat gelmiyor", "a{c}{i}l{i}nca seviyeler kurulur ve bot {c}al{i}{s}{i}r", CLR_MUTED); return; }
   string ex = "kapan{i}{s} TR " + TRAtNY(InpWilExitNY);
   if(t > 0)
   {
      double tp = PositionGetDouble(POSITION_TP);
      string nn = IntegerToString(g_posN) + ((g_bAdded > 0 && g_bAdded < g_bPlan) ? "/" + IntegerToString(g_bPlan) : "");
      SetStatus(string(dir > 0 ? "AL" : "SAT") + " sepeti " + nn + " emir  " + DoubleToString(lot, 2) + " lot  " + Money(pl, true),
                (tp > 0.0 ? "hedef " + DoubleToString(tp, 2) : "hedef yok") + "   stop " + DoubleToString(sl, 2) + "   " + ex, pl >= 0.0 ? CLR_GREEN : CLR_RED);
      return;
   }
   if(g_userPaused) { SetStatus("Durduruldu", "yeni sepet yok; BA{S}LAT ile devam", CLR_ORANGE); return; }
   if(g_nearEnd)    { SetStatus("Seans bitiyor", "a{c}{i}k sepet kapat{i}ld{i}, yeni sepet yok", CLR_ORANGE); return; }
   string nd = "SIFIRLA = bug{u}n yeni sepet; yoksa yeni g{u}n TR " + TRAtNY(1020);
   if(DayStopped()) { SetStatus("G{u}n hedefi doldu  " + Money(g_dayPL, true), nd, CLR_GREEN); return; }
   if(g_done)
   {
      if(g_opened && g_dayPL < 0.0)
         SetStatus("Bug{u}nk{u} sepet bitti  " + Money(g_dayPL, true), "hesap korumas{i}: yeni sepet yeni g{u}n TR " + TRAtNY(1020), CLR_RED);
      else if(g_opened)
         SetStatus("Bug{u}nk{u} sepet bitti  " + Money(g_dayPL, true), nd, g_dayPL > 0 ? CLR_GREEN : CLR_MUTED);
      else
         SetStatus("Bug{u}n sepet yok", g_info != "" ? g_info : "yeni g{u}n TR " + TRAtNY(1020), CLR_MUTED);
      return;
   }
   if(!g_wilReady) { SetStatus("Seviye kurulam{i}yor", "M1 ge{c}mi{s}i y{u}kleniyor, 30 sn'de bir yeniden dener", CLR_ORANGE); return; }
   if(sm < SessOf(InpStartNY))
   {
      SetStatus("Giri{s} TR " + TRAtNY(InpStartNY) + "'dan sonra", "AL > " + DoubleToString(LevelUp(), 2) + "   SAT < " + DoubleToString(LevelDn(), 2) +
                "   (erken k{i}r{i}l{i}mlar testte zay{i}f)", CLR_YELLOW);
      return;
   }
   if(g_baskets > 0)
   {
      string side = (g_lastDir > 0) ? "AL > " + DoubleToString(LevelUp(), 2) : "SAT < " + DoubleToString(LevelDn(), 2);
      if(TimeCurrent() < g_reAt)
         SetStatus("Kar al{i}nd{i}: " + IntegerToString((int)((g_reAt - TimeCurrent() + 59) / 60)) + " dk bekliyor",
                   IntegerToString(g_baskets + 1) + ". sepet TR " + TRText(g_reAt) + "'dan sonra, " + side + " ise", CLR_BLUE);
      else
         SetStatus("Yeniden giri{s}: " + string(g_lastDir > 0 ? "AL" : "SAT") + " seviyesi bekleniyor",
                   side + "   (TR " + TRAtNY(InpWilLastEntryNY) + "'a kadar)", CLR_YELLOW);
      return;
   }
   int sdir = g_wilDir;
   string d2 = "";
   int k = (sdir != 0) ? sdir : 1;
   double px = (k > 0) ? tk.ask : tk.bid;
   double slD = StopDist(k > 0, px);
   int n = 0, q = 0, r = 0; double step = 0.01, total = 0.0; string why = "";
   double vp = ValuePerPrice1(k > 0, px);
   if(slD > 0.0 && RiskLots(k > 0, px, slD, n, q, r, step, total, why) && vp > 0.0)
      d2 = IntegerToString(n) + " emir " + DoubleToString(total, 2) + " lot: zarar en {c}ok -" + DoubleToString(slD * vp * total, 0) + " $ (%" +
           DoubleToString(100.0 * slD * vp * total / MathMax(1.0, AccountInfoDouble(ACCOUNT_BALANCE)), 0) + ")" +
           (InpTPxStop > 0.0 ? ", hedef +" + DoubleToString(slD * InpTPxStop * vp * total, 0) + " $" : ", hedef yok");
   else d2 = why;
   if(sdir != 0)
   {
      if(StringFind(g_info, "spread") >= 0) d2 = g_info;
      SetStatus("K{i}r{i}l{i}m: " + string(sdir > 0 ? "AL" : "SAT") + " sepeti a{c}{i}l{i}yor", d2, CLR_BLUE);
      return;
   }
   SetStatus("Fiyat seviyelerin aras{i}nda: bekliyor (TR " + TRAtNY(InpWilLastEntryNY) + "'a kadar)", d2, CLR_YELLOW);
}

//+------------------------------------------------------------------+
//| Panel                                                              |
//+------------------------------------------------------------------+
int Px(int v) { return (int)MathRound(v * g_dpi); }

void PRect(string name, int x, int y, int w, int h, color bg, color border)
{
   string n = PNL + name;
   if(ObjectFind(0, n) < 0) ObjectCreate(0, n, OBJ_RECTANGLE_LABEL, 0, 0, 0);
   ObjectSetInteger(0, n, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, n, OBJPROP_XDISTANCE, Px(x));
   ObjectSetInteger(0, n, OBJPROP_YDISTANCE, Px(y));
   ObjectSetInteger(0, n, OBJPROP_XSIZE, MathMax(1, Px(w)));
   ObjectSetInteger(0, n, OBJPROP_YSIZE, MathMax(1, Px(h)));
   ObjectSetInteger(0, n, OBJPROP_BGCOLOR, bg);
   ObjectSetInteger(0, n, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   ObjectSetInteger(0, n, OBJPROP_COLOR, border);
   ObjectSetInteger(0, n, OBJPROP_WIDTH, 1);
   ObjectSetInteger(0, n, OBJPROP_BACK, false);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
}

void PText(string name, int x, int y, string txt, color c, int size, string font, ENUM_ANCHOR_POINT anchor)
{
   string n = PNL + name;
   if(ObjectFind(0, n) < 0) ObjectCreate(0, n, OBJ_LABEL, 0, 0, 0);
   ObjectSetInteger(0, n, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, n, OBJPROP_XDISTANCE, Px(x));
   ObjectSetInteger(0, n, OBJPROP_YDISTANCE, Px(y));
   ObjectSetInteger(0, n, OBJPROP_ANCHOR, anchor);
   ObjectSetString(0, n, OBJPROP_TEXT, txt);
   ObjectSetString(0, n, OBJPROP_FONT, font);
   ObjectSetInteger(0, n, OBJPROP_FONTSIZE, size);
   ObjectSetInteger(0, n, OBJPROP_COLOR, c);
   ObjectSetInteger(0, n, OBJPROP_BACK, false);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
}

void PSetText(string name, string txt, color c)
{
   string n = PNL + name;
   ObjectSetString(0, n, OBJPROP_TEXT, txt);
   ObjectSetInteger(0, n, OBJPROP_COLOR, c);
}

void PSetBg(string name, color bg, color border)
{
   string n = PNL + name;
   ObjectSetInteger(0, n, OBJPROP_BGCOLOR, bg);
   ObjectSetInteger(0, n, OBJPROP_COLOR, border);
}

void PButton(string name, int x, int y, int w, int h, string txt, color bg, color fg)
{
   string n = PNL + name;
   if(ObjectFind(0, n) < 0) ObjectCreate(0, n, OBJ_BUTTON, 0, 0, 0);
   ObjectSetInteger(0, n, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, n, OBJPROP_XDISTANCE, Px(x));
   ObjectSetInteger(0, n, OBJPROP_YDISTANCE, Px(y));
   ObjectSetInteger(0, n, OBJPROP_XSIZE, Px(w));
   ObjectSetInteger(0, n, OBJPROP_YSIZE, Px(h));
   ObjectSetString(0, n, OBJPROP_TEXT, txt);
   ObjectSetString(0, n, OBJPROP_FONT, "Segoe UI Semibold");
   ObjectSetInteger(0, n, OBJPROP_FONTSIZE, 9);
   ObjectSetInteger(0, n, OBJPROP_COLOR, fg);
   ObjectSetInteger(0, n, OBJPROP_BGCOLOR, bg);
   ObjectSetInteger(0, n, OBJPROP_BORDER_COLOR, bg);
   ObjectSetInteger(0, n, OBJPROP_STATE, false);
   ObjectSetInteger(0, n, OBJPROP_BACK, false);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
}

void HLine(string name, double price, color c, string tip)
{
   string n = PNL + name;
   if(price <= 0.0) { ObjectDelete(0, n); return; }
   if(ObjectFind(0, n) < 0) ObjectCreate(0, n, OBJ_HLINE, 0, 0, price);
   ObjectSetDouble(0, n, OBJPROP_PRICE, price);
   ObjectSetInteger(0, n, OBJPROP_COLOR, c);
   ObjectSetInteger(0, n, OBJPROP_STYLE, STYLE_DOT);
   ObjectSetInteger(0, n, OBJPROP_WIDTH, 1);
   ObjectSetInteger(0, n, OBJPROP_BACK, true);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
   ObjectSetString(0, n, OBJPROP_TOOLTIP, tip);
}

void DrawLevels()
{
   if(!InpDrawLevels || (MQLInfoInteger(MQL_TESTER) != 0 && MQLInfoInteger(MQL_VISUAL_MODE) == 0)) return;
   if(!g_wilReady) { HLine("lvUp", 0.0, CLR_GREEN, ""); HLine("lvDn", 0.0, CLR_RED, ""); return; }
   HLine("lvUp", LevelUp(), CLR_GREEN, "AL seviyesi " + DoubleToString(LevelUp(), 2));
   HLine("lvDn", LevelDn(), CLR_RED, "SAT seviyesi " + DoubleToString(LevelDn(), 2));
}

void StyleChart()
{
   ChartSetInteger(0, CHART_MODE, CHART_CANDLES);
   ChartSetInteger(0, CHART_SHOW_GRID, false);
   ChartSetInteger(0, CHART_COLOR_BACKGROUND, C'11,14,21');
   ChartSetInteger(0, CHART_COLOR_FOREGROUND, C'140,150,170');
   ChartSetInteger(0, CHART_COLOR_GRID, C'28,33,45');
   ChartSetInteger(0, CHART_COLOR_CHART_UP, C'38,206,140');
   ChartSetInteger(0, CHART_COLOR_CANDLE_BULL, C'38,206,140');
   ChartSetInteger(0, CHART_COLOR_CHART_DOWN, C'244,88,88');
   ChartSetInteger(0, CHART_COLOR_CANDLE_BEAR, C'244,88,88');
   ChartSetInteger(0, CHART_COLOR_CHART_LINE, C'96,156,255');
   ChartSetInteger(0, CHART_COLOR_BID, C'96,156,255');
   ChartSetInteger(0, CHART_COLOR_ASK, C'245,166,35');
   ChartSetInteger(0, CHART_SHOW_ASK_LINE, true);
   ChartSetInteger(0, CHART_SHIFT, true);
}

void UpdatePanel()
{
   if(!g_panelOn) return;
   double bal = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double pl, sl, lot; int dir; datetime pt;
   ulong t = MyPos(pl, dir, sl, lot, pt);
   double today = g_dayPL + (t > 0 ? pl : 0.0);                  // kapanan + acik
   color tc = today > 0.0 ? CLR_GREEN : (today < 0.0 ? CLR_RED : CLR_TEXT);
   PSetText("big", Money(today, true), tc);
   string sub = IntegerToString(g_baskets) + TR(" sepet ") + IntegerToString(g_dayTrades) + TR(" emir  kapanan ") + Money(g_dayPL, true);
   if(t > 0) sub += TR("  a{c}{i}k ") + Money(pl, true);
   if(g_resetAt > g_tdStart) sub += TR("  (s{i}f{i}r TR ") + TRText(g_resetAt) + ")";
   PSetText("sub", sub, CLR_MUTED);
   // hedef cubugu
   double fr = 0.0;
   if(InpDailyTarget > 0.0) fr = MathMin(1.0, MathAbs(today) / InpDailyTarget);
   int fw = (int)MathRound((PNL_W - 32) * fr);
   ObjectSetInteger(0, PNL + "barF", OBJPROP_XSIZE, MathMax(1, Px(fw)));
   PSetBg("barF", fw > 0 ? (today >= 0.0 ? CLR_GREEN : CLR_RED) : CLR_TRACK, fw > 0 ? (today >= 0.0 ? CLR_GREEN : CLR_RED) : CLR_TRACK);
   PSetText("pct", (InpDailyTarget > 0.0 ? "%" + DoubleToString(100.0 * today / InpDailyTarget, 0) : ""), tc);
   PSetText("bal", Money(bal, false), CLR_TEXT);
   PSetText("eq", Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   // durum karti
   PSetText("st1", TR(g_status), g_statusClr);
   PSetText("st2", TR(g_status2), CLR_MUTED);
   PSetBg("stBar", g_statusClr, g_statusClr);
   // seviye kartlari
   MqlTick tk;
   bool hasTk = SymbolInfoTick(_Symbol, tk) && tk.bid > 0.0;
   if(g_wilReady)
   {
      double up = LevelUp(), dn = LevelDn();
      bool live = !g_done && g_wilDir == 0;
      PSetText("upP", ShortToString(0x25B2) + "  AL  " + DoubleToString(up, 2), live || g_wilDir > 0 ? CLR_GREEN : CLR_MUTED);
      PSetText("dnP", ShortToString(0x25BC) + "  SAT  " + DoubleToString(dn, 2), live || g_wilDir < 0 ? CLR_RED : CLR_MUTED);
      string du = "-", dd = "-";
      if(hasTk)
      {
         du = (tk.bid >= up) ? TR("ge{c}ildi") : TR("fiyata ") + DoubleToString(up - tk.bid, 2) + " $";
         dd = (tk.bid <= dn) ? TR("ge{c}ildi") : TR("fiyata ") + DoubleToString(tk.bid - dn, 2) + " $";
      }
      if(g_wilDir > 0) du = TR("giri{s} y{o}n{u}");
      if(g_wilDir < 0) dd = TR("giri{s} y{o}n{u}");
      PSetText("upD", du, CLR_MUTED);
      PSetText("dnD", dd, CLR_MUTED);
      PSetBg("upC", live || g_wilDir > 0 ? CLR_GBG : CLR_DIM, live || g_wilDir > 0 ? C'34,110,82' : CLR_BORDER);
      PSetBg("dnC", live || g_wilDir < 0 ? CLR_RBG : CLR_DIM, live || g_wilDir < 0 ? C'128,44,52' : CLR_BORDER);
   }
   else
   {
      PSetText("upP", ShortToString(0x25B2) + "  AL  -", CLR_MUTED);
      PSetText("dnP", ShortToString(0x25BC) + "  SAT  -", CLR_MUTED);
      PSetText("upD", "-", CLR_MUTED);
      PSetText("dnD", "-", CLR_MUTED);
   }
   string ft = "TR " + TRText(TimeCurrent()) + "  |  spread " + (hasTk ? DoubleToString(tk.ask - tk.bid, 2) : "-") +
               "  |  " + IntegerToString(g_allN) + " i{s}lem " + Money(g_allPL, true);
   PSetText("foot", TR(ft), CLR_MUTED);
   ObjectSetString(0, PNL + "btnPause", OBJPROP_TEXT, g_userPaused ? TR("BA{S}LAT") : "DURDUR");
   // SIFIRLA: gun hedefi doldu ya da gunun islemi karla / basabas bitti ve acik islem yoksa altin rengi yanar (zararli gunde kapali)
   bool hot = (t == 0) && g_dayPL >= 0.0 && (DayStopped() || (g_done && g_opened));
   ObjectSetInteger(0, PNL + "btnReset", OBJPROP_BGCOLOR, hot ? CLR_GOLD : C'40,44,58');
   ObjectSetInteger(0, PNL + "btnReset", OBJPROP_BORDER_COLOR, hot ? CLR_GOLD : C'40,44,58');
   ObjectSetInteger(0, PNL + "btnReset", OBJPROP_COLOR, hot ? C'20,20,20' : CLR_MUTED);
   ChartRedraw(0);
}

void BuildPanel()
{
   long dpi = TerminalInfoInteger(TERMINAL_SCREEN_DPI);
   g_dpi = (dpi > 96) ? dpi / 96.0 : 1.0;
   ChartSetInteger(0, CHART_FOREGROUND, false);
   Comment("");
   int x = InpPanelX, y = InpPanelY, W = PNL_W;
   PRect("bg",   x, y, W, PNL_H, CLR_BG, CLR_BORDER);
   // baslik: koyu serit, solda altin cizgi, sagda surum rozeti
   PRect("hdr",  x, y, W, 36, CLR_HEAD, CLR_HEAD);
   PRect("acc",  x, y, 4, 36, CLR_GOLD, CLR_GOLD);
   PText("title", x + 16, y + 9, "ALTIN KAR SONRASI", CLR_GOLD, 11, "Segoe UI Black", ANCHOR_LEFT_UPPER);
   PRect("pill", x + W - 54, y + 9, 42, 18, CLR_GOLD, CLR_GOLD);
   PText("ver",  x + W - 33, y + 18, "S76", C'20,20,20', 8, "Segoe UI Black", ANCHOR_CENTER);
   // bugun
   PText("lbl",  x + 16, y + 44, TR("BUG{U}N"), CLR_MUTED, 7, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("tgt",  x + W - 16, y + 44, InpDailyTarget > 0.0 ? "hedef +" + DoubleToString(InpDailyTarget, 0) + " $" : "hedef yok", CLR_MUTED, 7,
         "Segoe UI Semibold", ANCHOR_RIGHT_UPPER);
   PText("big",  x + 14, y + 54, "+0.00 $", CLR_TEXT, 20, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("pct",  x + W - 16, y + 66, "%0", CLR_TEXT, 11, "Segoe UI Semibold", ANCHOR_RIGHT_UPPER);
   PRect("barB", x + 16, y + 94, W - 32, 6, CLR_TRACK, CLR_TRACK);
   PRect("barF", x + 16, y + 94, 1, 6, CLR_TRACK, CLR_TRACK);
   PText("sub",  x + 16, y + 104, "-", CLR_MUTED, 7, "Segoe UI", ANCHOR_LEFT_UPPER);
   // bakiye / varlik
   PText("balL", x + 16, y + 120, "Bakiye", CLR_MUTED, 8, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("bal",  x + W / 2 - 8, y + 120, "-", CLR_TEXT, 8, "Segoe UI Semibold", ANCHOR_RIGHT_UPPER);
   PText("eqL",  x + W / 2 + 8, y + 120, TR("Varl{i}k"), CLR_MUTED, 8, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("eq",   x + W - 16, y + 120, "-", CLR_TEXT, 8, "Segoe UI Semibold", ANCHOR_RIGHT_UPPER);
   // durum karti
   PRect("stC",  x + 12, y + 142, W - 24, 44, CLR_CARD, CLR_CARD);
   PRect("stBar", x + 12, y + 142, 3, 44, CLR_MUTED, CLR_MUTED);
   PText("st1",  x + 24, y + 148, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("st2",  x + 24, y + 166, "-", CLR_MUTED, 7, "Segoe UI", ANCHOR_LEFT_UPPER);
   // AL / SAT seviye kartlari
   int cw = (W - 24 - 8) / 2;
   PRect("upC",  x + 12, y + 194, cw, 34, CLR_GBG, C'34,110,82');
   PText("upP",  x + 20, y + 198, "-", CLR_GREEN, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("upD",  x + 20, y + 214, "-", CLR_MUTED, 7, "Segoe UI", ANCHOR_LEFT_UPPER);
   PRect("dnC",  x + 12 + cw + 8, y + 194, cw, 34, CLR_RBG, C'128,44,52');
   PText("dnP",  x + 20 + cw + 8, y + 198, "-", CLR_RED, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("dnD",  x + 20 + cw + 8, y + 214, "-", CLR_MUTED, 7, "Segoe UI", ANCHOR_LEFT_UPPER);
   // dugmeler ve alt satir
   int bw = (W - 24 - 12) / 3;
   PButton("btnPause", x + 12,               y + 236, bw, 22, "DURDUR", C'58,48,24', CLR_ORANGE);
   PButton("btnClose", x + 12 + bw + 6,      y + 236, bw, 22, "KAPAT", C'70,28,34', CLR_RED);
   PButton("btnReset", x + 12 + 2 * bw + 12, y + 236, bw, 22, TR("SIFIRLA"), C'40,44,58', CLR_MUTED);
   PText("foot", x + W / 2, y + 262, "-", CLR_MUTED, 7, "Segoe UI", ANCHOR_UPPER);
   g_panelOn = true;
   UpdatePanel();
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpOrders < 1 || InpOrders > 100 || InpAddEverySec < 0 || InpRiskPct <= 0.0 || InpRiskPct > 50.0 || InpMaxLossPct <= 0.0 || InpMaxLossPct > 90.0 ||
      InpWilStopX <= 0.0 || InpTPxStop < 0.0 || InpStartNY < 0 || InpStartNY > 1439 || InpReentryWaitMin < 0 || InpReentryWaitMin > 600 || InpMaxBaskets < 1 || InpMaxBaskets > 50 || InpDailyTarget < 0.0 || InpDailyLossUSD < 0.0 || InpMaxSpreadUSD < 0.0 ||
      InpWilK <= 0.0 || InpWilLastEntryNY < 0 || InpWilLastEntryNY > 1439 || InpWilExitNY < 0 || InpWilExitNY > 1439)
   {
      Print("Gecersiz ayar");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetDeviationInPoints(InpSlippagePoints);
   SetupFilling();
   if(InpStyleChart && MQLInfoInteger(MQL_TESTER) == 0) StyleChart();
   g_resetAt = GlobalVariableCheck(ResetGV()) ? (datetime)GlobalVariableGet(ResetGV()) : 0;
   NewDay();
   UpdateAllPL(); g_allAt = TimeCurrent();
   SetStatus("Haz{i}r", "TR " + TRText(TimeCurrent()), CLR_GREEN);
   if(InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0)) BuildPanel();
   EventSetTimer(1);
   Print("BTC_76_Altin_Kar_Sonrasi basladi: ", _Symbol, ", risk %", DoubleToString(InpRiskPct, 0), " (en cok zarar %", DoubleToString(InpMaxLossPct, 0),
         "), stop ", DoubleToString(InpWilStopX, 2), " x aralik", (InpTPxStop > 0.0 ? ", hedef " + DoubleToString(InpTPxStop, 1) + " x stop" : ", hedef yok (NY " + NYHM(InpWilExitNY) + " kapanir)"), ", sepet en cok ", InpOrders, " emir (",
         InpAddEverySec, " sn arayla), gun hedefi +", DoubleToString(InpDailyTarget, 0),
         " $, TR ", TRText(TimeCurrent()), " (NY ", NYText(TimeCurrent()), ", sunucu UTC+", InpServerGMTOffset, "), kaldirac 1:",
         AccountInfoInteger(ACCOUNT_LEVERAGE), ", giris TR ", TRAtNY(InpStartNY), " - ", TRAtNY(InpWilLastEntryNY), ", K ", DoubleToString(InpWilK, 2), ", kar sonrasi ", InpReentryWaitMin, " dk bekle, gunde en cok ", InpMaxBaskets, " sepet");
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   ObjectsDeleteAll(0, PNL);
   ChartRedraw(0);
}

void OnTick()
{
   datetime now = TimeCurrent();
   if(TDStart(now) != g_tdStart) { NewDay(); g_retryAt = now + 30; }
   else if(!g_wilReady && now >= g_retryAt) { NewDay(); g_retryAt = now + 30; }      // gecmis gec yuklendiyse seviyeleri yeniden kur
   if(g_plDirty || now - g_plAt >= 10)
   {
      UpdateDayPL(); ScanBaskets(); AfterBasket();
      g_plDirty = false; g_plAt = now;
   }
   int sm = SessMin(now);
   g_nearEnd = (InpCloseBeforeEndMin > 0 && MinToSessionEnd() <= InpCloseBeforeEndMin);
   if(g_nearEnd) CloseMine("seans bitiyor");
   AddToBasket();
   TimeExit(sm);
   Breakout(sm);
   AutoStatus(sm);
}

void OnTimer()
{
   if(!g_panelOn) return;
   if(TimeCurrent() - g_allAt >= 60) { UpdateAllPL(); g_allAt = TimeCurrent(); }
   AutoStatus(SessMin(TimeCurrent()));
   UpdatePanel();
}

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD) { g_plDirty = true; g_allAt = 0; g_lastActBar = iTime(_Symbol, PERIOD_M1, 0); }
}

// SIFIRLA: bugunku sayac bu andan baslar, gunun islem hakki geri gelir
void DoReset()
{
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) > 0)
   {
      SetStatus("A{c}{i}k sepet varken s{i}f{i}rlanmaz", "sepet kapan{i}nca SIFIRLA'ya bas{i}n", CLR_ORANGE);
      g_errorUntil = TimeCurrent() + 5;
      Print("SIFIRLA: acik islem var, sifirlanmadi");
      if(MQLInfoInteger(MQL_TESTER) == 0)
         MessageBox(TR("A{c}{i}k sepet var. Sepet kapan{i}nca SIFIRLA'ya bas{i}n."), "Altin Kar Sonrasi 76", MB_OK | MB_ICONINFORMATION);
      UpdatePanel();
      return;
   }
   if(g_dayPL < 0.0)
   {
      SetStatus("Zararl{i} g{u}nde SIFIRLA kapal{i}", "hesap korumas{i}: yeni i{s}lem yeni g{u}n TR " + TRAtNY(1020), CLR_ORANGE);
      g_errorUntil = TimeCurrent() + 5;
      Print("SIFIRLA: bugun zararda (", DoubleToString(g_dayPL, 2), " $), sifirlanmadi");
      if(MQLInfoInteger(MQL_TESTER) == 0)
         MessageBox(TR("Bug{u}n zararday{i}z (") + Money(g_dayPL, true) + TR("). Hesab{i} korumak i{c}in bug{u}n yeni i{s}lem a{c}{i}lmaz; yeni g{u}n TR ") +
                    TRAtNY(1020) + ".", "Altin Kar Sonrasi 76", MB_OK | MB_ICONINFORMATION);
      UpdatePanel();
      return;
   }
   if(MQLInfoInteger(MQL_TESTER) == 0)
   {
      string q = "Bug{u}nk{u} kar / zarar sayac{i} s{i}f{i}rlans{i}n m{i}?\n\nBot bug{u}n yeni bir sepet a{c}ar (zarar bakiyenin ~%" + DoubleToString(InpRiskPct, 0) +
                 "'i, en {c}ok %" + DoubleToString(InpMaxLossPct, 0) + "'i; " + string(InpTPxStop > 0.0 ? "hedef " + DoubleToString(InpTPxStop, 1) + " x stop" : "hedef yok, TR " + TRAtNY(InpWilExitNY) + " kapan{i}r") +
                 "). Fiyat AL / SAT seviyesinin {o}tesindeyse hemen girer.";
      if(MessageBox(TR(q), "Altin Kar Sonrasi 76", MB_YESNO | MB_ICONQUESTION) != IDYES) return;
   }
   datetime now = TimeCurrent();
   datetime srv = TimeTradeServer();
   if(srv > now) now = srv;
   g_resetAt = now + 1;
   GlobalVariableSet(ResetGV(), (double)g_resetAt);
   g_userPaused = false; g_done = false; g_opened = false; g_info = ""; g_firstTry = 0; g_errorUntil = 0; g_closedSeen = 0; g_reAt = 0;
   g_lastActBar = 0; g_bAdded = 0;
   UpdateDayPL(); ScanBaskets();
   g_plDirty = false; g_plAt = TimeCurrent();
   Print("SIFIRLA: bugunku sayac TR ", TRText(g_resetAt), "'dan basliyor; ", "fiyat seviyenin otesindeyse hemen sepet");
   AutoStatus(SessMin(TimeCurrent()));
   UpdatePanel();
}

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id != CHARTEVENT_OBJECT_CLICK) return;
   if(sparam == PNL + "btnPause")
   {
      g_userPaused = !g_userPaused;
      ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
      Print(g_userPaused ? "Kullanici: yeni islemler durduruldu" : "Kullanici: yeni islemler baslatildi");
      UpdatePanel();
   }
   else if(sparam == PNL + "btnClose")
   {
      ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
      bool yes = true;
      if(MQLInfoInteger(MQL_TESTER) == 0)
         yes = (MessageBox(TR("A{c}{i}k sepetin t{u}m emirleri kapat{i}ls{i}n m{i}? (Bot durur, BA{S}LAT ile devam eder)"), "Altin Kar Sonrasi 76",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(!yes) return;
      CloseMine("kullanici");
      g_userPaused = true;
      UpdatePanel();
   }
   else if(sparam == PNL + "btnReset")
   {
      ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
      DoReset();
   }
}
//+------------------------------------------------------------------+
