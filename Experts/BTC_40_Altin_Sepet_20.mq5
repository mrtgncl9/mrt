//+------------------------------------------------------------------+
//|                                       BTC_40_Altin_Sepet_20.mq5  |
//|   Altin 0.03 lot x 10 islem, SEPET toplam +20 $ kapat   SURUM 40  |
//+------------------------------------------------------------------+
//
// ISTEK (14 Aralik 2026): "0.03 lotla gidecek, actigi 10 islemin toplam
//  kari 20 dolara ulasinca kapanacak".
// NASIL: her islem 0.03 lot, ayni anda en fazla 10. Acik islemlerin TOPLAM
//  kar/zarari (spread dahil) +20 $ olunca HEPSI kapanir (sepet), sonra yeni
//  sepet. Tek islemde TP yok; her islemde sadece acil stop (100 $, ~33 $
//  fiyat; gunluk zarar siniri once calisir). Acilis (InpOpenMode):
//   KADEMELI (varsayilan, testte secilen): her yeni 1 dk mumda mikro sinyal
//    yonunde 1 islem ekler (varsayilan sinyal: son 5 dk yonu).
//   HEPSI: sepet bosken sinyal yonunde 10 islemi birden acar (0.30 lot).
//  Sepet stopu (InpBasketStopUSD) varsayilan yok. Gunun kapanan + acik
//  kar/zarari -60 $ ya da +300 $ olunca hepsini kapatir, o gun biter.
//  TR 08:00 - 23:45 (sunucu 05:00 - 20:45). HEDGE hesap. Eklenince hemen.
//
// TEST (Tools/research/altin_sepet.py, altin_sepet.csv, altin_sepet.txt;
//  XAUUSD 1 dk 2022-01 .. 2026-12-10, hafta ici, spread %0.01: 10 x 0.03 lot
//  sepette ~11 $ spread, yani +20 $ net icin ~31 $ brut gerekir):
//   2 acilis x 7 sinyal x sepet stopu 20/40/60/100/yok x gun -60/-150:
//   2022-24'te 112 ayarin 112'si de EKSI (rastgele haric).
//   BU AYAR (2022-24'un en iyisi: kademeli, son 5 dk, sepet stopu yok,
//    gun -60 $): gunde ~2 sepet (hepsi +20 $ ile kapanir), ama gunlerin
//    %42-58'i -60 $ ile biter. Ortalama gun -17.37 $ (2022-24) /
//    -28.52 $ (2025-26). Yillar: 2022 -13.44, 2023 -14.67, 2024 -23.65,
//    2025 -31.47, 2026 -25.29 $. Spread %0.006'da bile -7.97 / -14.24 $.
//    1-10 Aralik 2026: 8 gunun 8'i eksi, toplam -441 $.
//    22 islem gunu para cekmeden: 200 $ -> 112 baslangicin 107'sinde kasa
//    erir; 1 000 $ -> 12/112 (medyan 505 $).
//   HEPSI (10'u birden), 5 dk + H1 trend, stop yok, gun -60: -27.47 /
//    -52.21 $/gun, gunlerin %88-93'u -60 $.
//   Karsilastirma: surum 36 +0.44 / +1.60 $/gun, surum 37 -1.41 / +3.18.
//  SURUM 36 / 37'DEN COK KOTU. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Micro"
#property version   "40.00"

#include <Trade\Trade.mqh>

enum ENUM_ACILIS
{
   ACILIS_KADEMELI = 0,   // Her yeni 1 dk mumda 1 islem ekle (testte secilen)
   ACILIS_HEPSI    = 1    // Sepet bosken 10 islemi birden ac
};

enum ENUM_MIKRO
{
   MIKRO_MOM15   = 0,   // Son 15 dk yonu (surum 37 secimi)
   MIKRO_MOM5    = 1,   // Son 5 dk yonu (surum 40 testte secilen)
   MIKRO_EMA     = 2,   // 1 dk EMA20 / EMA50 (surum 39 secimi)
   MIKRO_MOM5_H1 = 3,   // Son 5 dk yonu, H1 trendle ayniysa
   MIKRO_H1      = 4,   // H1 EMA50 trend yonu
   MIKRO_TERS15  = 5,   // Son 15 dk yonunun tersi
   MIKRO_TERS5   = 6    // Son 5 dk yonunun tersi
};

