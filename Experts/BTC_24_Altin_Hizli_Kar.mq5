//+------------------------------------------------------------------+
//|                                  BTC_24_Altin_Hizli_Kar.mq5      |
//|   Altin (XAUUSD): kucuk kar al, gunde cok islem      SURUM 24    |
//+------------------------------------------------------------------+
//
// ISTEK (12 Aralik 2026): "Her islemde kar cok beklemesin".
// KURAL: pozisyon yoksa HEMEN girer (tek pozisyon), yon kapanmis H1 mumu
//  EMA(50) ustunde -> AL, altinda -> SAT (InpDirMode = momentum: son M1
//  mumunun yonu). Fiyat InpTPUSD (3 $) lehine gidince kar al, InpSLUSD
//  (6 $) aleyhine gidince stop. Lot, her islemde ~InpTradeProfitUSD
//  (100 $) brut kar olacak kadar (altinda 0.33 lot). InpMaxHoldMin > 0
//  ise islem en fazla o kadar dakika acik kalir (varsayilan kapali).
//  GUN: 05:00 sunucu (TR 08:00) baslar. Gun ici kar +InpDailyTarget
//  (200 $) olunca ya da kayip InpDailyLossUSD (200 $) olunca hepsi
//  kapanir, sabaha kadar islem yok. 20:45 sunucuda (TR 23:45) acik islem
//  kapanir. Gun icinde yatirilan / cekilen para hedefe sayilmaz.
//
// TEST (Tools/research/altin_hizli.py; XAUUSD 1 dk 2022-02 .. 2026-11,
//  her sabah 200 $; 3 yon x TP 1/2/3 $ x stop 1-2 kat x islem basi 50/100 $
//  x sure siniri 15/30 dk/yok = 108 ayar; secim 2022-2024'e gore):
//   108 ayarin 106'si 2022-2024'te ortalama gun EKSI. Sure siniri her
//   zaman sonucu kotulestirdi (daha cok islem = daha cok spread).
//   SECILEN (bu ayar): H1 trend, TP 3 $, stop 6 $, 0.33 lot, sure yok:
//    spread %0.01: +200 gun %39.7, 200 $ giden gun %56.1, ort. gun -6.9 $,
//      gunde 3.2 islem; 2022-24 +3.4 $/gun, 2025-26 -22.7 $/gun (TEST EKSI)
//    spread %0.005: ort. gun +2.2 $; spread %0.02: -24.6 $.
//    1-10 Aralik 2026 (gorulmemis): 8 gunun 1'inde +200, toplam -1 174 $.
//   rastgele yonle ayni ayar 2022-24'te +2.9 $/gun: yon katkisi yok.
//  KARSILASTIRMA surum 23 (tek islem, +200 hedef, TP ~4 $, ~1 saat):
//   gunlerin %50'si +200, ortalama gun ~0 $, 1-10 Aralik +12 $.
//   SURUM 23 BU SURUMDEN IYI. Bu surum istek uzerine yapildi.
//  Gecmis sonuc gelecegi garanti etmez. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Quick Profit Bot"
#property version   "24.00"

#include <Trade\Trade.mqh>

enum ENUM_YON
{
   YON_TREND    = 0,   // H1 trend (EMA)
   YON_MOMENTUM = 1    // Son M1 mumunun yonu
};

