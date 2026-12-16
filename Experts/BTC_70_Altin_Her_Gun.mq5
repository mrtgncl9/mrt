//+------------------------------------------------------------------+
//|                                       BTC_70_Altin_Her_Gun.mq5   |
//|   ALTIN: HER GUN ISLEM - GENIS GUNDE STOP KISALIR, ATLANMAZ  S70  |
//+------------------------------------------------------------------+
//
// ISTEK (16 Aralik 2026): "Gene islem bulmuyor, cok bekliyor" (surum 69).
// NEDEN: surum 69 dunku aralik genisse (stop 0.5 x aralik, 0.01 lot bakiyenin %40'indan fazla risk) o gun HIC girmiyordu:
//  2026'da 22 gunun ~9'u. Kirilimi beklemek nadiren uzun: TR 14:00'te gunlerin %83-93'unde kirilim olmus oluyor.
// SURUM 70'TE YENI:
//  1) Genis gunde gun atlanmaz, stop kisalir: stop = en kisa (0.5 x dunku aralik, 0.01 lotun bakiyenin InpMaxLossPct'ini kaybettigi mesafe).
//  2) InpEnterNow: takilinca (ve SIFIRLA'dan sonra) bugun kirilim yoksa beklemeden girer; yon = fiyat gun acilisinin ustu AL, alti SAT.
//     Bot gece acik kalirsa yeni gunde kirilimi bekler (hemen giris yalniz takildigi gun; test de boyle).
//     Varsayilan KAPALI (testte daha az kazandirdi, son 30 gunde eksi); kirilim olduysa her durumda ilk kirilim yonunde hemen girer.
//  Lot = bakiye x %25 / stop riski (0.01'den kucukse 0.01). Hedef 2 x stop. Gunde tek islem; SIFIRLA yalniz karli / basabas gunde.
// TEST (Tools/research/altin_70_hemen.py, saati duzeltilmis veri; her gun takil, gun sonunda 200 $ ustu cekilir, zararda para eklenmez;
//  22 islem gunluk pencereler; takilma TR 10:00 / 12:00 / 14:00 / 16:00 / 18:00 ortalamasi; ayar yalniz 2022-24 ile secildi):
//  Surum 69: gunde +1.98 / +0.82 / +4.21 $ (2022-24 / 2025 / 2026), 22 gunde islem 21.1 / 17.9 / 14.3 gun; son 30 gun +0.01 $ (14 islem).
//  Surum 70 (kirilimi bekle, en cok zarar %33): +1.95 / +1.71 / +4.17 $, 22 gunde islem 21.1 / 20.4 / 20.0 gun; son 30 gun +2.26 $ (21 islem).
//   Zor spread (0.37 $) +1.73 / +1.49 / +3.99 $. Hesabin 20 $ altina dustugu 22 gunluk pencere %0 / %0 / %0.
//  InpEnterNow acik (kirilim yoksa hemen): +1.64 / +1.17 / +3.26 $, son 30 gun -0.94 $ -> varsayilan kapali.
//  En cok zarar %40: kazanc hemen hemen ayni ama sifirlanan pencere %1-10; %33 ve %25'te %0 (2022-24'te %33 daha cok kazandirdi).
//  TR 14:00'te takilinca gunlerin %83-93'unde kirilim olmus olur: bot hemen girer. Olmayan gunlerde ortanca 2.5-3.5 saat bekler;
//  bunlarin %17-50'sinde o gun kirilim olmaz (islem yok). +200 $'lik gun yok: kazanc gunde birkac dolar.
// PANEL: surum 66-69 paneli (272 x 276), baslik ALTIN HER GUN, rozet S70; tuslar DURDUR / KAPAT / SIFIRLA.
// Sunucu saati UTC olmali (Exness); degilse InpServerGMTOffset. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Micro"
#property version   "70.00"
#property strict

#include <Trade/Trade.mqh>