//--- Islem
input double          InpLot            = 0.03;       // Lot (her islem; altinda 0.01 = 1 ons)
input int             InpMaxOpen        = 10;         // Ayni anda en fazla acik islem (sepet)
input ENUM_ACILIS     InpOpenMode       = ACILIS_KADEMELI; // Acilis: her dakika 1 islem ekle / 10'unu birden ac
input double          InpBasketTargetUSD = 20.0;      // SEPET: acik islemlerin TOPLAM kari bu kadar olunca hepsi kapanir ($, spread dahil)
input double          InpBasketStopUSD  = 0.0;        // SEPET: toplam zarar bu kadar olunca hepsi kapanir (0 = yok, gunluk zarar siniri calisir)
input double          InpTradeTargetUSD = 0.0;        // Tek islem TP $ (0 = yok, sepet hedefi kullanilir)
input double          InpTradeStopUSD   = 100.0;      // Tek islem acil stop $ (0.03 lotta ~33 $ fiyat; gunluk zarar siniri once calisir; 0 = yok)
input int             InpMaxHoldMin     = 0;          // Her islem en gec kac dk sonra kapanir (0 = sure siniri yok; 10 dk testte cok kotu)
input ENUM_MIKRO      InpSignal         = MIKRO_MOM5; // Mikro sinyal (her 1 dk mum kapanisinda)
input int             InpEmaFast        = 20;         // EMA sinyali: hizli (1 dk)
input int             InpEmaSlow        = 50;         // EMA sinyali: yavas (1 dk)
input int             InpTrendEMA       = 50;         // H1 trend EMA periyodu
//--- Gun
input double          InpDailyTarget    = 300.0;      // Gun (gerceklesen + acik) bu kadar arti olunca hepsini kapatir, o gun durur
input double          InpDailyLossUSD   = 60.0;       // Gun bu kadar eksi olunca hepsini kapatir, o gun durur
input int             InpMaxTrades      = 300;        // Gunde en fazla islem
input int             InpDayStartHour   = 5;          // Gun baslangici, SUNUCU saati (Exness UTC: 5 = TR 08:00)
input int             InpDayEndHour     = 20;         // Gun sonu saati, SUNUCU (20 + dk 45 = TR 23:45 kapanir; -1 = yok, 24 saat)
input int             InpDayEndMin      = 45;         // Gun sonu dakikasi
//--- Maliyet
input double          InpMaxCostPct     = 0.025;      // Maks. maliyet % (spread+komisyon; %0.025 = 3 670 $'da 0.92 $). 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus, Raw/Zero hesap)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261370;   // Magic number
input string          InpComment        = "ALTIN-SEPET";// Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi

CTrade   trade;
int      g_h1Ema      = INVALID_HANDLE;
int      g_fastEma    = INVALID_HANDLE;
int      g_slowEma    = INVALID_HANDLE;
datetime g_lastBar    = 0;
bool     g_barReady   = false;    // bu mumda giris hakki var (mumda en fazla 1 islem)
int      g_sig        = 0;        // son kapanan 1 dk mumun sinyali
datetime g_sigAt      = 0;
int      g_regime     = 0;        // H1 trend +1 / -1
datetime g_dayKey     = 0;
bool     g_done       = false;    // bugun bitti (hedef / zarar siniri / gun sonu)
int      g_dayTrades  = 0;
datetime g_errorUntil = 0;
datetime g_closeTry   = 0;
datetime g_expTry     = 0;
int      g_expired    = 0;        // bugun 10 dk dolunca kapanan
int      g_oldestMin  = -1;       // en eski acik islemin dakikasi
int      g_baskets    = 0;        // bugun kapanan sepet
int      g_basketWins = 0;        // bugun hedefle kapanan sepet
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_realToday  = 0.0;      // bugun kapanan islemlerin kari
datetime g_realAt     = 0;
bool     g_histDirty  = true;
double   g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0, g_todayWins = 0;
datetime g_statsAt = 0;

double   g_flt        = 0.0;      // botun acik islemlerinin anlik kar/zarari
string   g_doneWhy    = "";
color    g_doneClr    = C'125,135,158';

const string PNL = "A40PNL_";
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

// botun acik islemleri: sayi, alis / satis, toplam lot, acik kar/zarar
int OurCount(int &nBuy, int &nSell, double &vol, double &flt)
{
   nBuy = 0; nSell = 0; vol = 0.0; flt = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) nBuy++; else nSell++;
      vol += PositionGetDouble(POSITION_VOLUME);
      flt += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return nBuy + nSell;
}

