//+------------------------------------------------------------------+
//|                                   BTC_65_Altin_Kirilim_200.mq5  |
//|   ALTIN: GUNLUK VOLATILITE KIRILIMI, GUN HEDEFI +200 $  SURUM 65 |
//+------------------------------------------------------------------+
//
// ISTEK (16 Aralik 2026): "Gunluk en az 200 kazanacak, ona gore ayarla."
// NEDEN YENI SURUM: surum 64'un arastirma verisinin Ara 2021 - Mar 2025 kismi UTC degil broker saatiydi (UTC+2/+3). Saat duzeltilince
//  (Tools/research/altin_veri_utc.py) K1 London ve K3 Asya'nin 2022-24 dayanagi kalmadi. Duzeltilmis veriyle tarama yeniden kosuldu
//  (altin_pro_aileler_utc.csv, altin_65_secim.py): rastgele yonu 2022-24, 2025 ve 2026'nin UCUNDE de gecen tek kural gunluk volatilite
//  kirilimi (Larry Williams). NY acilis araligi kirilimi 2026'da, Asya momentumu ve gun sonu alisi hic tutmadi.
// KURAL: islem gunu acilisi (NY 17:00 = TR 01:00 kis / 00:00 yaz) +- 0.25 x dunku aralik; fiyat ilk hangi tarafi gecerse o yonde
//  1 islem; stop 0.5 x dunku aralik; NY 16:55'te (TR 00:55 kis / 23:55 yaz) ya da broker seansi bitmeden 10 dk once kapanir. Gunde en fazla 1 islem.
//  Lot = bakiye x %2 / stop (en az 0.01; 0.01 riski bakiyenin %25'inden fazlaysa o gun islem yok). Gun hedefi +200 $.
// TEST (altin_65_rapor.py, duzeltilmis veri, zor spread %0.01):
//  0.01 lot sabit, yil: 2022 +17, 2023 +75, 2024 +321, 2025 +230, 2026 +2003 $ (her yil arti; kazanan islem %43-48).
//  200 $ hesap: 2022-24 -> 12 $ (en kucuk lot bile cok riskli, hesap biter); 2025 - 10 Ara 2026 -> 2 211 $ (dusus %68);
//   1 Oca 2026 -> 10 Ara: 1 649 $; son 30 gun (10 Kas - 10 Ara 2026): 200 -> 130 $. +200 $ gun: 2025-26'da 2 gun.
//  1 000 $ hesap: 2022-24 -> 1 301 $; 2025-26 -> 4 490 $ (dusus %23, 12 gun +200 $).
//  GUNDE EN AZ 200 $ HICBIR AYARDA YOK. Ortalama 200 $/gun icin gereken lot: 2024'te 1.6, 2025'te 2.4, 2026'da 0.24 lot
//   (%2 riskle yaklasik 70 000 - 370 000 $ hesap). Risk %10-20 +200 gunlerini 6 ayda 2-7'ye cikarir ama 2022-24'te hesaplarin cogu biter.
// BEKLEME: islem cogunlukla gun basindan 3-8 saat sonra (ortanca 4 saat: TR ~05:00) acilir; gunlerin %96'sinda islem var.
//  Bot gec takilirsa ve fiyat seviyeyi o gun zaten gectiyse o gun islem acmaz (testteki gibi ilk kirilim); panel bunu yazar.
// Sunucu saati UTC olmali (Exness); degilse InpServerGMTOffset. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Micro"
#property version   "65.00"

#include <Trade\Trade.mqh>

//--- Risk ve gun
input double InpRiskPct          = 2.0;     // ISLEM BASINA RISK: bakiyenin %'si (stop mesafesine gore lot). 200 $'da hep 0.01; 10+ = 2022-24'te hesap biter
input double InpMaxMinLotRiskPct = 25.0;    // En kucuk lot (0.01) bile bakiyenin bu %'sinden fazla risk ise o gun islem acilmaz
input double InpDailyTarget      = 200.0;   // GUN HEDEFI: islem gununde (NY 17:00 - 17:00) kapanan kar bu $'a ulasinca yeni islem yok
input double InpDailyLossUSD     = 0.0;     // Gun zarari bu $'a ulasinca yeni islem yok (0 = yok)
input double InpMaxSpreadUSD     = 0.80;    // Spread bu $'dan fazlaysa giris 15 dk'ya kadar beklenir, olmazsa o gun o kenar atlanir
input int    InpServerGMTOffset  = 0;       // Sunucu saati - UTC (saat). Exness = 0
input int    InpCloseBeforeEndMin = 10;    // Broker seansi (Cuma kapanisi, gunluk mola) bitmeden bu kadar dk once acik islem kapanir, yeni islem yok