//--- Islem
input ENUM_YON        InpDirMode        = YON_TREND;  // Islem yonu
input double          InpTPUSD          = 3.0;        // Kar al: fiyat kac $ lehine giderse (altin 3 670 $'da ~%0.08)
input double          InpSLUSD          = 6.0;        // Stop: fiyat kac $ aleyhine giderse (0 = yok)
input double          InpTradeProfitUSD = 100.0;      // Her islemde brut kar $ (lot buna gore; altinda 0.33)
input double          InpLot            = 0.0;        // >0: sabit lot (InpTradeProfitUSD kullanilmaz)
input int             InpMaxHoldMin     = 0;          // Islem en fazla kac dakika acik kalir (0 = sinir yok; testte sinir kotulestirdi)
input double          InpDailyTarget    = 200.0;      // Gunluk kar hedefi $: olunca hepsi kapanir, sabaha kadar durur (0 = yok)
input double          InpDailyLossUSD   = 200.0;      // Gunluk zarar siniri $: olunca hepsi kapanir, sabaha kadar durur (0 = yok)
input int             InpDayStartHour   = 5;          // Gun baslangici, sunucu saati (5 = 08:00 TR)
input int             InpDayEndHour     = 20;         // Gun sonu, sunucu saati (20:45 = TR 23:45): acik islem kapanir
input int             InpDayEndMin      = 45;         // Gun sonu dakikasi
input bool            InpCloseAtDayStart = true;      // Yeni gunde acik islemi kapat
input ENUM_TIMEFRAMES InpTrendTF        = PERIOD_H1;  // Trend zaman dilimi
input int             InpTrendEMA       = 50;         // Trend EMA periyodu
input double          InpMaxCostPct     = 0.020;      // Maks. spread % (%0.02 = 3 670 $'da 0.73 $; 0 = sinir yok)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261252;   // Magic
input string          InpComment        = "XAU-HZ";   // Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi

CTrade   trade;
int      g_emaHandle  = INVALID_HANDLE;
double   g_trendEma   = 0.0;
int      g_regime     = 0;
datetime g_errorUntil = 0;
datetime g_lastTry    = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
datetime g_dayKey     = 0;
double   g_dayEq      = 0.0;      // 0 = yeni gun, pozisyon kapaninca kaydedilecek
bool     g_targetHit  = false;
double   g_deps       = 0.0;      // bugun yatirilan(+)/cekilen(-) para
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0;
datetime g_statsAt = 0;

const string PNL = "XHPNL_";
#define PNL_W 290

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
color  CLR_SLOT    = C'40,47,64';

double g_dpi        = 1.0;
bool   g_panelOn    = false;
bool   g_userPaused = false;
color  g_statusClr  = C'125,135,158';

// Turkce karakterler: dosya ASCII kalsin diye kod ile uretilir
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

// Sol etiket + sag deger satiri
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



//+------------------------------------------------------------------+
//| Temel yardimcilar                                                  |
//+------------------------------------------------------------------+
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

double NormLot(double lot)
{
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   lot = MathFloor(lot / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   return NormalizeDouble(lot, LotDigits(step));
}

// Lot: InpLot > 0 ise sabit; yoksa kar alda ~InpTradeProfitUSD brut kar olacak kadar
double CalcLot()
{
   if(InpLot > 0.0) return NormLot(InpLot);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv <= 0.0 || ts <= 0.0) return NormLot(0.01);
   double vpl = tv / ts;                                    // 1 lotta fiyat 1 $ oynarsa $
   return NormLot(InpTradeProfitUSD / (InpTPUSD * vpl));
}

// Maliyet: spread + komisyon, fiyatin %'si
double CostPct(double bid, double ask)
{
   if(bid <= 0.0) return 999.0;
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   if(contract <= 0.0) contract = 1.0;
   return ((ask - bid) / bid) * 100.0;
}

string TfName(ENUM_TIMEFRAMES tf)
{
   string t = EnumToString(tf);
   if(StringFind(t, "PERIOD_") == 0) t = StringSubstr(t, 7);
   return t;
}

//+------------------------------------------------------------------+
//| Yon                                                                |
//+------------------------------------------------------------------+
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

int LastM1Dir()
{
   double c1 = iClose(_Symbol, PERIOD_M1, 1), c2 = iClose(_Symbol, PERIOD_M1, 2);
   if(c1 <= 0.0 || c2 <= 0.0) return 0;
   return (c1 > c2) ? 1 : ((c1 < c2) ? -1 : 0);
}

int Direction()
{
   if(InpDirMode == YON_MOMENTUM) return LastM1Dir();
   if(!UpdateRegime()) return 0;
   return g_regime;
}

//+------------------------------------------------------------------+
//| Gun ve hedef                                                       |
//+------------------------------------------------------------------+
string GvName(string k) { return "BTC24_" + k + "_" + _Symbol + "_" + IntegerToString((long)InpMagic); }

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