string GvName(string k) { return "BTC40_" + k + "_" + _Symbol + "_" + IntegerToString((long)InpMagic); }
string HM(datetime t)   { return TimeToString(t, TIME_MINUTES); }
string TrHM(datetime t) { return TimeToString(t + (datetime)(3 * 3600), TIME_MINUTES); }   // Exness sunucu UTC, TR = UTC+3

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

// bu lotta 1.0 fiyat hareketi kac $
double ValuePerPrice(bool isBuy, double price, double lot)
{
   double p = 0.0;
   ENUM_ORDER_TYPE ot = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double move = isBuy ? price + 1.0 : price - 1.0;
   if(OrderCalcProfit(ot, _Symbol, lot, price, move, p) && p != 0.0) return MathAbs(p);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv > 0.0 && ts > 0.0) return lot * tv / ts;
   return 0.0;
}

double CostPct(double bid, double ask)
{
   if(bid <= 0.0) return 999.0;
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   if(contract <= 0.0) contract = 1.0;
   return ((ask - bid) / bid + InpCommissionLot / (contract * bid)) * 100.0;
}

bool TradingAllowed()
{
   if(MQLInfoInteger(MQL_TESTER) != 0) return true;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return false; }
   return true;
}

//+------------------------------------------------------------------+
//| Mikro sinyal (testteki ile ayni: kapanan 1 dk mumlardan)           |
//+------------------------------------------------------------------+
int Sgn(double x) { return (x > 0.0) ? 1 : ((x < 0.0) ? -1 : 0); }

bool UpdateRegime()
{
   double e[];
   ArraySetAsSeries(e, true);
   if(CopyBuffer(g_h1Ema, 0, 1, 1, e) < 1 || e[0] <= 0.0) return false;
   double cl = iClose(_Symbol, PERIOD_H1, 1);
   if(cl <= 0.0) return false;
   g_regime = (cl > e[0]) ? 1 : -1;
   return true;
}

int MikroSignal()
{
   double c1 = iClose(_Symbol, PERIOD_M1, 1);
   bool okR = UpdateRegime();
   if(c1 <= 0.0) return 0;
   if(InpSignal == MIKRO_MOM15) { double c = iClose(_Symbol, PERIOD_M1, 16); return (c > 0.0) ? Sgn(c1 - c) : 0; }
   if(InpSignal == MIKRO_MOM5)  { double c = iClose(_Symbol, PERIOD_M1, 6);  return (c > 0.0) ? Sgn(c1 - c) : 0; }
   if(InpSignal == MIKRO_TERS15) { double c = iClose(_Symbol, PERIOD_M1, 16); return (c > 0.0) ? -Sgn(c1 - c) : 0; }
   if(InpSignal == MIKRO_TERS5)  { double c = iClose(_Symbol, PERIOD_M1, 6);  return (c > 0.0) ? -Sgn(c1 - c) : 0; }
   if(InpSignal == MIKRO_EMA)
   {
      double f[], s[];
      ArraySetAsSeries(f, true);
      ArraySetAsSeries(s, true);
      if(CopyBuffer(g_fastEma, 0, 1, 1, f) < 1 || CopyBuffer(g_slowEma, 0, 1, 1, s) < 1) return 0;
      return Sgn(f[0] - s[0]);
   }
   if(InpSignal == MIKRO_H1) return okR ? g_regime : 0;
   double c5 = iClose(_Symbol, PERIOD_M1, 6);                    // MIKRO_MOM5_H1
   int m5 = (c5 > 0.0) ? Sgn(c1 - c5) : 0;
   return (okR && m5 == g_regime) ? m5 : 0;
}

string SignalName()
{
   if(InpSignal == MIKRO_MOM15) return "Son 15 dk y{o}n{u}";
   if(InpSignal == MIKRO_MOM5)  return "Son 5 dk y{o}n{u}";
   if(InpSignal == MIKRO_TERS15) return "Son 15 dk tersi";
   if(InpSignal == MIKRO_TERS5)  return "Son 5 dk tersi";
   if(InpSignal == MIKRO_EMA)   return "1 dk EMA" + IntegerToString(InpEmaFast) + " / EMA" + IntegerToString(InpEmaSlow);
   if(InpSignal == MIKRO_H1)    return "H1 trend (EMA" + IntegerToString(InpTrendEMA) + ")";
   return "5 dk y{o}n{u} + H1 trend";
}

