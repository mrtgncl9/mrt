//+------------------------------------------------------------------+
//|                                     BTC_36_Altin_Trend_Kar.mq5   |
//|   Altin (XAUUSDm) cok islem, H1 trend yonunde            SURUM 36  |
//+------------------------------------------------------------------+
//
// ISTEK (14 Aralik 2026): "Altin acik bugun, altinda bol islemli saglam
//  kazanc veren bot".
// NASIL (surum 35 iskeleti, altin ayarlari): grafige eklenince HEMEN H1
//  trend (EMA50) yonunde girer, her islem kapaninca hemen yenisi (her islem
//  yine H1 trend yonunde). Islem basina +20 $ net hedef (spread dahil), stop
//  fiyatin %0.5'i (3 670 $'da ~18 $), lot stopta en fazla 20 $ gidecek kadar
//  (altinda 0.01 lot = 1 ons: ~18 $ risk). Gun -60 $ olunca durur (3 kayip),
//  +300 $ olunca durur. Islem saatleri TR 08:00 - 23:45 (sunucu 05:00 -
//  20:45); 23:45'te acik islem kapanir (altinin gunluk kapanisi, swap yok).
//  Hafta sonu altin kapali.
//
// TEST (Tools/research/altin_bol.py, altin_bol.csv; XAUUSD 1 dk 2022-01 ..
//  2026-12-10, hafta ici, 200 $ hesap; 120 ayar: H1 trend / tersi /
//  Bollinger ortaya donus / Bollinger kirilim, islem +10/20/40 $, stop
//  %0.1-0.5, gunluk zarar 30/60 $):
//   2022-24'te 120 ayarin 108'i EKSI. Gunde 10-35 islem acan ayarlarin
//   hepsi eksi (-3 .. -30 $/gun): altinda "bol islem" spread oder.
//   Iki donemde de arti 5 ayar var, hepsi gunde 1-3.5 islem.
//   BU AYAR (o 5'in en cok islem acani), spread %0.01 (~0.37 $):
//    gunde 3.5 islem, ortalama gun +0.44 $ (2022-24) / +1.60 $ (2025-26);
//    yillar 2022 +0.83, 2023 +0.29, 2024 +0.22, 2025 -0.15, 2026 +3.51 $.
//    Arti gun %51. En kotu gun ~-56 $. 1-10 Aralik 2026: -18 $.
//    Spread %0.006: +0.71 / +2.21 $; spread %0.02 (~0.73 $): -0.29 / -0.29 $.
//    1 ay (22 islem gunu) para cekmeden: 200 $ -> medyan 224 $, 57
//    baslangicin 6'sinda hesap islem acamaz hale gelir; 500 $ -> 0/57.
//   Karsilastirma: 2022-24'un en iyisi (+40 $, stop %0.3, gunluk -30 $)
//    2025-26'da -0.99 $/gun.
//  ORTALAMA GUN ~+1 $: GUNDE 300 $ YOK. Spread %0.02'yi gecerse eksi.
//  Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Trend"
#property version   "36.00"

#include <Trade\Trade.mqh>

//--- Hedef
input double          InpDailyTarget    = 300.0;      // Gunluk kar hedefi $: olunca o gun durur (hedefsiz: 100000)
input double          InpTradeTargetUSD = 20.0;       // Her islemin kar hedefi $ (net, spread dahil)
input double          InpTradeRiskUSD   = 20.0;       // Her islemde stopta en fazla giden $ (0 = kalan zarar hakki)
input int             InpMaxTrades      = 200;        // Gunde en fazla islem
input int             InpNextWaitMin    = 0;          // Islem kapaninca sinyal icin bekleme dk; sonra H1 trend yonunde (0 = hemen)
input double          InpDailyLossUSD   = 60.0;       // Gunluk zarar siniri $: bugun bu kadar gidince o gun durur
input double          InpStopPct        = 0.50;       // Stop mesafesi, fiyatin %'si (0.50 = altin 3 670 $'da ~18 $)
input double          InpRiskFrac       = 100.0;      // Kasanin yuzde kaci riske girer (100 = islem basi en fazla risk)
input double          InpRiskMaxUSD     = 200.0;      // Gunde en fazla bu kadar $ riske girer, fazlasi kasada kalir (0 = tum kasa)
input double          InpReserveUSD     = 3.0;        // Stop out'tan once stop calissin diye kasada kalan pay $
input int             InpWaitHours      = 0;          // Ilk islem: gun basindan kac saat sonra trend yonunde gir (0 = hemen, -1 = girme)
input int             InpDayStartHour   = 5;          // Gun baslangici, SUNUCU saati (Exness UTC: 5 = TR 08:00)
input int             InpEntryWindowMin = 0;          // Ilk islem en gec gun basindan kac dk sonra (0 = sinir yok, her saatte acar)
input int             InpDayEndHour     = 20;         // Gun sonu saati, SUNUCU (20 + dk 45 = TR 23:45 kapanir; -1 = yok, 24 saat)
input int             InpDayEndMin      = 45;         // Gun sonu dakikasi
//--- Sinyal (surum 7 ile ayni)
input ENUM_TIMEFRAMES InpSignalTF       = PERIOD_M15; // Sinyal zaman dilimi
input ENUM_TIMEFRAMES InpTrendTF        = PERIOD_H1;  // Trend zaman dilimi
input int             InpTrendEMA       = 50;         // Trend EMA periyodu
input int             InpDonchian       = 40;         // Kirilim penceresi (mum)
input double          InpBurstK         = 3.0;        // Hizli hareket esigi: son mum getirisi > K x (normal sapma)
input int             InpBurstDays      = 30;         // Normal sapma penceresi (gun)
//--- Maliyet
input double          InpMaxCostPct     = 0.025;      // Maks. maliyet % (spread+komisyon; %0.025 = 3 670 $'da 0.92 $). 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus, Raw/Zero hesap)
input double          InpMaxLot         = 5.0;        // Maksimum lot
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261330;   // Magic number
input string          InpComment        = "ALTIN-20"; // Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi
input bool            InpDrawLevels     = true;       // Tetik seviyelerini ciz