//--- Risk ve gun
input double InpRiskPct          = 25.0;    // ISLEM BASINA EN COK ZARAR: bakiyenin %'si (200 $'da 50 $); lot stop mesafesine gore
input double InpMaxLossPct       = 33.0;    // EN COK ZARAR (0.01 lotta): bakiyenin %'si; aralik genisse stop bu kadara kisalir, gun atlanmaz
input bool   InpEnterNow         = false;   // HEMEN GIR: bugun kirilim yoksa beklemeden gir (fiyat gun acilisinin ustu AL / alti SAT); testte daha kotu
input double InpWilStopX         = 0.5;     // Stop = bu x dunku aralik (surum 66 stopu)
input double InpTPxStop          = 2.0;     // Hedef = bu x stop mesafesi (0 = hedef yok, NY 16:55'te kapanir)
input double InpDailyTarget      = 200.0;   // GUN HEDEFI: islem gununde (NY 17:00 - 17:00) kapanan kar bu $'a ulasinca yeni islem yok
input double InpDailyLossUSD     = 0.0;     // Gun zarari bu $'a ulasinca yeni islem yok (0 = yok)
input double InpMaxSpreadUSD     = 0.80;    // Spread bu $'dan fazlaysa giris 15 dk'ya kadar beklenir, olmazsa o gun atlanir
input int    InpServerGMTOffset  = 0;       // Sunucu saati - UTC (saat). Exness = 0
input int    InpCloseBeforeEndMin = 10;     // Broker seansi (Cuma kapanisi, gunluk mola) bitmeden bu kadar dk once acik islem kapanir

//--- Kirilim
input double InpWilK             = 0.25;    // Gun acilisi +- k x dunku aralik
input int    InpWilLastEntryNY   = 990;     // En gec giris NY dakika (990 = 16:30 = TR 00:30 kis)
input int    InpWilExitNY        = 1015;    // Kapanis NY dakika (1015 = 16:55 = TR 00:55 kis / 23:55 yaz)
input bool   InpLateEntry        = true;    // GEC BASLAYINCA HEMEN GIR: bugun kirilim olduysa ilk kirilim yonunde hemen girer (surum 66)

//--- Genel
input int    InpMagic            = 20261700;
input string InpComment          = "ALTIN-HER-GUN-70";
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
bool     g_nowOK      = false;    // hemen giris hakki: takildigi gun ve SIFIRLA sonrasi (gece acik kalinca yeni gunde kirilim beklenir)

const string PNL = "A70PNL_";
string ResetGV() { return "A70_SIFIRLA_" + _Symbol + "_" + IntegerToString(InpMagic); }   // SIFIRLA zamani (terminal degiskeni)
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
ulong MyPos(double &pl, int &dir, double &sl, double &lot, datetime &pt)
{
   pl = 0.0; dir = 0; sl = 0.0; lot = 0.0; pt = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      pl  = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      sl  = PositionGetDouble(POSITION_SL);
      lot = PositionGetDouble(POSITION_VOLUME);
      pt  = (datetime)PositionGetInteger(POSITION_TIME);
      return t;
   }
   return 0;
}

// bugunku kapanan kar ve bugun islem acildi mi
bool UpdateDayPL()
{
   bool opened = false;
   g_dayPL = 0.0;
   datetime from = (g_resetAt > g_tdStart) ? g_resetAt : g_tdStart;   // SIFIRLA bugun basildiysa o andan
   if(g_tdStart <= 0 || !HistorySelect(from, TimeCurrent() + 60)) return false;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      if(HistoryDealGetInteger(d, DEAL_ENTRY) == DEAL_ENTRY_IN) opened = true;
      else g_dayPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
   return opened;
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

// lot = bakiye x InpRiskPct / (stop mesafesi x 1 lot degeri); 0.01'den kucukse 0.01 (stop zaten InpMaxLossPct ile sinirli)
double LotFor(double slDist, bool isBuy, double price, string &why)
{
   why = "";
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   if(vmin <= 0.0) vmin = step;
   double vpp = ValuePerPrice1(isBuy, price);
   if(vpp <= 0.0 || slDist <= 0.0) { why = "lot hesaplanamad{i}"; return 0.0; }
   double bal   = AccountInfoDouble(ACCOUNT_BALANCE);
   double risk1 = slDist * vpp;                      // 1 lot stop riski $
   double lot   = MathFloor(bal * InpRiskPct / 100.0 / risk1 / step + 1e-9) * step;
   if(lot < vmin)
   {
      if(risk1 * vmin > bal * InpMaxLossPct / 100.0 * 1.01 + 0.01)
      { why = "0.01 lot riski " + Money(risk1 * vmin, false) + ", bakiyenin %" + DoubleToString(InpMaxLossPct, 0) + "'inden fazla"; return 0.0; }
      lot = vmin;
   }
   double m1 = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, 1.0, price, m1) && m1 > 0.0)
   {
      double mx = MathFloor(AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.9 / m1 / step + 1e-9) * step;
      if(lot > mx) lot = mx;
   }
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   if(lot < vmin) { why = "teminat yetersiz"; return 0.0; }
   return NormalizeDouble(lot, LotDigits(step));
}