//--- K1 London momentum
input bool   InpUseLondon        = false;   // K1 LONDON MOMENTUM (saat duzeltilmis testte 2022-24 dayanagi yok: kapali)
input int    InpLonStartNY       = 180;     // K1: olcum baslangici NY dakika (180 = 03:00 = London 08:00)
input int    InpLonWindowMin     = 90;      // K1: olcum suresi dk (03:00-04:30 NY)
input double InpLonThrPct        = 0.05;    // K1: en az bu % hareket (0.05 = %0.05)
input double InpLonStopPct       = 0.4;     // K1: stop % (fiyatin)
input int    InpLonExitNY        = 960;     // K1: kapanis NY dakika (960 = 16:00)

//--- K2 Volatilite kirilimi
input bool   InpUseWilliams      = true;    // K2 VOLATILITE KIRILIMI acik (surum 65'in ana kurali)
input double InpWilK             = 0.25;    // K2: gun acilisi +- k x dunku aralik
input double InpWilStopX         = 0.5;     // K2: stop = bu x dunku aralik
input int    InpWilLastEntryNY   = 990;     // K2: en gec giris NY dakika (990 = 16:30)
input int    InpWilExitNY        = 1015;    // K2: kapanis NY dakika (1015 = 16:55)

//--- K3 Asya alisi
input bool   InpUseAsia          = false;   // K3 ASYA ALISI (saat duzeltilmis testte zayif: kapali)
input int    InpAsiaNY           = 1110;    // K3: alis NY dakika (1110 = 18:30)
input int    InpAsiaHoldMin      = 180;     // K3: kac dk tutulur
input double InpAsiaStopPct      = 0.3;     // K3: stop %

//--- Genel
input int    InpMagic            = 20261620; // Magic (K1 = +1, K2 = +2, K3 = +3)
input string InpComment          = "ALTIN-KIRILIM-200";
input int    InpSlippagePoints   = 1000;
input bool   InpShowPanel        = true;
input int    InpPanelX           = 12;
input int    InpPanelY           = 28;
input bool   InpStyleChart       = true;

CTrade   trade;
string   g_status     = "";
color    g_statusClr  = C'125,135,158';
double   g_dpi        = 1.0;
bool     g_panelOn    = false;
bool     g_userPaused = false;
datetime g_errorUntil = 0;

datetime g_tdStart    = 0;        // islem gunu baslangici (sunucu saati, NY 17:00)
double   g_dayOpen    = 0.0;
double   g_prevH      = 0.0;
double   g_prevL      = 0.0;
bool     g_wilReady   = false;
bool     g_done[4];               // 1..3: kenar bugun bitti (islem acildi ya da atlandi)
string   g_info[4];               // panel metni
datetime g_firstTry[4];           // spread beklemesi baslangici
int      g_wilDir     = 0;
double   g_dayPL      = 0.0;
double   g_allPL      = 0.0;
int      g_allN       = 0;
datetime g_plAt       = 0;
datetime g_allAt      = 0;
bool     g_plDirty    = true;
bool     g_nearEnd    = false;     // broker seansi bitmek uzere

const string PNL = "A65PNL_";
#define PNL_W 300

color  CLR_BG      = C'17,21,31';
color  CLR_BORDER  = C'44,52,72';
color  CLR_HEADER  = C'24,96,205';
color  CLR_TEXT    = C'225,230,240';
color  CLR_MUTED   = C'125,135,158';
color  CLR_LINE    = C'38,45,62';
color  CLR_GREEN   = C'38,200,140';
color  CLR_RED     = C'240,84,84';
color  CLR_ORANGE  = C'245,166,35';
color  CLR_YELLOW  = C'240,210,70';
color  CLR_BLUE    = C'90,150,255';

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

void SetStatus(string s, color c) { g_status = s; g_statusClr = c; }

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
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return false; }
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
int EdgeOf(long magic)
{
   long k = magic - InpMagic;
   if(k >= 1 && k <= 3) return (int)k;
   return 0;
}