CTrade   trade;
int      g_emaHandle  = INVALID_HANDLE;
datetime g_lastBar    = 0;
double   g_trendEma   = 0.0;
int      g_regime     = 0;        // +1 yukari, -1 asagi, 0 yok
double   g_dHi = 0, g_dLo = 0;
double   g_bSd = 0.0, g_bRet = 0.0;
datetime g_dayKey     = 0;
double   g_dayEq      = 0.0;
bool     g_needEq     = false;    // gun basi varligi henuz alinmadi
bool     g_traded     = false;    // bugunun islemi acildi
bool     g_done       = false;    // bugun bitti (hedef / stop / elle)
datetime g_waitFrom   = 0;        // siradaki islem icin sinyal bu andan sonra aranir
int      g_dayTrades  = 0;        // bugun acilan islem
int      g_pendDir    = 0;
string   g_pendWhy    = "";
string   g_lastWhy    = "";
datetime g_errorUntil = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0;
datetime g_statsAt = 0;

const string PNL = "A36PNL_";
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

double g_dpi        = 1.0;
bool   g_panelOn    = false;
bool   g_userPaused = false;
color  g_statusClr  = C'125,135,158';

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

void SetStatus(string s, color c)
{
   g_status    = s;
   g_statusClr = c;
}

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

string Money(double v, bool sign)
{
   string s = DoubleToString(MathAbs(v), 2) + " $";
   if(v < 0.0)       return "-" + s;
   if(sign && v > 0) return "+" + s;
   return s;
}

bool IsOurs()
{
   return (PositionGetInteger(POSITION_MAGIC) == (long)InpMagic && PositionGetString(POSITION_SYMBOL) == _Symbol);
}

int OurPosition(ulong &ticket)
{
   ticket = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      ticket = t;
      return (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   }
   return 0;
}

string GvName(string k) { return "BTC36_" + k + "_" + _Symbol + "_" + IntegerToString((long)InpMagic); }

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

double LossPerLot(bool isBuy, double entry, double sl)
{
   double p = 0.0;
   ENUM_ORDER_TYPE ot = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(OrderCalcProfit(ot, _Symbol, 1.0, entry, sl, p)) return MathAbs(p) + InpCommissionLot;
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv > 0.0 && ts > 0.0) return MathAbs(entry - sl) / ts * tv + InpCommissionLot;
   return 0.0;
}

double CostPct(double bid, double ask)
{
   if(bid <= 0.0) return 999.0;
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   if(contract <= 0.0) contract = 1.0;
   return ((ask - bid) / bid + InpCommissionLot / (contract * bid)) * 100.0;
}

string TfName(ENUM_TIMEFRAMES tf)
{
   string t = EnumToString(tf);
   if(StringFind(t, "PERIOD_") == 0) t = StringSubstr(t, 7);
   return t;
}

bool UpdateRegime()
{
   double e[];
   ArraySetAsSeries(e, true);
   if(CopyBuffer(g_emaHandle, 0, 1, 1, e) < 1 || e[0] <= 0.0) return false;
   double cl = iClose(_Symbol, InpTrendTF, 1);
   if(cl <= 0.0) return false;
   g_trendEma = e[0];
   g_regime = (cl > e[0]) ? 1 : -1;
   return true;
}

void DrawLevel(string name, double price, color c, string label)
{
   if(!InpDrawLevels || price <= 0.0) return;
   string n = PNL + name;
   if(ObjectFind(0, n) < 0) ObjectCreate(0, n, OBJ_HLINE, 0, 0, price);
   ObjectSetDouble(0, n, OBJPROP_PRICE, price);
   ObjectSetInteger(0, n, OBJPROP_COLOR, c);
   ObjectSetInteger(0, n, OBJPROP_STYLE, STYLE_DOT);
   ObjectSetInteger(0, n, OBJPROP_WIDTH, 1);
   ObjectSetInteger(0, n, OBJPROP_BACK, true);
   ObjectSetInteger(0, n, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, n, OBJPROP_HIDDEN, true);
   ObjectSetString(0, n, OBJPROP_TOOLTIP, label);
}