// true = bugun bitti (acildi ya da kalici atlandi), false = sonra tekrar dene
bool OpenTrade(int dir, double slDist, string tag)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   double price = (dir > 0) ? tk.ask : tk.bid;
   string why = "";
   double lot = LotFor(slDist, dir > 0, price, why);
   double vpp = ValuePerPrice1(dir > 0, price);
   if(lot > 0.0 && vpp <= 0.0) { lot = 0.0; why = "lot de{g}eri hesaplanamad{i}"; }
   if(lot <= 0.0)
   {
      g_info = why;
      Print("Islem acilmadi (", TR(why), ")");
      return true;
   }
   // stop ve hedef giris fiyatindan (alis ask'tan acilir, bid ile kapanir: spread stop mesafesinin icinde)
   double tpDist = (InpTPxStop > 0.0) ? slDist * InpTPxStop : 0.0;
   double minD = StopsDistance() + (tk.ask - tk.bid);
   if(slDist < minD) { g_info = "bakiye {c}ok d{u}{s}{u}k: stop " + DoubleToString(slDist, 2) + " $ < en az " + DoubleToString(minD, 2) + " $"; return true; }
   if(tpDist > 0.0 && tpDist < minD) tpDist = minD;
   double sl = NormalizePrice((dir > 0) ? price - slDist : price + slDist);
   double tp = (tpDist > 0.0) ? NormalizePrice((dir > 0) ? price + tpDist : price - tpDist) : 0.0;
   trade.SetExpertMagicNumber(InpMagic);
   string cm = InpComment + " " + tag;
   bool ok = (dir > 0) ? trade.Buy(lot, _Symbol, 0.0, sl, tp, cm) : trade.Sell(lot, _Symbol, 0.0, sl, tp, cm);
   uint rc = trade.ResultRetcode();
   if(!ok || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL))
   {
      SetStatus("Emir hatas{i}: " + IntegerToString((long)rc), "30 sn sonra yeniden dener", CLR_RED);
      Print("Emir hatasi ", rc, " ", trade.ResultRetcodeDescription());
      g_errorUntil = TimeCurrent() + 30;
      return false;
   }
   string side = (dir > 0) ? "AL" : "SAT";
   g_opened = true;
   g_info = side + " " + DoubleToString(lot, 2) + " lot a{c}{i}ld{i}";
   Print(tag, ": ", side, " ", DoubleToString(lot, 2), " lot @ ", DoubleToString(price, _Digits), ", hedef ",
         (tp > 0.0 ? DoubleToString(tp, _Digits) + " (+" + DoubleToString(tpDist * vpp * lot, 2) + " $)" : "yok"),
         ", stop ", DoubleToString(sl, _Digits), " (-", DoubleToString(slDist * vpp * lot, 2),
         " $, bakiyenin %", DoubleToString(100.0 * slDist * vpp * lot / MathMax(1.0, AccountInfoDouble(ACCOUNT_BALANCE)), 0), "), TR ", TRText(TimeCurrent()));
   g_plDirty = true;
   return true;
}