string EdgeName(int k)
{
   if(k == 1) return "K1 London";
   if(k == 2) return "K2 K{i}r{i}l{i}m";
   if(k == 3) return "K3 Asya";
   return "?";
}

// kenarin acik pozisyonu (ticket) ya da 0
ulong EdgePos(int k, double &pl, int &dir)
{
   pl = 0.0; dir = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(EdgeOf(PositionGetInteger(POSITION_MAGIC)) != k) continue;
      pl  = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      dir = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      return t;
   }
   return 0;
}

// bugunku kapanan kar (bizim magicler) ve bugun hangi kenar islem acti
void UpdateDayPL(bool &opened1, bool &opened2, bool &opened3)
{
   opened1 = false; opened2 = false; opened3 = false;
   g_dayPL = 0.0;
   if(g_tdStart <= 0 || !HistorySelect(g_tdStart, TimeCurrent() + 60)) return;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
      int k = EdgeOf(HistoryDealGetInteger(d, DEAL_MAGIC));
      if(k == 0) continue;
      long en = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(en == DEAL_ENTRY_IN)
      {
         if(k == 1) opened1 = true;
         if(k == 2) opened2 = true;
         if(k == 3) opened3 = true;
      }
      else
         g_dayPL += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
   }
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
      if(EdgeOf(HistoryDealGetInteger(d, DEAL_MAGIC)) == 0) continue;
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

// stop mesafesine gore lot; 0 = acilmaz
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
   double bal  = AccountInfoDouble(ACCOUNT_BALANCE);
   double risk1 = slDist * vpp;                      // 1 lot stop riski $
   double lot  = MathFloor(bal * InpRiskPct / 100.0 / risk1 / step + 1e-9) * step;
   if(lot < vmin)
   {
      if(risk1 * vmin > bal * InpMaxMinLotRiskPct / 100.0)
      { why = "en k{u}{c}{u}k lot riski " + Money(risk1 * vmin, false) + " {c}ok"; return 0.0; }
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

// true = kenar bugun bitti (acildi ya da kalici atlandi), false = sonra tekrar dene
bool OpenEdge(int k, int dir, double slDist)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   double price = (dir > 0) ? tk.ask : tk.bid;
   string why = "";
   double lot = LotFor(slDist, dir > 0, price, why);
   if(lot <= 0.0)
   {
      g_info[k] = why;
      Print(TR(EdgeName(k)), ": islem acilmadi (", TR(why), ")");
      return true;
   }
   double minD = StopsDistance() + (tk.ask - tk.bid);
   if(slDist < minD) slDist = minD;
   double sl = NormalizePrice((dir > 0) ? price - slDist : price + slDist);
   trade.SetExpertMagicNumber(InpMagic + k);
   string cm = InpComment + " K" + IntegerToString(k);
   bool ok = (dir > 0) ? trade.Buy(lot, _Symbol, 0.0, sl, 0.0, cm) : trade.Sell(lot, _Symbol, 0.0, sl, 0.0, cm);
   uint rc = trade.ResultRetcode();
   if(!ok || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL))
   {
      SetStatus("Emir hatas{i}: " + IntegerToString((long)rc), CLR_RED);
      Print(TR(EdgeName(k)), ": emir hatasi ", rc, " ", trade.ResultRetcodeDescription());
      g_errorUntil = TimeCurrent() + 30;
      return false;
   }
   string side = (dir > 0) ? "AL" : "SAT";
   g_info[k] = side + " " + DoubleToString(lot, 2) + " lot, stop " + DoubleToString(slDist, 2) + " $";
   SetStatus(EdgeName(k) + ": " + side + " " + DoubleToString(lot, 2) + " lot a{c}{i}ld{i}", dir > 0 ? CLR_GREEN : CLR_RED);
   Print(TR(EdgeName(k)), ": ", side, " ", DoubleToString(lot, 2), " lot @ ", DoubleToString(price, _Digits), ", stop ", DoubleToString(sl, _Digits),
         " (", DoubleToString(slDist, 2), " $ = ", Money(slDist * ValuePerPrice1(dir > 0, price) * lot, false), " risk), NY ", NYText(TimeCurrent()));
   g_plDirty = true;
   return true;
}