//+------------------------------------------------------------------+
//| Gun yonetimi                                                       |
//+------------------------------------------------------------------+
datetime DayKeyNow()
{
   long off = (long)InpDayStartHour * 3600;
   long t = (long)TimeCurrent() - off;
   if(t < 0) t = 0;
   return (datetime)(t / 86400 * 86400 + off);
}

datetime DayEnd()  { return g_dayKey + (datetime)(((InpDayEndHour * 60 + InpDayEndMin) - InpDayStartHour * 60) * 60); }
datetime NextDay() { return g_dayKey + (datetime)86400; }

void SaveDay()
{
   GlobalVariableSet(GvName("D"), (double)(long)g_dayKey);
   GlobalVariableSet(GvName("H"), g_done ? 1.0 : 0.0);
   GlobalVariableSet(GvName("N"), (double)g_dayTrades);
}

void CloseAllOurs()
{
   g_closeTry = TimeCurrent();
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) trade.PositionClose(tt);
   }
   g_histDirty = true;
}

void DayCheck()
{
   datetime k = DayKeyNow();
   if(k == g_dayKey) return;
   if(g_dayKey == 0 && GlobalVariableCheck(GvName("D")) && (datetime)(long)GlobalVariableGet(GvName("D")) == k)
   {                                                    // ayni gun icinde yeniden baslatma: durumu geri yukle
      g_dayKey    = k;
      g_done      = GlobalVariableCheck(GvName("H")) && GlobalVariableGet(GvName("H")) > 0.5;
      g_dayTrades = GlobalVariableCheck(GvName("N")) ? (int)GlobalVariableGet(GvName("N")) : 0;
      g_histDirty = true;
      return;
   }
   int nb, ns; double v, f;
   if(InpDayEndHour >= 0 && OurCount(nb, ns, v, f) > 0) { CloseAllOurs(); Print("Yeni gun: onceki gunden kalan islemler kapatildi"); }
   g_dayKey = k; g_done = false; g_doneWhy = ""; g_dayTrades = 0; g_expired = 0; g_baskets = 0; g_basketWins = 0; g_histDirty = true;
   SaveDay();
}

// bugun (g_dayKey'den beri) kapanan islemlerin kari; islem olunca / 2 sn'de bir yenilenir
void UpdateRealized()
{
   if(!g_histDirty && TimeCurrent() - g_realAt < 2) return;
   g_realAt = TimeCurrent(); g_histDirty = false;
   double r = 0.0; int n = 0, w = 0;
   if(g_dayKey > 0 && HistorySelect(g_dayKey, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         r += p;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY) { n++; if(p > 0.0) w++; }
      }
   }
   g_realToday = r; g_todayTrades = n; g_todayWins = w;
}

// tum zamanlar (panel icin), 30 sn'de bir
void UpdateStats()
{
   if(TimeCurrent() - g_statsAt < 30) return;
   g_statsAt = TimeCurrent();
   double all = 0.0; int n = 0, w = 0;
   if(HistorySelect(0, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         if(HistoryDealGetInteger(d, DEAL_MAGIC) != (long)InpMagic) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         all += p;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY) { n++; if(p > 0.0) w++; }
      }
   }
   g_allPL = all; g_allTrades = n; g_allWins = w;
   g_histDirty = true;                                   // HistorySelect secimi degisti
}

// Gun sonu: acik islemler kapanir, bugun yeni islem yok (testteki 20:45 sunucu = TR 23:45)
bool DayEndCheck()
{
   if(InpDayEndHour < 0 || g_dayKey == 0 || TimeCurrent() < DayEnd()) return false;   // -1: gun sonu yok, 24 saat
   int nb, ns; double v, f;
   if(OurCount(nb, ns, v, f) > 0 && TimeCurrent() - g_closeTry >= 5)
   {
      CloseAllOurs();
      Print("Gun sonu (", HM(DayEnd()), " sunucu): acik islemler kapatildi");
   }
   if(!g_done) { g_done = true; SaveDay(); }
   SetStatus("G{u}n sonu. Yeni i{s}lem " + HM(NextDay()) + " sunucu (TR " + TrHM(NextDay()) + ")", CLR_MUTED);
   return true;
}