bool UpdateBurst()
{
   int bpd = (int)(86400 / PeriodSeconds(InpSignalTF));
   int n = InpBurstDays * bpd;
   double cl[];
   ArraySetAsSeries(cl, false);                                  // eski -> yeni
   int got = CopyClose(_Symbol, InpSignalTF, 1, n + 1, cl);
   if(got < n / 2) return false;
   double sum = 0.0, sq = 0.0, last = 0.0;
   int m = 0;
   for(int i = 1; i < got; i++)
   {
      if(cl[i - 1] <= 0.0 || cl[i] <= 0.0) continue;
      double r = MathLog(cl[i] / cl[i - 1]);
      sum += r; sq += r * r; m++; last = r;
   }
   if(m < 30) return false;
   double mean = sum / m;
   double var  = (sq - m * mean * mean) / (m - 1);
   g_bSd  = (var > 0.0) ? MathSqrt(var) : 0.0;
   g_bRet = last;
   return (g_bSd > 0.0);
}

datetime DayKeyNow()
{
   long off = (long)InpDayStartHour * 3600;
   long t = (long)TimeCurrent() - off;
   if(t < 0) t = 0;
   return (datetime)(t / 86400 * 86400 + off);
}

void CloseAllOurs()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) trade.PositionClose(tt);
   }
}

double OurFloating()
{
   double f = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) f += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return f;
}

void UpdateStats()
{
   if(TimeCurrent() - g_statsAt < 10) return;
   g_statsAt = TimeCurrent();
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   dt.hour = 0; dt.min = 0; dt.sec = 0;
   datetime dayStart = StructToTime(dt);
   double all = 0, today = 0; int n = 0, w = 0, nt = 0;
   if(HistorySelect(0, TimeCurrent() + 60))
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
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         all += p; n++; if(p > 0.0) w++;
         if((datetime)HistoryDealGetInteger(d, DEAL_TIME) >= dayStart) { today += p; nt++; }
      }
   }
   g_allPL = all; g_allTrades = n; g_allWins = w; g_todayPL = today; g_todayTrades = nt;
}

//+------------------------------------------------------------------+
//| Yardimcilar                                                        |
//+------------------------------------------------------------------+

// Kapanmis sinyal mumu icin kirilim seviyeleri
bool ReadSignalBar()
{
   int ih = iHighest(_Symbol, InpSignalTF, MODE_HIGH, InpDonchian, 2);
   int il = iLowest(_Symbol, InpSignalTF, MODE_LOW, InpDonchian, 2);
   if(ih < 0 || il < 0) return false;
   g_dHi = iHigh(_Symbol, InpSignalTF, ih);
   g_dLo = iLow(_Symbol, InpSignalTF, il);
   return (g_dHi > 0.0 && g_dLo > 0.0);
}

bool TradingAllowed()
{
   if(MQLInfoInteger(MQL_TESTER) != 0) return true;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return false; }
   return true;
}

//+------------------------------------------------------------------+
//| Gun yonetimi                                                       |
//+------------------------------------------------------------------+
void SaveDay()
{
   GlobalVariableSet(GvName("D"), (double)(long)g_dayKey);
   GlobalVariableSet(GvName("E"), g_dayEq);
   GlobalVariableSet(GvName("T"), g_traded ? 1.0 : 0.0);
   GlobalVariableSet(GvName("H"), g_done ? 1.0 : 0.0);
   GlobalVariableSet(GvName("W"), (double)(long)g_waitFrom);
   GlobalVariableSet(GvName("N"), (double)g_dayTrades);
}

void DayCheck()
{
   datetime k = DayKeyNow();
   if(k == g_dayKey) return;
   if(g_dayKey == 0 && GlobalVariableCheck(GvName("D")) && (datetime)(long)GlobalVariableGet(GvName("D")) == k)
   {                                                    // ayni gun icinde yeniden baslatma: durumu geri yukle
      g_dayKey = k;
      g_dayEq  = GlobalVariableGet(GvName("E"));
      g_traded = GlobalVariableCheck(GvName("T")) && GlobalVariableGet(GvName("T")) > 0.5;
      g_done   = GlobalVariableCheck(GvName("H")) && GlobalVariableGet(GvName("H")) > 0.5;
      g_waitFrom  = GlobalVariableCheck(GvName("W")) ? (datetime)(long)GlobalVariableGet(GvName("W")) : k;
      g_dayTrades = GlobalVariableCheck(GvName("N")) ? (int)GlobalVariableGet(GvName("N")) : 0;
      g_needEq = (g_dayEq <= 0.0);
      return;
   }
   ulong t;
   if(OurPosition(t) != 0) { CloseAllOurs(); Print("Gun bitti: acik islem kapatildi"); }
   g_dayKey = k; g_traded = false; g_done = false; g_pendDir = 0; g_pendWhy = ""; g_lastWhy = "";
   g_waitFrom = k; g_dayTrades = 0;
   g_needEq = true; g_dayEq = 0.0;
   SaveDay();
}