void CloseEdge(int k, string why)
{
   double pl; int dir;
   ulong t = EdgePos(k, pl, dir);
   if(t == 0) return;
   trade.SetExpertMagicNumber(InpMagic + k);
   if(trade.PositionClose(t))
   {
      Print(TR(EdgeName(k)), ": kapatildi (", why, "), K/Z ", DoubleToString(pl, 2), " $");
      g_info[k] = "kapand{i} " + Money(pl, true);
      g_plDirty = true;
   }
}

//+------------------------------------------------------------------+
//| Islem gunu                                                         |
//+------------------------------------------------------------------+
void NewDay()
{
   g_tdStart = TDStart(TimeCurrent());
   for(int k = 0; k < 4; k++) { g_done[k] = false; g_info[k] = "-"; g_firstTry[k] = 0; }
   g_wilDir = 0; g_wilReady = false; g_dayOpen = 0.0; g_prevH = 0.0; g_prevL = 0.0;
   // gun acilisi: islem gunu baslangicindan sonraki ilk mum
   int s0 = BarAtOrAfter(g_tdStart, 0);
   if(s0 >= 0 && iTime(_Symbol, PERIOD_M1, s0) < g_tdStart + 86400)
   {
      g_dayOpen = iOpen(_Symbol, PERIOD_M1, s0);
      // onceki islem gunu: s0'dan onceki mumun gunu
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
      // gec baslatildiysa: bugun kirilim zaten olduysa K2 bugun yok (testteki gibi ilk kirilim)
      if(g_wilReady)
      {
         double R = g_prevH - g_prevL, up = g_dayOpen + InpWilK * R, dn = g_dayOpen - InpWilK * R;
         for(int j = s0; j >= 1; j--)
         {
            if(iHigh(_Symbol, PERIOD_M1, j) > up || iLow(_Symbol, PERIOD_M1, j) < dn)
            { g_done[2] = true; g_info[2] = "bug{u}n k{i}r{i}l{i}m ka{c}t{i} (ge{c} ba{s}lad{i})"; break; }
         }
      }
   }
   // yeniden baslatma: bugun acilmis kenarlar tekrar acilmaz
   bool o1, o2, o3;
   UpdateDayPL(o1, o2, o3);
   if(o1) { g_done[1] = true; g_info[1] = "bug{u}n a{c}{i}ld{i}"; }
   if(o2) { g_done[2] = true; g_info[2] = "bug{u}n a{c}{i}ld{i}"; }
   if(o3) { g_done[3] = true; g_info[3] = "bug{u}n a{c}{i}ld{i}"; }
   g_plDirty = false; g_plAt = TimeCurrent();
   Print("Islem gunu basladi (NY 17:00 = sunucu ", TimeToString(g_tdStart, TIME_DATE | TIME_MINUTES), "): acilis ", DoubleToString(g_dayOpen, _Digits),
         ", dunku aralik ", DoubleToString(g_prevH - g_prevL, 2), " $");
}

//+------------------------------------------------------------------+
//| Kenarlar                                                           |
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

// spread yuksekse en fazla 15 dk bekler; true = bekleme bitti, kenar bugun atlanir
bool SpreadWaitOver(int k, double spr)
{
   if(g_firstTry[k] == 0) g_firstTry[k] = TimeCurrent();
   g_info[k] = "spread " + DoubleToString(spr, 2) + " $ > " + DoubleToString(InpMaxSpreadUSD, 2) + ", bekler";
   if(TimeCurrent() - g_firstTry[k] > 15 * 60) { g_info[k] = "spread y{u}ksek kald{i}, bug{u}n yok"; return true; }
   return false;
}