// Gun / limit kontrolu. true = bugun yeni islem yok
bool Guard(int &open)
{
   DayCheck();
   int nb, ns; double vol;
   open = OurCount(nb, ns, vol, g_flt);
   if(DayEndCheck()) return true;
   UpdateRealized();
   double pl = g_realToday + g_flt;
   if(!g_done)
   {
      bool hitL = (InpDailyLossUSD > 0.0 && pl <= -InpDailyLossUSD);
      bool hitT = (pl >= InpDailyTarget);
      bool hitN = (g_dayTrades >= InpMaxTrades && open == 0);
      if(hitL || hitT || hitN)
      {
         g_done = true; SaveDay();
         if(open > 0) CloseAllOurs();
         g_doneWhy = hitT ? "HEDEF TAMAM " + Money(pl, true) : (hitL ? "Zarar s{i}n{i}r{i} " + Money(pl, true) : "G{u}nl{u}k i{s}lem say{i}s{i} doldu");
         g_doneClr = hitT ? CLR_GREEN : CLR_RED;
         Print(hitT ? "GUNLUK HEDEF: " : (hitL ? "GUNLUK ZARAR SINIRI: " : "GUNLUK ISLEM SAYISI DOLDU: "), DoubleToString(pl, 2),
               " $, ", g_dayTrades, " islem; acik islemler kapatildi");
      }
   }
   if(g_done)
   {
      if(open > 0 && TimeCurrent() - g_closeTry >= 3) CloseAllOurs();   // kapanmayan kaldiysa tekrar
      SetStatus((g_doneWhy != "" ? g_doneWhy : "Bug{u}n bitti") + ". Yeni i{s}lem " + HM(NextDay()) + " sunucu (TR " + TrHM(NextDay()) + ")",
                g_doneWhy != "" ? g_doneClr : CLR_MUTED);
      return true;
   }
   return false;
}

// Sure siniri: InpMaxHoldMin dk dolan islemi kapatir (testteki gibi en gec 10 dk)
void CloseExpired()
{
   g_oldestMin = -1;
   if(InpMaxHoldMin <= 0) return;
   datetime now = TimeCurrent();
   bool retry = (now - g_expTry >= 2);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      int age = (int)((now - (datetime)PositionGetInteger(POSITION_TIME)) / 60);
      if(now - (datetime)PositionGetInteger(POSITION_TIME) >= (datetime)(InpMaxHoldMin * 60))
      {
         if(!retry) continue;
         double pr = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
         if(trade.PositionClose(t))
         {
            g_expired++; g_histDirty = true;
            Print("Sure doldu (", InpMaxHoldMin, " dk): islem ", t, " kapatildi ", DoubleToString(pr, 2), " $");
         }
         else g_expTry = now;
         continue;
      }
      if(age > g_oldestMin) g_oldestMin = age;
   }
}