// Islem istatistikleri ve bugunku para yatirma/cekme (hedef hesabina katilmaz)
void UpdateStats(bool force)
{
   if(!force && TimeCurrent() - g_statsAt < 5) return;
   g_statsAt = TimeCurrent();
   double all = 0, today = 0, deps = 0; int n = 0, w = 0, nt = 0;
   if(HistorySelect(0, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         datetime dt = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
         if(HistoryDealGetInteger(d, DEAL_TYPE) == DEAL_TYPE_BALANCE)
         {
            if(g_dayKey > 0 && dt >= g_dayKey) deps += HistoryDealGetDouble(d, DEAL_PROFIT);
            continue;
         }
         if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         all += p; n++; if(p > 0.0) w++;
         if(g_dayKey > 0 && dt >= g_dayKey) { today += p; nt++; }
      }
   }
   g_allPL = all; g_allTrades = n; g_allWins = w; g_todayPL = today; g_todayTrades = nt; g_deps = deps;
}

// yeni gun mu? (yeniden baslatmada gun bilgisi korunur)
void DayCheck()
{
   datetime k = DayKeyNow();
   if(k != g_dayKey)
   {
      if(g_dayKey == 0 && GlobalVariableCheck(GvName("D")) && (datetime)(long)GlobalVariableGet(GvName("D")) == k)
      {
         g_dayKey = k;
         g_dayEq = GlobalVariableGet(GvName("E"));
         g_targetHit = GlobalVariableCheck(GvName("H")) && GlobalVariableGet(GvName("H")) > 0.5;
      }
      else
      {
         bool first = (g_dayKey == 0);
         g_dayKey = k;
         if(!first && InpCloseAtDayStart) CloseAllOurs();       // test gibi: gun sonunda acik islem kapanir
         g_dayEq = 0.0; g_targetHit = false;
         GlobalVariableSet(GvName("D"), (double)(long)k);
         GlobalVariableSet(GvName("H"), 0.0);
      }
      UpdateStats(true);
   }
   if(g_dayEq <= 0.0)                                          // gun basi varligi: pozisyon yokken kaydet
   {
      ulong t;
      if(OurPosition(t) != 0) return;
      g_dayEq = AccountInfoDouble(ACCOUNT_EQUITY);
      UpdateStats(true);
      g_dayEq -= g_deps;                                       // bugun yatirilan para hedefe sayilmaz
      GlobalVariableSet(GvName("E"), g_dayEq);
      Print("Yeni gun: baslangic varligi ", DoubleToString(g_dayEq, 2), " hedef +", DoubleToString(InpDailyTarget, 2));
   }
}

double DayGain() { return (g_dayEq > 0.0) ? AccountInfoDouble(ACCOUNT_EQUITY) - g_dayEq - g_deps : 0.0; }

void CheckTarget()
{
   if(InpDailyTarget <= 0.0 || g_targetHit || g_dayEq <= 0.0) return;
   if(DayGain() < InpDailyTarget) return;
   UpdateStats(true);                                          // para yatirma mi, kar mi? tekrar bak
   double gain = DayGain();
   if(gain < InpDailyTarget) return;
   CloseAllOurs();
   g_targetHit = true;
   GlobalVariableSet(GvName("H"), 1.0);
   Print("GUNLUK HEDEF TAMAM: +", DoubleToString(gain, 2), " $. Pozisyon kapandi, sabaha kadar islem yok.");
   SetStatus("G{u}nl{u}k hedef tamam, sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_GREEN);
}

// Gunluk zarar siniri
void CheckLoss()
{
   if(InpDailyLossUSD <= 0.0 || g_targetHit || g_dayEq <= 0.0) return;
   if(DayGain() > -InpDailyLossUSD) return;
   UpdateStats(true);
   double gain = DayGain();
   if(gain > -InpDailyLossUSD) return;
   CloseAllOurs();
   g_targetHit = true;                                         // bugun durdu (hedef ya da zarar siniri)
   GlobalVariableSet(GvName("H"), 1.0);
   Print("GUNLUK ZARAR SINIRI: ", DoubleToString(gain, 2), " $. Sabaha kadar islem yok.");
   SetStatus("G{u}nl{u}k zarar s{i}n{i}r{i}, sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_RED);
}

datetime DayEnd() { return g_dayKey + (datetime)(((InpDayEndHour * 60 + InpDayEndMin) - InpDayStartHour * 60) * 60); }

// Gun sonu: acik islem kapanir, sabaha kadar yeni islem yok
bool DayEnded()
{
   if(g_dayKey == 0 || TimeCurrent() < DayEnd()) return false;
   ulong t;
   if(OurPosition(t) != 0) { CloseAllOurs(); Print("Gun sonu: acik islem kapatildi"); }
   if(!g_targetHit) SetStatus("G{u}n sonu, sabah " + IntegerToString(InpDayStartHour) + ":00 (sunucu) devam", CLR_MUTED);
   return true;
}

// Sure siniri: islem InpMaxHoldMin dakikadan uzun acik kaldiysa kapat
void CheckHold()
{
   if(InpMaxHoldMin <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt == 0 || !IsOurs()) continue;
      if(TimeCurrent() - (datetime)PositionGetInteger(POSITION_TIME) >= InpMaxHoldMin * 60)
      {
         if(trade.PositionClose(tt)) Print("Sure siniri (", InpMaxHoldMin, " dk): islem kapatildi");
      }
   }
}

//+------------------------------------------------------------------+
//| Islem                                                              |
//+------------------------------------------------------------------+
bool TradingAllowed()
{
   if(MQLInfoInteger(MQL_TESTER) != 0) return true;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return false; }
   return true;
}