// Gunun riske giren kasasi: varlik, InpRiskMaxUSD ile sinirli
double RiskBase(double eq)
{
   if(InpRiskMaxUSD > 0.0 && eq > InpRiskMaxUSD) return InpRiskMaxUSD;
   return eq;
}

double TheoryPct()
{
   double base = RiskBase((g_dayEq > 0.0) ? g_dayEq : AccountInfoDouble(ACCOUNT_EQUITY));
   if(InpTradeRiskUSD > 0.0 && base > InpTradeRiskUSD) base = InpTradeRiskUSD;
   double tt = MathMin(InpTradeTargetUSD, InpDailyTarget);
   if(base <= 0.0 || tt <= 0.0) return 0.0;
   return 100.0 * base / (base + tt);
}

// gun basi varligi: botun acik pozisyonu yokken alinir
void CaptureEq()
{
   if(!g_needEq) return;
   ulong t;
   if(OurPosition(t) != 0) { CloseAllOurs(); return; }
   g_dayEq = AccountInfoDouble(ACCOUNT_EQUITY);
   g_needEq = false;
   SaveDay();
   Print("Yeni gun: baslangic varligi ", DoubleToString(g_dayEq, 2), " $, hedef +", DoubleToString(InpDailyTarget, 2),
         " $, teorik sans %", DoubleToString(TheoryPct(), 0));
}


datetime WaitUntil()
{
   if(g_dayTrades > 0 && g_waitFrom > g_dayKey) return g_waitFrom + (datetime)(InpNextWaitMin * 60);
   return g_dayKey + (datetime)(InpWaitHours * 3600);
}
datetime EntryDeadline() { return g_dayKey + (datetime)(InpEntryWindowMin * 60); }
bool     FirstEntryOpen() { return (g_dayTrades > 0 || InpEntryWindowMin <= 0 || TimeCurrent() <= EntryDeadline()); }
datetime DayEnd() { return g_dayKey + (datetime)(((InpDayEndHour * 60 + InpDayEndMin) - InpDayStartHour * 60) * 60); }