void CloseMine(string why)
{
   double pl, sl, lot; int dir; datetime pt;
   ulong t = MyPos(pl, dir, sl, lot, pt);
   if(t == 0) return;
   trade.SetExpertMagicNumber(InpMagic);
   if(trade.PositionClose(t))
   {
      Print("Kapatildi (", why, "), K/Z ", DoubleToString(pl, 2), " $");
      g_info = "kapand{i} " + Money(pl, true);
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
   g_done = false; g_late = false; g_opened = false; g_info = ""; g_firstTry = 0;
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
      // gec baslatildiysa: bugun kirilim olduysa ilk kirilimin yonu (mum ici sira: yukselen mum once dip, dusen mum once tepe)
      if(g_wilReady)
      {
         double up = LevelUp(), dn = LevelDn();
         for(int j = s0; j >= 1; j--)
         {
            bool hu = iHigh(_Symbol, PERIOD_M1, j) > up, ld = iLow(_Symbol, PERIOD_M1, j) < dn;
            if(!hu && !ld) continue;
            int d = hu ? 1 : -1;
            if(hu && ld) d = (iClose(_Symbol, PERIOD_M1, j) >= iOpen(_Symbol, PERIOD_M1, j)) ? -1 : 1;
            g_wilDir = d;
            if(InpLateEntry) { g_late = true; g_info = "ge{c} ba{s}lad{i}: k{i}r{i}l{i}m " + string(d > 0 ? "AL" : "SAT") + " y{o}n{u}nde"; }
            else             { g_done = true; g_info = "bug{u}n k{i}r{i}l{i}m ka{c}t{i} (ge{c} ba{s}lad{i})"; }
            break;
         }
      }
   }
   // yeniden baslatma: bugun islem acildiysa tekrar acilmaz
   if(UpdateDayPL()) { g_done = true; g_late = false; g_opened = true; g_info = "bug{u}n i{s}lem a{c}{i}ld{i}"; }
   g_plDirty = false; g_plAt = TimeCurrent();
   DrawLevels();
   Print("Islem gunu (NY 17:00 = TR ", TRText(g_tdStart), "): acilis ", DoubleToString(g_dayOpen, _Digits), ", dunku aralik ",
         DoubleToString(g_prevH - g_prevL, 2), " $, AL > ", DoubleToString(LevelUp(), 2), ", SAT < ", DoubleToString(LevelDn(), 2),
         (g_late ? ", gec basladi: kirilim olmus, hemen girer" : ""));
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

void Breakout(int sm)
{
   if(g_done) return;
   if(!g_wilReady) { g_info = "d{u}nk{u} aral{i}k yok"; return; }
   if(sm > SessOf(InpWilLastEntryNY)) { g_done = true; g_info = "bug{u}n k{i}r{i}l{i}m olmad{i}"; return; }
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return;
   if(g_wilDir == 0)
   {
      if(tk.bid > LevelUp()) g_wilDir = 1;
      else if(tk.bid < LevelDn()) g_wilDir = -1;
   }
   int dir = g_wilDir;
   string tag = g_late ? "gec giris" : "kirilim";
   if(dir == 0)
   {
      if(!g_nowOK) return;
      dir = (tk.bid >= g_dayOpen) ? 1 : -1;          // kirilim yok: fiyat gun acilisinin ustu AL, alti SAT
      tag = "hemen";
   }
   if(!CanEnter()) return;
   double spr;
   if(!SpreadOK(spr))
   {
      if(g_firstTry == 0) g_firstTry = TimeCurrent();
      g_info = "spread " + DoubleToString(spr, 2) + " $ y{u}ksek, bekler";
      if(TimeCurrent() - g_firstTry > 15 * 60) { g_done = true; g_info = "spread y{u}ksek kald{i}, bug{u}n yok"; }
      return;
   }
   double slD = StopDist(dir > 0, (dir > 0) ? tk.ask : tk.bid);
   if(slD <= 0.0) { g_info = "stop hesaplanamad{i}"; return; }
   if(OpenTrade(dir, slD, tag)) { g_done = true; g_late = false; }
}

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
      SetStatus(string(dir > 0 ? "AL" : "SAT") + " a{c}{i}k  " + DoubleToString(lot, 2) + " lot   " + Money(pl, true),
                (tp > 0.0 ? "hedef " + DoubleToString(tp, 2) : "hedef yok") + "   stop " + DoubleToString(sl, 2) + "   " + ex, pl >= 0.0 ? CLR_GREEN : CLR_RED);
      return;
   }
   if(g_userPaused) { SetStatus("Durduruldu", "yeni i{s}lem yok; BA{S}LAT ile devam", CLR_ORANGE); return; }
   if(g_nearEnd)    { SetStatus("Seans bitiyor", "a{c}{i}k i{s}lem kapat{i}ld{i}, yeni i{s}lem yok", CLR_ORANGE); return; }
   if(DayStopped()) { SetStatus("G{u}n hedefi doldu  " + Money(g_dayPL, true), "SIFIRLA = bug{u}n yeni i{s}lem; yoksa yeni g{u}n TR " + TRAtNY(1020), CLR_GREEN); return; }
   string nd = "SIFIRLA = bug{u}n yeni i{s}lem; yoksa yeni g{u}n TR " + TRAtNY(1020);
   if(g_done)
   {
      if(g_opened && g_dayPL < 0.0)
         SetStatus("Bug{u}nk{u} i{s}lem bitti  " + Money(g_dayPL, true), "hesap korumas{i}: yeni i{s}lem yeni g{u}n TR " + TRAtNY(1020), CLR_RED);
      else if(g_opened)
         SetStatus("Bug{u}nk{u} i{s}lem bitti  " + Money(g_dayPL, true), nd, g_dayPL > 0 ? CLR_GREEN : CLR_MUTED);
      else
         SetStatus("Bug{u}n i{s}lem yok", g_info != "" ? g_info : nd, CLR_MUTED);
      return;
   }
   if(!g_wilReady) { SetStatus("Seviye kurulam{i}yor", "M1 ge{c}mi{s}i y{u}kleniyor, 30 sn'de bir yeniden dener", CLR_ORANGE); return; }
   int sdir = g_wilDir;
   if(sdir == 0 && g_nowOK && tk.bid > 0.0 && g_dayOpen > 0.0) sdir = (tk.bid >= g_dayOpen) ? 1 : -1;
   if(sdir != 0)
   {
      string d2 = "";
      double px = (sdir > 0) ? tk.ask : tk.bid;
      double slD = StopDist(sdir > 0, px);
      string why = "";
      double lt = LotFor(slD, sdir > 0, px, why);
      double vp = ValuePerPrice1(sdir > 0, px);
      if(lt > 0.0 && vp > 0.0)
         d2 = DoubleToString(lt, 2) + " lot: zarar en {c}ok -" + DoubleToString(slD * vp * lt, 0) + " $" +
              (InpTPxStop > 0.0 ? ", hedef +" + DoubleToString(slD * InpTPxStop * vp * lt, 0) + " $" : ", hedef yok");
      else d2 = why;
      if(StringFind(g_info, "spread") >= 0) d2 = g_info;
      SetStatus(string(g_wilDir == 0 ? "Hemen: " : (g_late ? "Ge{c} ba{s}lad{i}: " : "K{i}r{i}l{i}m: ")) + string(sdir > 0 ? "AL" : "SAT") + " giriyor", d2, CLR_BLUE);
      return;
   }
   SetStatus("K{i}r{i}l{i}m bekleniyor", "{c}o{g}u g{u}n TR 02:00-08:00 aras{i}; son giri{s} TR " + TRAtNY(InpWilLastEntryNY), CLR_YELLOW);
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
   string sub = "kapanan " + Money(g_dayPL, true);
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
      if(g_wilDir > 0) du = TR("ilk k{i}r{i}l{i}m");
      if(g_wilDir < 0) dd = TR("ilk k{i}r{i}l{i}m");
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
   PText("title", x + 16, y + 9, "ALTIN HER GUN", CLR_GOLD, 11, "Segoe UI Black", ANCHOR_LEFT_UPPER);
   PRect("pill", x + W - 54, y + 9, 42, 18, CLR_GOLD, CLR_GOLD);
   PText("ver",  x + W - 33, y + 18, "S70", C'20,20,20', 8, "Segoe UI Black", ANCHOR_CENTER);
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
   if(InpRiskPct <= 0.0 || InpRiskPct > 50.0 || InpMaxLossPct <= 0.0 || InpMaxLossPct > 90.0 || InpWilStopX <= 0.0 ||
      InpTPxStop < 0.0 || InpDailyTarget < 0.0 || InpDailyLossUSD < 0.0 || InpMaxSpreadUSD < 0.0 ||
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
   g_nowOK = InpEnterNow;
   UpdateAllPL(); g_allAt = TimeCurrent();
   SetStatus("Haz{i}r", "TR " + TRText(TimeCurrent()), CLR_GREEN);
   if(InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0)) BuildPanel();
   EventSetTimer(1);
   Print("BTC_70_Altin_Her_Gun basladi: ", _Symbol, ", risk %", DoubleToString(InpRiskPct, 0), " (en cok zarar %", DoubleToString(InpMaxLossPct, 0),
         ", hemen gir ", (InpEnterNow ? "acik" : "kapali"),
         "), stop ", DoubleToString(InpWilStopX, 2), " x aralik, hedef ", DoubleToString(InpTPxStop, 1), " x stop, gun hedefi +", DoubleToString(InpDailyTarget, 0),
         " $, TR ", TRText(TimeCurrent()), " (NY ", NYText(TimeCurrent()), ", sunucu UTC+", InpServerGMTOffset, "), kaldirac 1:",
         AccountInfoInteger(ACCOUNT_LEVERAGE), ", gec giris ", (InpLateEntry ? "acik" : "kapali"));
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
   if(TDStart(now) != g_tdStart) { NewDay(); g_nowOK = false; g_retryAt = now + 30; }
   else if(!g_wilReady && now >= g_retryAt) { NewDay(); g_retryAt = now + 30; }      // gecmis gec yuklendiyse seviyeleri yeniden kur
   if(g_plDirty || now - g_plAt >= 10)
   {
      if(UpdateDayPL()) { g_done = true; g_opened = true; }
      g_plDirty = false; g_plAt = now;
   }
   int sm = SessMin(now);
   g_nearEnd = (InpCloseBeforeEndMin > 0 && MinToSessionEnd() <= InpCloseBeforeEndMin);
   if(g_nearEnd) CloseMine("seans bitiyor");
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
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD) { g_plDirty = true; g_allAt = 0; }
}