bool OpenTrade(int dir)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   bool   isBuy = (dir > 0);
   double price = isBuy ? tk.ask : tk.bid;

   double cost = CostPct(tk.bid, tk.ask);
   if(InpMaxCostPct > 0.0 && cost > InpMaxCostPct)
   {
      SetStatus("Spread y{u}ksek: %" + DoubleToString(cost, 3) + " > %" + DoubleToString(InpMaxCostPct, 3), CLR_ORANGE);
      return false;
   }
   long tm = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE);
   if(tm == SYMBOL_TRADE_MODE_DISABLED || tm == SYMBOL_TRADE_MODE_CLOSEONLY ||
      (isBuy && tm == SYMBOL_TRADE_MODE_SHORTONLY) || (!isBuy && tm == SYMBOL_TRADE_MODE_LONGONLY))
   { SetStatus("Sembolde i{s}lem kapal{i}", CLR_RED); return false; }

   // TP / SL fiyatin hareketine gore (testteki gibi): BUY bid +TP'ye, SELL ask -TP'ye gelince kapanir
   double minD = StopsDistance();
   double tpD = MathMax(InpTPUSD, minD);
   double tp = NormalizePrice(isBuy ? tk.bid + tpD : tk.ask - tpD);
   double sl = 0.0;
   if(InpSLUSD > 0.0)
   {
      double slD = MathMax(InpSLUSD, minD);
      sl = NormalizePrice(isBuy ? tk.bid - slD : tk.ask + slD);
   }
   double lot = CalcLot();

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   { SetStatus("Yetersiz teminat (" + DoubleToString(lot, 2) + " lot)", CLR_RED); g_errorUntil = TimeCurrent() + 30; return false; }

   trade.SetExpertMagicNumber(InpMagic);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print(isBuy ? "BUY " : "SELL ", DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " TP ", DoubleToString(tp, _Digits), " SL ", (sl > 0.0 ? DoubleToString(sl, _Digits) : "yok"));
      SetStatus(isBuy ? "LONG a{c}{i}k, kar al bekleniyor" : "SHORT a{c}{i}k, kar al bekleniyor", CLR_GREEN);
      g_statsAt = 0;
      return true;
   }
   Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " tp=", DoubleToString(tp, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + 5;
   return false;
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
   PRect("bg",  x, y, PNL_W, 579, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("ALTIN HIZLI KAR"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 24"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye");
   PRow("eq",   x, y + 125, "Varl{i}k");
   PRow("lev",  x, y + 146, "Algo Trading");
   PRow("lot",  x, y + 167, "Lot / kar al / stop (fiyat)");

   PSection("s_day", x, y + 195, "BUG{U}N (" + IntegerToString((InpDayStartHour + 3) % 24) + ":00 TR'den beri)");
   PRow("deq",  x, y + 219, "G{u}n ba{s}{i} varl{i}k");
   PRow("dpl",  x, y + 240, "Bug{u}n K/Z / hedef");
   PRow("left", x, y + 261, "Hedefe kalan");
   PRow("dcnt", x, y + 282, "Kapanan i{s}lem (bug{u}n)");

   PSection("s_pos", x, y + 310, "POZ{I}SYON");
   PRow("dir",  x, y + 334, "Y{o}n / lot");
   PRow("ent",  x, y + 355, "Giri{s} / kar al");
   PRow("flt",  x, y + 376, "Anl{i}k K/Z");

   PSection("s_mkt", x, y + 404, "P{I}YASA");
   PRow("cost", x, y + 428, "Spread / limit");
   PRow("reg",  x, y + 449, TfName(InpTrendTF) + " trend (EMA" + IntegerToString(InpTrendEMA) + ")");
   PRow("m1",   x, y + 470, "Son M1 mumu");

   PSection("s_st", x, y + 498, "SONU{C}LAR");
   PRow("all",  x, y + 522, "Toplam K/Z (i{s}lem, kazan{c})");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 545, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 545, bw, 26, TR("KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

void UpdatePanel()
{
   UpdateStats(false);
   if(!g_panelOn) return;

   ulong ticket;
   int pos = OurPosition(ticket);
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
   bool algoOn = TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) != 0 && MQLInfoInteger(MQL_TRADE_ALLOWED) != 0;
   PSetText("lev_v", algoOn ? TR("A{C}IK") : TR("KAPALI - d{u}{g}meye bas"), algoOn ? CLR_GREEN : CLR_RED);
   PSetText("lot_v", DoubleToString(CalcLot(), 2) + " / " + DoubleToString(InpTPUSD, 2) + " $ / " +
            (InpSLUSD > 0.0 ? DoubleToString(InpSLUSD, 2) + " $" : "yok"), CLR_TEXT);

   double gain = DayGain();
   PSetText("deq_v", g_dayEq > 0.0 ? Money(g_dayEq, false) : "-", CLR_TEXT);
   PSetText("dpl_v", Money(gain, true) + " / " + (InpDailyTarget > 0.0 ? Money(InpDailyTarget, true) : "yok"),
            gain > 0 ? CLR_GREEN : (gain < 0 ? CLR_RED : CLR_TEXT));
   if(InpDailyTarget <= 0.0)  PSetText("left_v", "-", CLR_MUTED);
   else if(g_targetHit)       PSetText("left_v", gain >= InpDailyTarget * 0.98 ? TR("TAMAM - sabah devam") : TR("DURDU - sabah devam"), gain >= 0 ? CLR_GREEN : CLR_RED);
   else                       PSetText("left_v", Money(MathMax(0.0, InpDailyTarget - gain), false), CLR_YELLOW);
   PSetText("dcnt_v", IntegerToString(g_todayTrades) + "  (" + Money(g_todayPL, true) + ")",
            g_todayPL > 0 ? CLR_GREEN : (g_todayPL < 0 ? CLR_RED : CLR_TEXT));

   if(pos != 0 && PositionSelectByTicket(ticket))
   {
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double tp   = PositionGetDouble(POSITION_TP);
      double fl   = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      PSetText("dir_v", (pos > 0 ? ShortToString(0x25B2) + " LONG " : ShortToString(0x25BC) + " SHORT ") +
               DoubleToString(PositionGetDouble(POSITION_VOLUME), 2), pos > 0 ? CLR_GREEN : CLR_RED);
      PSetText("ent_v", DoubleToString(open, _Digits) + " / " + (tp > 0.0 ? DoubleToString(tp, _Digits) : "-"), CLR_TEXT);
      PSetText("flt_v", Money(fl, true), fl > 0 ? CLR_GREEN : (fl < 0 ? CLR_RED : CLR_TEXT));
   }
   else
   {
      PSetText("dir_v", "Yok", CLR_MUTED);
      PSetText("ent_v", "-", CLR_MUTED);
      PSetText("flt_v", "-", CLR_MUTED);
   }

   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);
   string used = (InpDirMode == YON_TREND) ? TR("  (kullan{i}l{i}yor)") : "";
   if(g_regime > 0)      PSetText("reg_v", ShortToString(0x25B2) + TR(" YUKARI") + used, CLR_GREEN);
   else if(g_regime < 0) PSetText("reg_v", ShortToString(0x25BC) + TR(" A{S}A{G}I") + used, CLR_RED);
   else                  PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   int m1 = LastM1Dir();
   string used2 = (InpDirMode == YON_MOMENTUM) ? TR("  (kullan{i}l{i}yor)") : "";
   PSetText("m1_v", (m1 > 0 ? ShortToString(0x25B2) + TR(" YUKARI") : (m1 < 0 ? ShortToString(0x25BC) + TR(" A{S}A{G}I") : "-")) + used2,
            m1 > 0 ? CLR_GREEN : (m1 < 0 ? CLR_RED : CLR_MUTED));

   string wr = (g_allTrades > 0) ? ("%" + DoubleToString(100.0 * g_allWins / g_allTrades, 0)) : "-";
   PSetText("all_v", Money(g_allPL, true) + "  (" + IntegerToString(g_allTrades) + ", " + wr + ")",
            g_allPL > 0 ? CLR_GREEN : (g_allPL < 0 ? CLR_RED : CLR_TEXT));

   string bn = PNL + "btnPause";
   ObjectSetString(0, bn, OBJPROP_TEXT, g_userPaused ? TR("BA{S}LAT") : "DURDUR");
   ObjectSetInteger(0, bn, OBJPROP_BGCOLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
   ObjectSetInteger(0, bn, OBJPROP_BORDER_COLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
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
         yes = (MessageBox(TR("Botun a{c}{i}k pozisyonu kapat{i}ls{i}n m{i}? (Bot durmaz; durdurmak i{c}in DURDUR)"), "Altin Hizli Kar",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes) { CloseAllOurs(); Print("Kullanici: pozisyon kapatildi"); }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpLot < 0.0 || (InpLot == 0.0 && InpTradeProfitUSD <= 0.0) || InpTPUSD <= 0.0 || InpSLUSD < 0.0 || InpMaxHoldMin < 0 ||
      InpDailyLossUSD < 0.0 || InpDayStartHour < 0 || InpDayStartHour > 23 || InpTrendEMA < 2 || InpDayEndMin < 0 || InpDayEndMin > 59 ||
      InpDayEndHour > 23 || InpDayEndHour * 60 + InpDayEndMin <= InpDayStartHour * 60)
   {
      Print("BTC_24_Altin_Hizli_Kar: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   g_emaHandle = iMA(_Symbol, InpTrendTF, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(g_emaHandle == INVALID_HANDLE)
   {
      Print("BTC_24_Altin_Hizli_Kar: EMA olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }
   UpdateRegime();
   DayCheck();
   SetStatus("Haz{i}r", CLR_MUTED);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_24_Altin_Hizli_Kar basladi: ", _Symbol, " lot ", DoubleToString(CalcLot(), 2), " TP ", DoubleToString(InpTPUSD, 2),
         " $ SL ", DoubleToString(InpSLUSD, 2), " $ hedef +", DoubleToString(InpDailyTarget, 0), " zarar siniri -", DoubleToString(InpDailyLossUSD, 0),
         " sure siniri ", InpMaxHoldMin, " dk, kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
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
   if(g_regime == 0) UpdateRegime();
   DayCheck();
   CheckTarget();
   CheckLoss();
   DayEnded();
   CheckHold();
   UpdatePanel();
}

void OnTick()
{
   DayCheck();
   CheckTarget();
   CheckLoss();
   if(DayEnded()) return;
   CheckHold();
   if(g_targetHit || g_userPaused || g_dayEq <= 0.0) return;
   if(TimeCurrent() < g_errorUntil || TimeCurrent() == g_lastTry) return;
   ulong t;
   int pos = OurPosition(t);
   if(pos != 0)
   {
      SetStatus(pos > 0 ? "LONG a{c}{i}k, kar al bekleniyor" : "SHORT a{c}{i}k, kar al bekleniyor", CLR_GREEN);
      return;
   }
   int dir = Direction();
   if(dir == 0) { SetStatus("Y{o}n verisi bekleniyor", CLR_MUTED); return; }
   if(!TradingAllowed()) return;
   g_lastTry = TimeCurrent();
   OpenTrade(dir);
}