void EdgeLondon(int sm)
{
   if(!InpUseLondon || g_done[1]) return;
   int sEval = SessOf(InpLonStartNY + InpLonWindowMin) + 1;      // olcum mumu kapandiktan sonraki dakika
   if(sm < sEval) { g_info[1] = NYHM((InpLonStartNY + InpLonWindowMin) % 1440) + " NY bekler"; return; }
   if(sm > sEval + 15 && g_firstTry[1] == 0) { g_done[1] = true; g_info[1] = "bug{u}n ge{c} kal{i}nd{i}"; return; }
   int sa = BarAtOrAfter(SrvAtNY(InpLonStartNY), 300);
   int sb = BarAtOrAfter(SrvAtNY((InpLonStartNY + InpLonWindowMin) % 1440), 300);   // testteki gibi: 04:30 mumunun kapanisi
   if(sa < 0 || sb < 1 || sb > sa) { g_done[1] = true; g_info[1] = "veri yok, bug{u}n yok"; return; }
   double r = (iClose(_Symbol, PERIOD_M1, sb) / iOpen(_Symbol, PERIOD_M1, sa) - 1.0) * 100.0;
   if(MathAbs(r) <= InpLonThrPct)
   { g_done[1] = true; g_info[1] = "hareket %" + DoubleToString(r, 3) + ", i{s}lem yok"; return; }
   if(!CanEnter()) return;
   double spr;
   if(!SpreadOK(spr)) { if(SpreadWaitOver(1, spr)) g_done[1] = true; return; }
   double px = iClose(_Symbol, PERIOD_M1, 0);
   if(OpenEdge(1, r > 0 ? 1 : -1, px * InpLonStopPct / 100.0)) g_done[1] = true;
}

void EdgeWilliams(int sm)
{
   if(!InpUseWilliams || g_done[2]) return;
   if(!g_wilReady) { g_info[2] = "d{u}nk{u} aral{i}k yok"; return; }
   if(sm > SessOf(InpWilLastEntryNY)) { g_done[2] = true; g_info[2] = "bug{u}n k{i}r{i}l{i}m olmad{i}"; return; }
   double R = g_prevH - g_prevL;
   double up = g_dayOpen + InpWilK * R, dn = g_dayOpen - InpWilK * R;
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return;
   if(g_wilDir == 0)
   {
      if(tk.bid > up) g_wilDir = 1;
      else if(tk.bid < dn) g_wilDir = -1;
   }
   if(g_wilDir == 0) { g_info[2] = "AL > " + DoubleToString(up, 2) + " | SAT < " + DoubleToString(dn, 2); return; }
   if(!CanEnter()) return;
   double spr;
   if(!SpreadOK(spr)) { if(SpreadWaitOver(2, spr)) g_done[2] = true; return; }
   if(OpenEdge(2, g_wilDir, R * InpWilStopX)) g_done[2] = true;
}

void EdgeAsia(int sm)
{
   if(!InpUseAsia || g_done[3]) return;
   int s0 = SessOf(InpAsiaNY);
   if(sm < s0) { g_info[3] = NYHM(InpAsiaNY) + " NY AL bekler"; return; }
   if(sm > s0 + 15 && g_firstTry[3] == 0) { g_done[3] = true; g_info[3] = "bug{u}n ge{c} kal{i}nd{i}"; return; }
   if(!CanEnter()) return;
   double spr;
   if(!SpreadOK(spr)) { if(SpreadWaitOver(3, spr)) g_done[3] = true; return; }
   double px = iClose(_Symbol, PERIOD_M1, 0);
   if(OpenEdge(3, 1, px * InpAsiaStopPct / 100.0)) g_done[3] = true;
}

// zaman cikislari: K1 NY 16:00, K2 NY 16:55, K3 180 dk; onceki gunden kalan her sey kapanir
void TimeExits(int sm)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      int k = EdgeOf(PositionGetInteger(POSITION_MAGIC));
      if(k == 0) continue;
      datetime pt = (datetime)PositionGetInteger(POSITION_TIME);
      bool stale = (TDStart(pt) != g_tdStart);
      bool due = false;
      string why = "";
      if(k == 1 && sm >= SessOf(InpLonExitNY) + 1)      { due = true; why = "NY " + NYHM(InpLonExitNY); }   // testte 16:00 mumunun kapanisi
      if(k == 2 && sm >= SessOf(InpWilExitNY))          { due = true; why = "NY " + NYHM(InpWilExitNY); }
      if(k == 3 && TimeCurrent() - pt >= InpAsiaHoldMin * 60) { due = true; why = IntegerToString(InpAsiaHoldMin) + " dk doldu"; }
      if(stale) { due = true; why = "onceki gunden kaldi"; }
      if(due) CloseEdge(k, why);
   }
}

// durum satiri: acik islem varsa onu, yoksa siradaki olayi (NY ve TR saati) gosterir
string TRAtNY(int nyMinute)
{
   return TimeToString(SrvAtNY(nyMinute) - (datetime)(InpServerGMTOffset * 3600) + 3 * 3600, TIME_MINUTES);
}