// SIFIRLA: bugunku sayac bu andan baslar, gunun islem hakki geri gelir
void DoReset()
{
   double pl, sl, lot; int dir; datetime pt;
   if(MyPos(pl, dir, sl, lot, pt) > 0)
   {
      SetStatus("A{c}{i}k i{s}lem varken s{i}f{i}rlanmaz", "i{s}lem kapan{i}nca SIFIRLA'ya bas{i}n", CLR_ORANGE);
      g_errorUntil = TimeCurrent() + 5;
      Print("SIFIRLA: acik islem var, sifirlanmadi");
      if(MQLInfoInteger(MQL_TESTER) == 0)
         MessageBox(TR("A{c}{i}k i{s}lem var. {I}{s}lem kapan{i}nca SIFIRLA'ya bas{i}n."), "Altin Her Gun 70", MB_OK | MB_ICONINFORMATION);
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
                    TRAtNY(1020) + ".", "Altin Her Gun 70", MB_OK | MB_ICONINFORMATION);
      UpdatePanel();
      return;
   }
   if(MQLInfoInteger(MQL_TESTER) == 0)
   {
      string q = "Bug{u}nk{u} kar / zarar sayac{i} s{i}f{i}rlans{i}n m{i}?\n\nBot bug{u}n yeni bir i{s}lem a{c}ar (zarar bakiyenin ~%" + DoubleToString(InpRiskPct, 0) +
                 "'i, en {c}ok %" + DoubleToString(InpMaxLossPct, 0) + "'i; hedef " + DoubleToString(InpTPxStop, 1) + " x stop). " +
                 string(InpEnterNow ? "Hemen girer." : "Bug{u}n k{i}r{i}l{i}m olduysa hemen girer.");
      if(MessageBox(TR(q), "Altin Her Gun 70", MB_YESNO | MB_ICONQUESTION) != IDYES) return;
   }
   datetime now = TimeCurrent();
   datetime srv = TimeTradeServer();
   if(srv > now) now = srv;
   g_resetAt = now + 1;
   GlobalVariableSet(ResetGV(), (double)g_resetAt);
   g_userPaused = false; g_done = false; g_opened = false; g_info = ""; g_firstTry = 0; g_errorUntil = 0;
   if(g_wilDir != 0) g_late = true;                 // bugun kirilim olduysa ilk kirilim yonunde hemen
   g_nowOK = InpEnterNow;
   UpdateDayPL();
   g_plDirty = false; g_plAt = TimeCurrent();
   Print("SIFIRLA: bugunku sayac TR ", TRText(g_resetAt), "'dan basliyor; ", (g_wilDir != 0 ? "kirilim yonunde hemen girer" : (InpEnterNow ? "hemen girer" : "kirilim bekleniyor")));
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
         yes = (MessageBox(TR("A{c}{i}k i{s}lem kapat{i}ls{i}n m{i}? (Bot durur, BA{S}LAT ile devam eder)"), "Altin Her Gun 70",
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