// Gun sonu: acik islem kapanir, bugun yeni islem yok (testteki 20:45 sunucu = TR 23:45)
bool DayEndCheck()
{
   if(InpDayEndHour < 0 || g_dayKey == 0 || TimeCurrent() < DayEnd()) return false;   // -1: gun sonu yok, 24 saat
   ulong t;
   if(OurPosition(t) != 0)
   {
      CloseAllOurs();
      Print("Gun sonu (", TimeToString(DayEnd(), TIME_MINUTES), " sunucu): acik islem kapatildi");
   }
   if(!g_done)
   {
      g_done = true; g_pendDir = 0; SaveDay();
      double gain = AccountInfoDouble(ACCOUNT_EQUITY) - g_dayEq;
      SetStatus("G{u}n sonu " + Money(gain, true) + ", sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_MUTED);
   }
   return true;
}

//+------------------------------------------------------------------+
//| Islem emri                                                         |
//+------------------------------------------------------------------+
bool OpenBold(int dir)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   bool   isBuy = (dir > 0);
   double price = isBuy ? tk.ask : tk.bid;

   double cost = CostPct(tk.bid, tk.ask);
   if(InpMaxCostPct > 0.0 && cost > InpMaxCostPct)
   {
      SetStatus("Spread y{u}ksek: %" + DoubleToString(cost, 3) + " > %" + DoubleToString(InpMaxCostPct, 3) + ", bekleniyor", CLR_ORANGE);
      return false;
   }
   long tm = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE);
   if(tm == SYMBOL_TRADE_MODE_DISABLED || tm == SYMBOL_TRADE_MODE_CLOSEONLY ||
      (isBuy && tm == SYMBOL_TRADE_MODE_SHORTONLY) || (!isBuy && tm == SYMBOL_TRADE_MODE_LONGONLY))
   { SetStatus("Sembolde i{s}lem kapal{i}", CLR_RED); return false; }

   double eq   = AccountInfoDouble(ACCOUNT_EQUITY);
   double gainNow = eq - g_dayEq;
   double need = MathMin(InpTradeTargetUSD, InpDailyTarget - gainNow);
   if(need <= 0.0) return false;
   double riskMoney = (RiskBase(eq) - InpReserveUSD) * InpRiskFrac / 100.0;
   if(InpDailyLossUSD > 0.0 && riskMoney > InpDailyLossUSD + gainNow) riskMoney = InpDailyLossUSD + gainNow;   // kalan zarar hakki
   if(InpTradeRiskUSD > 0.0 && riskMoney > InpTradeRiskUSD) riskMoney = InpTradeRiskUSD;                        // islem basi risk
   if(riskMoney <= 0.0) { SetStatus("Kasa yetersiz", CLR_RED); return false; }

   double slDist = MathMax(price * InpStopPct / 100.0, StopsDistance() + (tk.ask - tk.bid));
   double sl = NormalizePrice(isBuy ? price - slDist : price + slDist);
   if(sl <= 0.0) return false;
   double lpl = LossPerLot(isBuy, price, sl);            // 1 lotta stoptaki kayip $
   if(lpl <= 0.0) { SetStatus("Lot hesaplanamad{i}", CLR_RED); return false; }

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   double lot = MathFloor(riskMoney / lpl / step + 1e-9) * step;
   if(lot > InpMaxLot) lot = MathFloor(InpMaxLot / step + 1e-9) * step;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   double margin = 0.0, freeM = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   if(lot >= vmin && OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin > 0.95 * freeM)
      lot = MathFloor(lot * 0.95 * freeM / margin / step + 1e-9) * step;   // teminata sigacak kadar
   lot = NormalizeDouble(lot, LotDigits(step));
   if(lot < vmin && vmin * lpl <= MathMax(riskMoney, (InpDailyLossUSD > 0.0 ? InpDailyLossUSD + gainNow : riskMoney)) &&
      vmin * lpl <= AccountInfoDouble(ACCOUNT_EQUITY) - InpReserveUSD)
      lot = NormalizeDouble(vmin, LotDigits(step));         // risk en kucuk lota yetmiyor ama kalan zarar hakki yetiyor: 0.01 ile ac
   if(lot < vmin)
   {
      if(InpDailyLossUSD > 0.0 && InpDailyLossUSD + gainNow < vmin * lpl)          // kalan zarar hakki en kucuk lota yetmiyor
      {
         g_done = true; g_pendDir = 0; SaveDay();
         Print("GUNLUK ZARAR SINIRI: kalan hak ", DoubleToString(InpDailyLossUSD + gainNow, 2), " $ en kucuk lota yetmiyor");
         SetStatus("Bug{u}n bitti " + Money(gainNow, true) + ", sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_RED);
         return false;
      }
      SetStatus("Kasa / teminat yetersiz (min lot)", CLR_RED); return false;
   }

   double vpp    = lpl / MathAbs(price - sl);            // 1 lotta 1 $ fiyat hareketi = vpp $
   double tpDist = MathMax(need / (lot * vpp), StopsDistance() + (tk.ask - tk.bid));
   double tp = NormalizePrice(isBuy ? price + tpDist : price - tpDist);

   trade.SetExpertMagicNumber(InpMagic);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print("ISLEM ", (isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " SL ", DoubleToString(sl, _Digits), " TP ", DoubleToString(tp, _Digits), " (", g_pendWhy, ")",
            " risk ", DoubleToString(lot * lpl, 2), " $ hedef +", DoubleToString(need, 2), " $");
      g_lastWhy = g_pendWhy;
      string pre = isBuy ? "ALI{S} a{c}{i}ld{i}: " : "SATI{S} a{c}{i}ld{i}: ";
      SetStatus(pre + "TP +" + DoubleToString(need, 0) + " $", CLR_GREEN);
      return true;
   }
   Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits), " tp=", DoubleToString(tp, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + ((rc == 10018) ? 300 : 5);   // 10018 = TRADE_RETCODE_MARKET_CLOSED: 5 dk sonra tekrar
   return false;
}

//+------------------------------------------------------------------+
//| Sinyal (surum 7): yeni sinyal mumunda                              |
//+------------------------------------------------------------------+
void OnNewBar()
{
   bool okS = ReadSignalBar();
   bool okR = UpdateRegime();
   bool okB = UpdateBurst();
   if(g_done || g_traded || g_needEq || g_pendDir != 0) return;
   if(iTime(_Symbol, InpSignalTF, 1) < g_dayKey) return;          // sadece bugunun mumlari
   if(!FirstEntryOpen()) return;                                  // ilk islem sadece sabah
   if(iTime(_Symbol, InpSignalTF, 1) + PeriodSeconds(InpSignalTF) <= g_waitFrom) return;   // onceki islem kapandiktan sonra kapanan mum
   double c1 = iClose(_Symbol, InpSignalTF, 1);
   int sig = 0; string why = "";
   if(okS && okR && g_regime > 0 && c1 > g_dHi)      { sig = 1;  why = "trend k{i}r{i}l{i}m{i}"; }
   else if(okS && okR && g_regime < 0 && c1 < g_dLo) { sig = -1; why = "trend k{i}r{i}l{i}m{i}"; }
   else if(okB && g_bRet > InpBurstK * g_bSd)        { sig = 1;  why = "h{i}zl{i} hareket"; }
   else if(okB && g_bRet < -InpBurstK * g_bSd)       { sig = -1; why = "h{i}zl{i} hareket"; }
   if(sig != 0) { g_pendDir = sig; g_pendWhy = why; }
}


//+------------------------------------------------------------------+
//| Panel                                                              |
//+------------------------------------------------------------------+
void UpdatePanel();   // ileri bildirim