void AutoStatus(int sm)
{
   if(TimeCurrent() < g_errorUntil) return;
   if(g_userPaused) { SetStatus("Durduruldu (yeni i{s}lem yok)", CLR_ORANGE); return; }
   if(g_nearEnd) { SetStatus("Seans bitiyor: a{c}{i}k i{s}lem kapat{i}ld{i}, yeni i{s}lem yok", CLR_ORANGE); return; }
   if(DayStopped()) { SetStatus("G{u}n hedefi doldu: " + Money(g_dayPL, true) + ", yar{i}n devam", CLR_GREEN); return; }
   int nOpen = 0;
   double pl; int dir;
   for(int k = 1; k <= 3; k++) if(EdgePos(k, pl, dir) > 0) nOpen++;
   string wait = "";
   if(InpUseWilliams && !g_done[2] && g_wilReady) wait = "K2 k{i}r{i}l{i}m seviyesi";
   int best = 99999;
   int s1 = SessOf(InpLonStartNY + InpLonWindowMin) + 1;
   if(InpUseLondon && !g_done[1] && s1 >= sm && s1 - sm < best) best = s1 - sm;
   int s3 = SessOf(InpAsiaNY);
   if(InpUseAsia && !g_done[3] && s3 >= sm && s3 - sm < best) best = s3 - sm;
   string nxt = "";
   if(best < 99999)
   {
      if(InpUseLondon && !g_done[1] && s1 - sm == best)
         nxt = "K1 karar NY " + NYHM((InpLonStartNY + InpLonWindowMin) % 1440) + " (TR " + TRAtNY((InpLonStartNY + InpLonWindowMin) % 1440) + ")";
      else
         nxt = "K3 al{i}{s} NY " + NYHM(InpAsiaNY) + " (TR " + TRAtNY(InpAsiaNY) + ")";
   }
   if(nOpen > 0)
   {
      SetStatus(IntegerToString(nOpen) + " a{c}{i}k i{s}lem (stoplu)" + (nxt != "" ? ", sonra " + nxt : ""), CLR_BLUE);
      return;
   }
   if(wait != "" && nxt != "") { SetStatus("Bekliyor: " + wait + " / " + nxt, CLR_YELLOW); return; }
   if(wait != "") { SetStatus("Bekliyor: " + wait, CLR_YELLOW); return; }
   if(nxt != "") { SetStatus("Bekliyor: " + nxt, CLR_YELLOW); return; }
   SetStatus("Bug{u}n i{s}ler bitti, yeni g{u}n NY 17:00 (TR " + TRAtNY(1020) + ")", CLR_MUTED);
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
   ObjectSetInteger(0, n, OBJPROP_XSIZE, Px(w));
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

void PRow(string key, int x0, int y, string label)
{
   PText(key + "_l", x0 + 14, y, TR(label), CLR_MUTED, 9, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText(key + "_v", x0 + PNL_W - 14, y, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_RIGHT_UPPER);
}

void PSection(string key, int x0, int y, string title)
{
   PText(key, x0 + 14, y, TR(title), CLR_BLUE, 8, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PRect(key + "_ln", x0 + 14, y + 17, PNL_W - 28, 1, CLR_LINE, CLR_LINE);
}

void StyleChart()
{
   ChartSetInteger(0, CHART_MODE, CHART_CANDLES);
   ChartSetInteger(0, CHART_SHOW_GRID, false);
   ChartSetInteger(0, CHART_COLOR_BACKGROUND, C'13,16,24');
   ChartSetInteger(0, CHART_COLOR_FOREGROUND, C'140,150,170');
   ChartSetInteger(0, CHART_COLOR_GRID, C'28,33,45');
   ChartSetInteger(0, CHART_COLOR_CHART_UP, C'38,200,140');
   ChartSetInteger(0, CHART_COLOR_CANDLE_BULL, C'38,200,140');
   ChartSetInteger(0, CHART_COLOR_CHART_DOWN, C'240,84,84');
   ChartSetInteger(0, CHART_COLOR_CANDLE_BEAR, C'240,84,84');
   ChartSetInteger(0, CHART_COLOR_CHART_LINE, C'90,150,255');
   ChartSetInteger(0, CHART_COLOR_BID, C'90,150,255');
   ChartSetInteger(0, CHART_COLOR_ASK, C'245,166,35');
   ChartSetInteger(0, CHART_SHOW_ASK_LINE, true);
   ChartSetInteger(0, CHART_SHIFT, true);
}

void UpdatePanel()
{
   if(!g_panelOn) return;
   PSetText("status", TR(g_status), g_statusClr);
   PSetText("dot", ShortToString(0x25CF), g_statusClr);
   double bal = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   PSetText("bal_v", Money(bal, false), CLR_TEXT);
   PSetText("eq_v", Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   PSetText("day_v", Money(g_dayPL, true), g_dayPL > 0 ? CLR_GREEN : (g_dayPL < 0 ? CLR_RED : CLR_MUTED));
   string tg = "-";
   if(InpDailyTarget > 0.0) tg = "+" + DoubleToString(InpDailyTarget, 0) + " $";
   PSetText("tgt_v", tg + " | %" + DoubleToString(InpRiskPct, 1) + " = " + Money(bal * InpRiskPct / 100.0, false), DayStopped() ? CLR_GREEN : CLR_TEXT);
   for(int k = 1; k <= 3; k++)
   {
      double pl; int dir;
      ulong t = EdgePos(k, pl, dir);
      string v = g_info[k];
      color cc = CLR_MUTED;
      if(t > 0)
      {
         string sd = (dir > 0) ? "AL" : "SAT";
         v = sd + TR(" a{c}{i}k ") + Money(pl, true);
         cc = pl >= 0.0 ? CLR_GREEN : CLR_RED;
      }
      else if(!g_done[k]) cc = CLR_YELLOW;
      bool on = (k == 1 && InpUseLondon) || (k == 2 && InpUseWilliams) || (k == 3 && InpUseAsia);
      if(!on) { v = "kapal{i}"; cc = CLR_MUTED; }
      PSetText("k" + IntegerToString(k) + "_v", TR(v), cc);
   }
   PSetText("hrs_v", NYText(TimeCurrent()) + " / " + TimeToString(TimeCurrent(), TIME_MINUTES) + " / " +
            TimeToString(TimeCurrent() - (datetime)(InpServerGMTOffset * 3600) + 3 * 3600, TIME_MINUTES), CLR_TEXT);
   PSetText("all_v", Money(g_allPL, true) + " (" + IntegerToString(g_allN) + TR(" i{s}lem)"), g_allPL >= 0 ? CLR_GREEN : CLR_RED);
   string pz = "DURDUR";
   if(g_userPaused) pz = TR("BA{S}LAT");
   ObjectSetString(0, PNL + "btnPause", OBJPROP_TEXT, pz);
   ChartRedraw(0);
}

void BuildPanel()
{
   long dpi = TerminalInfoInteger(TERMINAL_SCREEN_DPI);
   g_dpi = (dpi > 96) ? dpi / 96.0 : 1.0;
   ChartSetInteger(0, CHART_FOREGROUND, false);
   Comment("");
   int x = InpPanelX, y = InpPanelY;
   PRect("bg",  x, y, PNL_W, 396, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("ALTIN KIRILIM 200"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 65"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal", x, y + 104, "Bakiye");
   PRow("eq",  x, y + 125, "Varl{i}k");
   PRow("day", x, y + 146, "Bug{u}n kapanan");
   PRow("tgt", x, y + 167, "G{u}n hedefi | i{s}lem riski");

   PSection("s_edge", x, y + 195, "KENARLAR (NY SAAT{I})");
   PRow("k1", x, y + 219, "K1 London 04:30");
   PRow("k2", x, y + 240, "K2 K{i}r{i}l{i}m");
   PRow("k3", x, y + 261, "K3 Asya 18:30");

   PSection("s_day", x, y + 289, "SAAT / TOPLAM");
   PRow("hrs", x, y + 313, "NY / sunucu / TR");
   PRow("all", x, y + 334, "Toplam K/Z");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 360, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 360, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);
   g_panelOn = true;
   UpdatePanel();
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpRiskPct <= 0.0 || InpRiskPct > 50.0 || InpMaxMinLotRiskPct <= 0.0 || InpDailyTarget < 0.0 || InpDailyLossUSD < 0.0 || InpMaxSpreadUSD < 0.0 ||
      InpLonWindowMin < 1 || InpLonThrPct < 0.0 || InpLonStopPct <= 0.0 || InpWilK <= 0.0 || InpWilStopX <= 0.0 || InpAsiaHoldMin < 1 || InpAsiaStopPct <= 0.0 ||
      InpLonStartNY < 0 || InpLonStartNY > 1439 || InpLonExitNY < 0 || InpLonExitNY > 1439 || InpWilLastEntryNY < 0 || InpWilLastEntryNY > 1439 ||
      InpWilExitNY < 0 || InpWilExitNY > 1439 || InpAsiaNY < 0 || InpAsiaNY > 1439)
   {
      Print("Gecersiz ayar");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetDeviationInPoints(InpSlippagePoints);
   SetupFilling();
   if(InpStyleChart && MQLInfoInteger(MQL_TESTER) == 0) StyleChart();
   NewDay();
   UpdateAllPL(); g_allAt = TimeCurrent();
   SetStatus("Haz{i}r: NY " + NYText(TimeCurrent()), CLR_GREEN);
   if(InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0)) BuildPanel();
   EventSetTimer(1);
   Print("BTC_65_Altin_Kirilim_200 basladi: ", _Symbol, ", risk %", DoubleToString(InpRiskPct, 1), " / islem, gun hedefi +", DoubleToString(InpDailyTarget, 0),
         " $, NY saati ", NYText(TimeCurrent()), " (sunucu ", TimeToString(TimeCurrent(), TIME_MINUTES), ", UTC+", InpServerGMTOffset, "), kaldirac 1:",
         AccountInfoInteger(ACCOUNT_LEVERAGE));
   Print("K1 London momentum: NY ", NYHM(InpLonStartNY), " + ", InpLonWindowMin, " dk, esik %", DoubleToString(InpLonThrPct, 2), ", stop %",
         DoubleToString(InpLonStopPct, 2), ", kapanis NY ", NYHM(InpLonExitNY), " | K2 kirilim: acilis +- ", DoubleToString(InpWilK, 2),
         " x dunku aralik, stop ", DoubleToString(InpWilStopX, 2), " x, kapanis NY ", NYHM(InpWilExitNY), " | K3 Asya: NY ", NYHM(InpAsiaNY), " AL, ",
         InpAsiaHoldMin, " dk, stop %", DoubleToString(InpAsiaStopPct, 2));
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
   if(TDStart(now) != g_tdStart) NewDay();
   if(g_plDirty || now - g_plAt >= 10)
   {
      bool o1, o2, o3;
      UpdateDayPL(o1, o2, o3);
      g_plDirty = false; g_plAt = now;
   }
   int sm = SessMin(now);
   g_nearEnd = (InpCloseBeforeEndMin > 0 && MinToSessionEnd() <= InpCloseBeforeEndMin);
   if(g_nearEnd)
      for(int k = 1; k <= 3; k++) CloseEdge(k, "seans bitiyor");
   TimeExits(sm);
   EdgeLondon(sm);
   EdgeWilliams(sm);
   EdgeAsia(sm);
   AutoStatus(sm);
}

void OnTimer()
{
   if(!g_panelOn) return;
   if(TimeCurrent() - g_allAt >= 60) { UpdateAllPL(); g_allAt = TimeCurrent(); }
   UpdatePanel();
}

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD) { g_plDirty = true; g_allAt = 0; }
}

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id != CHARTEVENT_OBJECT_CLICK) return;
   if(sparam == PNL + "btnPause")
   {
      g_userPaused = !g_userPaused;
      ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
      Print(g_userPaused ? "Kullanici: yeni islemler durduruldu" : "Kullanici: yeni islemler baslatildi");
      if(!g_userPaused) SetStatus("Devam: NY " + NYText(TimeCurrent()), CLR_GREEN);
      UpdatePanel();
   }
   else if(sparam == PNL + "btnClose")
   {
      ObjectSetInteger(0, sparam, OBJPROP_STATE, false);
      bool yes = true;
      if(MQLInfoInteger(MQL_TESTER) == 0)
         yes = (MessageBox(TR("A{c}{i}k i{s}lemlerin hepsi kapat{i}ls{i}n m{i}? (Bot durur, BA{S}LAT ile devam eder)"), "Altin Kirilim 200",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(!yes) return;
      for(int k = 1; k <= 3; k++) CloseEdge(k, "kullanici");
      g_userPaused = true;
      SetStatus("Hepsi kapat{i}ld{i}, durduruldu", CLR_ORANGE);
      UpdatePanel();
   }
}
//+------------------------------------------------------------------+