//+------------------------------------------------------------------+
//| Islem emri: sabit lot, TP +hedef $ net, stop = TP x kat            |
//+------------------------------------------------------------------+
bool OpenOne(int dir)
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

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   double lot = MathFloor(InpLot / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   lot = NormalizeDouble(lot, LotDigits(step));

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin > 0.9 * AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   {
      SetStatus("Teminat yetersiz (" + Money(margin, false) + " gerekli)", CLR_RED);
      g_errorUntil = TimeCurrent() + 30;
      return false;
   }

   double vpp = ValuePerPrice(isBuy, price, lot);         // 0.03 lot altin: 1 $ fiyat = ~3 $
   if(vpp <= 0.0) { SetStatus("Kar hesaplanamad{i}", CLR_RED); return false; }
   double minD   = StopsDistance() + (tk.ask - tk.bid);
   double tpDist = 0.0, slDist = 0.0, tp = 0.0, sl = 0.0;      // tek islemde TP yok (sepet hedefi); acil stop
   if(InpTradeTargetUSD > 0.0)
   { tpDist = MathMax((InpTradeTargetUSD + InpCommissionLot * lot) / vpp, minD); tp = NormalizePrice(isBuy ? price + tpDist : price - tpDist); }
   if(InpTradeStopUSD > 0.0)
   { slDist = MathMax(InpTradeStopUSD / vpp, minD); sl = NormalizePrice(isBuy ? price - slDist : price + slDist); }
   if(sl < 0.0 || tp < 0.0) return false;

   trade.SetExpertMagicNumber(InpMagic);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print("ISLEM ", (isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " SL ", DoubleToString(sl, _Digits), " TP ", DoubleToString(tp, _Digits),
            " (", SignalName(), ") sepet hedefi +", DoubleToString(InpBasketTargetUSD, 2),
            " $, acil stop -", DoubleToString(slDist * vpp, 2), " $");
      return true;
   }
   Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits), " tp=", DoubleToString(tp, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + ((rc == 10018) ? 300 : 5);   // 10018 = piyasa kapali: 5 dk sonra tekrar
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
   PRect("bg",  x, y, PNL_W, 561, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("ALTIN SEPET +20"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 40"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye");
   PRow("eq",   x, y + 125, "Varl{i}k");
   PRow("day",  x, y + 146, "Bug{u}n (kapanan + a{c}{i}k)");
   PRow("lim",  x, y + 167, "Hedef / zarar s{i}n{i}r{i}");

   PSection("s_pos", x, y + 195, "A{C}IK {I}{S}LEMLER");
   PRow("open", x, y + 219, "A{c}{i}k / en fazla");
   PRow("vol",  x, y + 240, "Toplam lot");
   PRow("flt",  x, y + 261, "Sepet K/Z / hedef");
   PRow("hold", x, y + 282, "S{u}re s{i}n{i}r{i} / en eski");

   PSection("s_sig", x, y + 310, "M{I}KRO S{I}NYAL");
   PRow("sig",  x, y + 334, "Sinyal");
   PRow("last", x, y + 355, "Son 1 dk mum");
   PRow("reg",  x, y + 376, "H1 trend (EMA" + IntegerToString(InpTrendEMA) + ")");
   PRow("cost", x, y + 397, "Spread / limit");

   PSection("s_day", x, y + 425, "G{U}N");
   PRow("cnt",  x, y + 449, "Bug{u}n i{s}lem / sepet (hedefle)");
   PRow("hrs",  x, y + 470, "Saat: sunucu / TR");
   PRow("all",  x, y + 491, "Toplam K/Z (i{s}lem, kazan{c})");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 521, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 521, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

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
   double pl = g_realToday + g_flt;
   PSetText("day_v", Money(pl, true), pl > 0 ? CLR_GREEN : (pl < 0 ? CLR_RED : CLR_TEXT));
   PSetText("lim_v", Money(InpDailyTarget, true) + " / " + Money(-InpDailyLossUSD, true), CLR_TEXT);

   int nb, ns; double vol, flt;
   int open = OurCount(nb, ns, vol, flt);
   PSetText("open_v", IntegerToString(open) + " / " + IntegerToString(InpMaxOpen) + TR("  (") + IntegerToString(nb) + TR(" al{i}{s}, ") + IntegerToString(ns) + TR(" sat{i}{s})"),
            open >= InpMaxOpen ? CLR_ORANGE : CLR_TEXT);
   PSetText("vol_v", DoubleToString(vol, 2) + " lot", CLR_TEXT);
   PSetText("flt_v", (open > 0 ? Money(flt, true) : "-") + " / " + Money(InpBasketTargetUSD, true), flt > 0 ? CLR_GREEN : (flt < 0 ? CLR_RED : CLR_MUTED));
   PSetText("hold_v", (InpMaxHoldMin > 0 ? IntegerToString(InpMaxHoldMin) + " dk" : TR("yok")) + " / " +
            (open > 0 && g_oldestMin >= 0 ? IntegerToString(g_oldestMin) + " dk" : "-") + TR("  (bug{u}n s{u}re dolan ") + IntegerToString(g_expired) + ")", CLR_TEXT);

   PSetText("sig_v", TR(SignalName()), CLR_TEXT);
   if(g_sigAt > 0)
   {
      string d = (g_sig > 0) ? ShortToString(0x25B2) + TR(" AL") : (g_sig < 0 ? ShortToString(0x25BC) + TR(" SAT") : TR("yok"));
      PSetText("last_v", d + "  (" + HM(g_sigAt) + ")", g_sig > 0 ? CLR_GREEN : (g_sig < 0 ? CLR_RED : CLR_MUTED));
   }
   else PSetText("last_v", "-", CLR_MUTED);
   if(g_regime > 0)      PSetText("reg_v", ShortToString(0x25B2) + TR(" YUKARI"), CLR_GREEN);
   else if(g_regime < 0) PSetText("reg_v", ShortToString(0x25BC) + TR(" A{S}A{G}I"), CLR_RED);
   else                  PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);

   PSetText("cnt_v", IntegerToString(g_dayTrades) + " / " + IntegerToString(g_baskets) + " (" + IntegerToString(g_basketWins) + ")", CLR_TEXT);
   if(InpDayEndHour >= 0 && g_dayKey > 0)
      PSetText("hrs_v", HM(g_dayKey) + "-" + HM(DayEnd()) + " / " + TrHM(g_dayKey) + "-" + TrHM(DayEnd()), CLR_TEXT);
   else PSetText("hrs_v", TR("24 saat"), CLR_TEXT);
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
         yes = (MessageBox(TR("A{c}{i}k i{s}lemlerin hepsi kapat{i}ls{i}n m{i}? (Bot durur, BA{S}LAT ile devam eder)"), "Altin 10 Islem",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes) { CloseAllOurs(); g_userPaused = true; Print("Kullanici: hepsi kapatildi, bot durduruldu"); }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpLot <= 0.0 || InpMaxOpen < 1 || InpMaxOpen > 100 || InpBasketTargetUSD <= 0.0 || InpBasketStopUSD < 0.0 || InpTradeTargetUSD < 0.0 || InpTradeStopUSD < 0.0 ||
      InpDailyTarget <= 0.0 || InpDailyLossUSD < 0.0 || InpMaxTrades < 1 ||
      InpDayStartHour < 0 || InpDayStartHour > 23 || InpDayEndHour < -1 || InpDayEndHour > 23 || InpDayEndMin < 0 || InpDayEndMin > 59 ||
      (InpDayEndHour >= 0 && InpDayEndHour * 60 + InpDayEndMin <= InpDayStartHour * 60) ||
      InpEmaFast < 2 || InpEmaSlow <= InpEmaFast || InpTrendEMA < 2 || InpMaxHoldMin < 0)
   {
      Print("BTC_40_Altin_Sepet_20: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(MQLInfoInteger(MQL_TESTER) == 0 && AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Print("BTC_40_Altin_Sepet_20: hesap HEDGE degil; ayni anda 10 ayri islem acilamaz. Hedge hesapta calistirin.");
      return INIT_FAILED;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();
   g_h1Ema   = iMA(_Symbol, PERIOD_H1, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   g_fastEma = iMA(_Symbol, PERIOD_M1, InpEmaFast, 0, MODE_EMA, PRICE_CLOSE);
   g_slowEma = iMA(_Symbol, PERIOD_M1, InpEmaSlow, 0, MODE_EMA, PRICE_CLOSE);
   if(g_h1Ema == INVALID_HANDLE || g_fastEma == INVALID_HANDLE || g_slowEma == INVALID_HANDLE)
   {
      Print("BTC_40_Altin_Sepet_20: EMA olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }
   g_lastBar = 0;                                   // ilk tikte son kapanan mumun sinyaliyle hemen girer
   UpdateRegime();
   SetStatus("Sinyal bekleniyor", CLR_YELLOW);
   int open;
   Guard(open);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_40_Altin_Sepet_20 basladi: ", _Symbol, " ", DoubleToString(InpLot, 2), " lot, ayni anda en fazla ", InpMaxOpen,
         " islem, sepet +", DoubleToString(InpBasketTargetUSD, 0), " $ / sepet stop ", DoubleToString(InpBasketStopUSD, 0), " $, acilis ", (InpOpenMode == ACILIS_HEPSI ? "hepsi birden" : "kademeli"),
         ", gun +", DoubleToString(InpDailyTarget, 0), " / -", DoubleToString(InpDailyLossUSD, 0), " $, sinyal: ", TR(SignalName()),
         ", gun ", InpDayStartHour, ":00-", InpDayEndHour, ":", IntegerToString(InpDayEndMin, 2, '0'), " (sunucu), kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_h1Ema != INVALID_HANDLE)   IndicatorRelease(g_h1Ema);
   if(g_fastEma != INVALID_HANDLE) IndicatorRelease(g_fastEma);
   if(g_slowEma != INVALID_HANDLE) IndicatorRelease(g_slowEma);
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD) g_histDirty = true;
}

void OnTimer()
{
   int open;
   if(!Guard(open))
   {
      CloseExpired();                                                // tik gelmiyorsa (hafta sonu / gunluk ara) panelde yazsin
      MqlTick lt;
      if(SymbolInfoTick(_Symbol, lt) && lt.time > 0 && TimeTradeServer() - lt.time > 120)
         SetStatus("Piyasa kapal{i} (son fiyat " + HM(lt.time) + ")", CLR_MUTED);
   }
   if(g_regime == 0) UpdateRegime();
   UpdatePanel();
}

void OnTick()
{
   int open;
   if(Guard(open)) return;
   CloseExpired();                                  // 10 dk dolanlar once kapanir, yer acilir
   int nb0, ns0; double v0, f0;
   open = OurCount(nb0, ns0, v0, f0);
   if(open > 0 && (f0 >= InpBasketTargetUSD || (InpBasketStopUSD > 0.0 && f0 <= -InpBasketStopUSD)))
   {                                                // SEPET: toplam kar hedefte (ya da sepet stopunda) -> hepsi kapanir
      bool win = (f0 >= InpBasketTargetUSD);
      CloseAllOurs();
      g_baskets++; if(win) g_basketWins++;
      Print(win ? "SEPET HEDEF: " : "SEPET STOP: ", open, " islem, toplam ", DoubleToString(f0, 2), " $ -> hepsi kapatildi");
      SetStatus((win ? "Sepet kapand{i} " : "Sepet stop ") + Money(f0, true) + " (" + IntegerToString(open) + " i{s}lem)", win ? CLR_GREEN : CLR_RED);
      open = OurCount(nb0, ns0, v0, f0);
      if(open > 0) return;                          // kapanmayan kaldiysa sonraki tikte tekrar
   }

   datetime bar = iTime(_Symbol, PERIOD_M1, 0);
   if(bar != 0 && bar != g_lastBar)
   {                                                // yeni 1 dk mum: kapanan mumun mikro sinyali, bu mumda en fazla 1 giris
      g_lastBar  = bar;
      g_sig      = MikroSignal();
      g_sigAt    = bar;
      g_barReady = true;
   }
   if(g_userPaused) return;
   if(!g_barReady)
   {
      if(open > 0) SetStatus(IntegerToString(open) + "/" + IntegerToString(InpMaxOpen) + " a{c}{i}k, sonraki mum " + HM(g_lastBar + (datetime)60), CLR_GREEN);
      return;
   }
   if(g_sig == 0) { g_barReady = false; SetStatus("Sinyal yok, sonraki mum " + HM(g_lastBar + (datetime)60), CLR_YELLOW); return; }
   if(InpOpenMode == ACILIS_HEPSI && open > 0)
   {                                                // 10'u birden: sepet kapanmadan yeni islem yok
      g_barReady = false;
      SetStatus("Sepet a{c}{i}k (" + IntegerToString(open) + " i{s}lem), hedef " + Money(InpBasketTargetUSD, true), CLR_GREEN);
      return;
   }
   if(open >= InpMaxOpen)
   {                                                // testteki gibi: mum basinda yer yoksa bu mum giris yok
      g_barReady = false;
      SetStatus(IntegerToString(open) + "/" + IntegerToString(InpMaxOpen) + " dolu, yer bekleniyor", CLR_ORANGE);
      return;
   }
   if(g_dayTrades >= InpMaxTrades) return;
   if(TimeCurrent() < g_errorUntil || !TradingAllowed()) return;
   MqlTick lt;
   if(SymbolInfoTick(_Symbol, lt) && TimeCurrent() - lt.time > 120)
   { SetStatus("Piyasa kapal{i} (son fiyat " + HM(lt.time) + ")", CLR_MUTED); return; }   // hafta sonu / gunluk ara
   if(InpOpenMode == ACILIS_HEPSI)
   {
      int made = 0;
      for(int i = 0; i < InpMaxOpen && g_dayTrades + made < InpMaxTrades; i++) { if(!OpenOne(g_sig)) break; made++; }
      if(made > 0)
      {
         g_barReady = false; g_dayTrades += made; g_histDirty = true; SaveDay();
         string side = (g_sig > 0) ? "ALI{S}" : "SATI{S}";
         SetStatus(IntegerToString(made) + " " + side + " a{c}{i}ld{i}, sepet hedefi " + Money(InpBasketTargetUSD, true), g_sig > 0 ? CLR_GREEN : CLR_RED);
      }
      return;
   }
   if(OpenOne(g_sig))
   {
      g_barReady = false; g_dayTrades++; g_histDirty = true; SaveDay();
      string side = (g_sig > 0) ? "ALI{S}" : "SATI{S}";
      SetStatus(side + " a{c}{i}ld{i} (" + IntegerToString(open + 1) + "/" + IntegerToString(InpMaxOpen) + ")", g_sig > 0 ? CLR_GREEN : CLR_RED);
   }
}