void BuildPanel()
{
   long dpi = TerminalInfoInteger(TERMINAL_SCREEN_DPI);
   g_dpi = (dpi > 96) ? dpi / 96.0 : 1.0;
   ChartSetInteger(0, CHART_FOREGROUND, false);
   Comment("");

   int x = InpPanelX, y = InpPanelY;
   PRect("bg",  x, y, PNL_W, 590, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("ALTIN TREND KAR"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 36"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye");
   PRow("eq",   x, y + 125, "Varl{i}k");
   PRow("deq",  x, y + 146, "G{u}n ba{s}{i} varl{i}k");
   PRow("tgt",  x, y + 167, "Bug{u}n / hedef");

   PSection("s_pos", x, y + 195, "A{C}IK {I}{S}LEM");
   PRow("dir",  x, y + 219, "Y{o}n / lot");
   PRow("why",  x, y + 240, "Neden");
   PRow("ent",  x, y + 261, "Giri{s}");
   PRow("sltp", x, y + 282, "Stop / TP");
   PRow("flt",  x, y + 303, "Anl{i}k K/Z");

   PSection("s_mkt", x, y + 331, "P{I}YASA");
   PRow("cost", x, y + 355, "Spread / limit");
   PRow("reg",  x, y + 376, TfName(InpTrendTF) + " trend (EMA" + IntegerToString(InpTrendEMA) + ")");
   PRow("up",   x, y + 397, TfName(InpSignalTF) + " al{i}{s} / sat{i}{s} tetik");
   PRow("bst",  x, y + 418, "H{i}zl{i} hareket e{s}i{g}i");
   PRow("wait", x, y + 439, "Trend giri{s}i / g{u}n sonu");

   PSection("s_st", x, y + 467, "{S}ANS VE SONU{C}");
   PRow("odds", x, y + 491, "{I}{s}lem kar / stop {s}ans{i}");
   PRow("all",  x, y + 512, "Toplam K/Z (i{s}lem, kazan{c})");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 545, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 545, bw, 26, TR("{I}{S}LEM{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

string HM(datetime t) { return TimeToString(t, TIME_MINUTES); }

void UpdatePanel()
{
   UpdateStats();
   if(!g_panelOn) return;

   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   double eq  = AccountInfoDouble(ACCOUNT_EQUITY);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);

   string st = g_userPaused ? TR("Durduruldu (yeni i{s}lem yok)") : TR(g_status);
   color  sc = g_userPaused ? CLR_ORANGE : g_statusClr;
   PSetText("dot", ShortToString(0x25CF), sc);
   PSetText("status", st, sc);

   PSetText("bal_v", Money(bal, false), CLR_TEXT);
   PSetText("eq_v",  Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   PSetText("deq_v", g_dayEq > 0.0 ? Money(g_dayEq, false) : "-", CLR_TEXT);
   if(g_dayEq > 0.0)
   {
      double gain = eq - g_dayEq;
      PSetText("tgt_v", Money(gain, true) + " / " + Money(InpDailyTarget, false), gain >= InpDailyTarget * 0.98 ? CLR_GREEN : (gain >= 0 ? CLR_TEXT : CLR_RED));
   }
   else PSetText("tgt_v", "-", CLR_MUTED);

   ulong ticket;
   int pos = OurPosition(ticket);
   if(pos != 0 && PositionSelectByTicket(ticket))
   {
      double sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      double fl = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      PSetText("dir_v", (pos > 0 ? ShortToString(0x25B2) + TR(" ALI{S} ") : ShortToString(0x25BC) + TR(" SATI{S} ")) + DoubleToString(PositionGetDouble(POSITION_VOLUME), 2), pos > 0 ? CLR_GREEN : CLR_RED);
      PSetText("why_v", g_lastWhy != "" ? TR(g_lastWhy) : "-", CLR_TEXT);
      PSetText("ent_v", DoubleToString(PositionGetDouble(POSITION_PRICE_OPEN), _Digits), CLR_TEXT);
      PSetText("sltp_v", DoubleToString(sl, _Digits) + " / " + DoubleToString(tp, _Digits), CLR_TEXT);
      PSetText("flt_v", Money(fl, true), fl > 0 ? CLR_GREEN : (fl < 0 ? CLR_RED : CLR_TEXT));
   }
   else
   {
      string d = g_done ? TR("Bug{u}n bitti") : (g_pendDir != 0 ? TR("Giri{s} bekliyor") : TR("Sinyal bekleniyor"));
      PSetText("dir_v", d, g_done ? CLR_MUTED : CLR_YELLOW);
      PSetText("why_v", g_pendDir != 0 ? TR(g_pendWhy) : (g_lastWhy != "" ? TR(g_lastWhy) : "-"), CLR_MUTED);
      PSetText("ent_v", "-", CLR_MUTED);
      PSetText("sltp_v", "-", CLR_MUTED);
      PSetText("flt_v", "-", CLR_MUTED);
   }

   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);
   if(g_regime > 0)      PSetText("reg_v", ShortToString(0x25B2) + TR(" YUKARI"), CLR_GREEN);
   else if(g_regime < 0) PSetText("reg_v", ShortToString(0x25BC) + TR(" A{S}A{G}I"), CLR_RED);
   else                  PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   PSetText("up_v", (g_dHi > 0.0 ? DoubleToString(g_dHi, 2) : "-") + " / " + (g_dLo > 0.0 ? DoubleToString(g_dLo, 2) : "-"), CLR_TEXT);
   double c1p = iClose(_Symbol, InpSignalTF, 1);
   if(g_bSd > 0.0 && c1p > 0.0)
      PSetText("bst_v", ShortToString(0x00B1) + Money(c1p * (MathExp(InpBurstK * g_bSd) - 1.0), false) + "  (son " + Money(c1p * (MathExp(g_bRet) - 1.0), true) + ")",
               MathAbs(g_bRet) > InpBurstK * g_bSd ? CLR_YELLOW : CLR_TEXT);
   else PSetText("bst_v", "-", CLR_MUTED);
   if(InpWaitHours < 0 || g_dayKey == 0) PSetText("wait_v", TR("kapal{i}"), CLR_MUTED);
   else PSetText("wait_v", HM(WaitUntil()) + " / " + (InpDayEndHour >= 0 ? HM(DayEnd()) : TR("24 saat")) + TR(" (sunucu)"), TimeCurrent() >= WaitUntil() ? CLR_MUTED : CLR_TEXT);

   double th = TheoryPct();
   PSetText("odds_v", "~%" + DoubleToString(th, 0) + " / ~%" + DoubleToString(MathMax(0.0, 100.0 - th), 0) + "  (" + IntegerToString(g_dayTrades) + "/" + IntegerToString(InpMaxTrades) + TR(" i{s}lem)"), CLR_ORANGE);
   string wr = (g_allTrades > 0) ? ("%" + DoubleToString(100.0 * g_allWins / g_allTrades, 0)) : "-";
   PSetText("all_v", Money(g_allPL, true) + "  (" + IntegerToString(g_allTrades) + ", " + wr + ")",
            g_allPL > 0 ? CLR_GREEN : (g_allPL < 0 ? CLR_RED : CLR_TEXT));

   string bn = PNL + "btnPause";
   ObjectSetString(0, bn, OBJPROP_TEXT, g_userPaused ? TR("BA{S}LAT") : "DURDUR");
   ObjectSetInteger(0, bn, OBJPROP_BGCOLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
   ObjectSetInteger(0, bn, OBJPROP_BORDER_COLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);

   DrawLevel("lvl_up", g_dHi, C'38,200,140', "Alis tetik (trend YUKARI iken)");
   DrawLevel("lvl_lo", g_dLo, C'240,84,84', "Satis tetik (trend ASAGI iken)");
   ChartRedraw(0);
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
         yes = (MessageBox(TR("Bug{u}nk{u} i{s}lem kapat{i}ls{i}n m{i}? (Bug{u}n yeni i{s}lem a{c}{i}lmaz)"), "Altin Trend Kar",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes) { CloseAllOurs(); Print("Kullanici: islem kapatildi"); }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpDailyTarget <= 0.0 || InpStopPct <= 0.0 || InpRiskFrac <= 0.0 || InpRiskFrac > 100.0 || InpReserveUSD < 0.0 ||
      InpDayStartHour < 0 || InpDayStartHour > 23 || InpEntryWindowMin < 0 || InpEntryWindowMin > 1440 || InpRiskMaxUSD < 0.0 || InpTradeTargetUSD <= 0.0 || InpDailyLossUSD < 0.0 || InpTradeRiskUSD < 0.0 || InpMaxTrades < 1 || InpNextWaitMin < 0 || InpDayEndMin < 0 || InpDayEndMin > 59 ||
      (InpDayEndHour >= 0 && InpDayEndHour * 60 + InpDayEndMin <= InpDayStartHour * 60 + InpWaitHours * 60) || InpDayEndHour > 23 || InpDayEndHour < -1 || InpDonchian < 2 || InpTrendEMA < 2 || InpBurstK <= 0.0 || InpBurstDays < 2)
   {
      Print("BTC_36_Altin_Trend_Kar: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();
   g_emaHandle = iMA(_Symbol, InpTrendTF, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(g_emaHandle == INVALID_HANDLE)
   {
      Print("BTC_36_Altin_Trend_Kar: EMA olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }
   DayCheck();
   CaptureEq();
   ReadSignalBar(); UpdateRegime(); UpdateBurst();
   g_lastBar = iTime(_Symbol, InpSignalTF, 0);   // ilk sinyal icin sonraki mum kapanisini bekle
   if(g_done) SetStatus("Bug{u}n bitti, sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_MUTED);
   else       SetStatus("Sinyal bekleniyor", CLR_YELLOW);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_36_Altin_Trend_Kar basladi: ", _Symbol, " hedef +", DoubleToString(InpDailyTarget, 2), " $, islem +", DoubleToString(InpTradeTargetUSD, 0), " / -", DoubleToString(InpTradeRiskUSD, 0),
         " $, en fazla ", InpMaxTrades, " islem, stop %", DoubleToString(InpStopPct, 2), ", gunluk risk en fazla ", (InpRiskMaxUSD > 0.0 ? DoubleToString(InpRiskMaxUSD, 0) + " $" : "tum kasa"),
         ", gun ", InpDayStartHour, ":00-", InpDayEndHour, ":", IntegerToString(InpDayEndMin, 2, '0'), " (sunucu), kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_emaHandle != INVALID_HANDLE) IndicatorRelease(g_emaHandle);
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTimer()
{
   DayCheck();
   CaptureEq();
   DayEndCheck();
   if(g_dHi <= 0.0 || g_regime == 0) { ReadSignalBar(); UpdateRegime(); }
   UpdatePanel();
}

void OnTick()
{
   DayCheck();
   CaptureEq();
   if(DayEndCheck()) return;

   datetime bar = iTime(_Symbol, InpSignalTF, 0);
   if(bar != 0 && bar != g_lastBar) { g_lastBar = bar; OnNewBar(); }

   ulong t;
   int pos = OurPosition(t);
   if(pos != 0)
   {
      if(!g_traded) { g_traded = true; SaveDay(); }
      return;                                       // stop / TP isi yapar
   }
   if(g_traded && !g_done)
   {                                                // islem kapandi
      double gain = AccountInfoDouble(ACCOUNT_EQUITY) - g_dayEq;
      double eqNow = AccountInfoDouble(ACCOUNT_EQUITY);
      if(gain >= InpDailyTarget * 0.98)
      {
         g_done = true; SaveDay();
         Print("GUNLUK HEDEF TAMAM: ", DoubleToString(gain, 2), " $ (", g_dayTrades, " islem)");
         SetStatus("HEDEF TAMAM " + Money(gain, true) + ", sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_GREEN);
      }
      else if((InpDailyLossUSD > 0.0 && gain <= -InpDailyLossUSD * 0.98) || eqNow <= InpReserveUSD + 5.0 || g_dayTrades >= InpMaxTrades)
      {
         g_done = true; SaveDay();
         Print(g_dayTrades >= InpMaxTrades ? "GUNLUK ISLEM SAYISI DOLDU: " : "GUNLUK ZARAR SINIRI: ", DoubleToString(gain, 2), " $ (", g_dayTrades, " islem)");
         SetStatus("Bug{u}n bitti " + Money(gain, true) + " (" + IntegerToString(g_dayTrades) + " i{s}lem), sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_RED);
      }
      else
      {                                             // siradaki islem: kapanistan sonraki ilk sinyal ya da 3 saat sonra trend
         g_traded = false; g_pendDir = 0; g_pendWhy = ""; g_waitFrom = TimeCurrent(); SaveDay();
         Print("Islem kapandi, bugun ", DoubleToString(gain, 2), " $; siradaki sinyal bekleniyor");
         SetStatus("Bug{u}n " + Money(gain, true) + ", s{i}radaki i{s}lem bekleniyor", gain >= 0 ? CLR_GREEN : CLR_ORANGE);
      }
   }
   if(g_done || g_needEq || g_userPaused || g_dayEq <= 0.0) return;

   if(!FirstEntryOpen())
   {                                                // gec eklendi: gece ilk islem yok, ertesi sabah
      g_pendDir = 0; g_pendWhy = "";
      SetStatus("Giri{s} saati ge{c}ti (" + HM(EntryDeadline()) + "), yar{i}n " + HM(g_dayKey + 86400) + " (sunucu)", CLR_MUTED);
      return;
   }
   if(g_pendDir == 0 && InpWaitHours >= 0 && TimeCurrent() >= WaitUntil())
   {
      if(UpdateRegime() && g_regime != 0) { g_pendDir = g_regime; g_pendWhy = "sinyal yok, trend y{o}n{u}"; }
   }
   if(g_pendDir == 0)
   {
      SetStatus("Sinyal bekleniyor, en ge{c} " + HM(WaitUntil()), CLR_YELLOW);
      return;
   }
   if(TimeCurrent() < g_errorUntil || !TradingAllowed()) return;
   MqlTick lt;
   if(SymbolInfoTick(_Symbol, lt) && TimeCurrent() - lt.time > 120)
   { SetStatus("Piyasa kapal{i} (son fiyat " + HM(lt.time) + ")", CLR_MUTED); return; }   // hafta sonu / gunluk ara
   int dir = g_pendDir;
   if(UpdateRegime() && g_regime != 0 && g_regime != dir) { dir = g_regime; g_pendWhy = "H1 trend y{o}n{u}"; }   // her islem H1 trend yonunde
   if(OpenBold(dir)) { g_pendDir = 0; g_traded = true; g_dayTrades++; SaveDay(); }
}
