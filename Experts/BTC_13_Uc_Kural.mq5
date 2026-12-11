//+------------------------------------------------------------------+
//|                                       BTC_13_Uc_Kural.mq5        |
//|   Surum 12 + ucuncu kural (C: bant kirilimi)          SURUM 13    |
//+------------------------------------------------------------------+
//
// KURALLAR (ayri pozisyonlar, Hedge hesap):
//  A) TREND: H1 kapanis EMA(50) ustunde -> sadece BUY, altinda -> sadece
//     SELL. M15 kapanisi onceki 40 mumun tepesini/dibini kirinca giris.
//     Stop 3 x ATR(M15), iz suren stop 6 x ATR. Ters sinyalde kapanir.
//  B) HIZLI HAREKET: kapanan M15 mumu son 30 gunun normal hareketinin
//     3 katindan buyukse o yone; stop 2 x ATR, 1 saat sonra kapanir.
//  C) BANT KIRILIMI (YENI): M15 kapanisi Bollinger(50, 3.0) ust bandinin
//     ustunde VE H1 trend YUKARI -> BUY; alt bandin altinda VE trend
//     ASAGI -> SELL. Stop 1.5 x ATR. M15 kapanisi orta cizgiye (50 mum
//     ortalamasi) geri donunce kapanir.
//  Lot: islem basina bakiyenin %1'i risk. En kucuk lot (0.01) bakiyenin
//  %5'inden fazla risk demekse o islem ATLANIR. Martingale / grid / lot
//  ekleme / gunluk hedef YOK.
//
// NEDEN: "bekliyor bos bos". A+B gunde ~2.5 islem acar. C eklenince
//  ~3.4 (Tools/research/daha_sik.py). Daha sik ayarlar (bant k=2.0/2.5,
//  B esigi 2.5; hepsi birlikte gunde 4.6 islem) spread %0.03'te eksi
//  donem ve eksi yillar verdi; o yuzden k=3 secildi.
//
// TEST (Binance 2022-2026, 0.01 lot, 3 donem 2022-24 / 2024-25 / 2025-26):
//   spread %0.0136:  A+B (surum 12) +218 / +329 / +198 $
//                    A+B+C          +411 / +478 / +530 $, her yil arti
//   spread %0.03:    A+B (surum 12)  +94 / +177 /  +35 $ (2025 eksi)
//                    A+B+C          +235 / +276 / +318 $, her yil arti
//  200 $ GERCEK hesap (para eklenmez/cekilmez), sinir %5:
//   baslangic  2022-02 -> 16254 $   en buyuk dusus %63
//              2023-01 -> 13877 $                  %65
//              2024-01 -> 12453 $                  %50
//              2025-01 ->  1326 $                  %64
//              2025-09 ->  1327 $                  %49
//              2026-01 ->   545 $                  %59
//              2026-06 ->   314 $                  %57
//  Dususler buyuk: bakiyenin yarisini gecici kaybetmek normal.
//  1-10 Aralik 2026 tekrari: 49 islem; sakin gunlerde (6-10 Aralik)
//  gunde ~2 islem, en uzun bekleme 19 saat. Sakin piyasada bot yine
//  saatlerce bekler: bu bir hata degil, sinyal yok demektir.
//  C kurali sonuclara bakilarak secildi (k=3); gercekte daha zayif
//  olabilir. Gecmis sonuc gelecegi garanti etmez. Once demo.
//+------------------------------------------------------------------+
#property copyright "Educational BTC Uc Kural Bot"
#property version   "13.00"

#include <Trade\Trade.mqh>

//--- Strateji
input ENUM_TIMEFRAMES InpSignalTF       = PERIOD_M15; // Sinyal zaman dilimi (grafikten bagimsiz)
input ENUM_TIMEFRAMES InpTrendTF        = PERIOD_H1;  // Trend zaman dilimi
input int             InpTrendEMA       = 50;         // Trend EMA periyodu
input int             InpDonchian       = 40;         // Kirilim penceresi (mum)
input double          InpSLATR          = 3.0;        // Ilk stop = ATR x
input double          InpTrailATR       = 6.0;        // Iz suren stop = ATR x
input int             InpATRPeriod      = 14;         // ATR periyodu
//--- Hizli hareket takibi (B)
input bool            InpBurstOn        = true;       // Hizli hareket takibi acik
input double          InpBurstK         = 3.0;        // Esik: son mum getirisi > K x (normal sapma)
input int             InpBurstDays      = 30;         // Normal sapma penceresi (gun)
input int             InpBurstHoldBars  = 4;          // Tutma suresi (mum; M15'te 4 = 1 saat)
input double          InpBurstSLATR     = 2.0;        // Stop = ATR x
//--- Bant kirilimi (C)
input bool            InpBandOn         = true;       // Bant kirilimi acik
input int             InpBandPeriod     = 50;         // Bollinger periyodu (mum)
input double          InpBandK          = 3.0;        // Bollinger sapma carpani
input double          InpBandSLATR      = 1.5;        // Stop = ATR x
//--- Maliyet / risk
input double          InpMaxCostPct     = 0.030;      // Maks. maliyet % (spread+komisyon). 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus, Raw/Zero hesap)
input double          InpRiskPct        = 1.0;        // Islem basina risk (% bakiye)
input double          InpMaxRiskPct     = 5.0;        // Min lotta izin verilen max risk %
input double          InpMaxLot         = 5.0;        // Maksimum lot
input int             InpEntryWindowSec = 60;         // Sinyalden sonra giris deneme suresi (sn)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261224;   // Magic (A); B = Magic+1, C = Magic+2
input string          InpComment        = "BTC-UK";   // Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi
input bool            InpDrawLevels     = true;       // Kirilim seviyelerini ciz

CTrade   trade;
int      g_atrHandle  = INVALID_HANDLE;
datetime g_lastBar    = 0;
int      g_emaHandle  = INVALID_HANDLE;
double   g_trendEma   = 0.0;
int      g_regime     = 0;        // +1 yukari, -1 asagi, 0 yok
int      g_pendDir    = 0;
datetime g_pendBar    = 0;
int      g_pendDirB   = 0;
datetime g_pendBarB   = 0;
double   g_bSd = 0.0, g_bRet = 0.0;
bool     g_burstOn    = true;
int      g_bbHandle   = INVALID_HANDLE;
bool     g_bandOn     = true;
int      g_pendDirC   = 0;
datetime g_pendBarC   = 0;
double   g_bbUp = 0, g_bbMid = 0, g_bbLo = 0;
datetime g_errorUntil = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_dHi = 0, g_dLo = 0, g_atr = 0;
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0;
datetime g_statsAt = 0;

const string PNL = "UKPNL_";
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
ulong MagicB() { return InpMagic + 1; }
ulong MagicC() { return InpMagic + 2; }

bool IsOurMagic(long m) { return (m == (long)InpMagic || m == (long)MagicB() || m == (long)MagicC()); }

bool IsOurs()
{
   return (IsOurMagic(PositionGetInteger(POSITION_MAGIC)) && PositionGetString(POSITION_SYMBOL) == _Symbol);
}

int OurPositionM(ulong magic, ulong &ticket)
{
   ticket = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != (long)magic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      ticket = t;
      return (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   }
   return 0;
}

int OurPosition(ulong &ticket) { return OurPositionM(InpMagic, ticket); }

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

double RiskLot(bool isBuy, double entry, double sl)
{
   double lpl = LossPerLot(isBuy, entry, sl);
   if(lpl <= 0.0) { SetStatus("Lot hesaplanamad{i}", CLR_RED); return 0.0; }
   double bal  = AccountInfoDouble(ACCOUNT_BALANCE);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   double lot = bal * InpRiskPct / 100.0 / lpl;
   lot = MathFloor(lot / step + 1e-9) * step;
   if(lot < vmin)
   {
      double riskAtMin = vmin * lpl / bal * 100.0;
      if(riskAtMin > InpMaxRiskPct)
      {
         SetStatus("Bakiye d{u}{s}{u}k: min lot riski %" + DoubleToString(riskAtMin, 1), CLR_ORANGE);
         return 0.0;
      }
      lot = vmin;
   }
   if(lot > InpMaxLot) lot = InpMaxLot;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   return NormalizeDouble(lot, LotDigits(step));
}

// Maliyet: spread + komisyon, fiyatin %'si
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

//+------------------------------------------------------------------+
//| Trend: kapanmis trend mumu EMA'nin ustunde mi                      |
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

// Kapanmis sinyal mumu icin kirilim seviyeleri ve ATR
bool ReadSignalBar()
{
   double at[];
   ArraySetAsSeries(at, true);
   if(CopyBuffer(g_atrHandle, 0, 1, 1, at) < 1 || at[0] <= 0.0) return false;
   int ih = iHighest(_Symbol, InpSignalTF, MODE_HIGH, InpDonchian, 2);
   int il = iLowest(_Symbol, InpSignalTF, MODE_LOW, InpDonchian, 2);
   if(ih < 0 || il < 0) return false;
   g_dHi = iHigh(_Symbol, InpSignalTF, ih);
   g_dLo = iLow(_Symbol, InpSignalTF, il);
   g_atr = at[0];
   return (g_dHi > 0.0 && g_dLo > 0.0);
}

// C) Kapanmis sinyal mumunun Bollinger bantlari (0 orta, 1 ust, 2 alt)
bool ReadBands()
{
   double m[], u[], d[];
   ArraySetAsSeries(m, true); ArraySetAsSeries(u, true); ArraySetAsSeries(d, true);
   if(CopyBuffer(g_bbHandle, 0, 1, 1, m) < 1 || CopyBuffer(g_bbHandle, 1, 1, 1, u) < 1 ||
      CopyBuffer(g_bbHandle, 2, 1, 1, d) < 1) return false;
   if(m[0] <= 0.0 || u[0] <= 0.0 || d[0] <= 0.0) return false;
   g_bbMid = m[0]; g_bbUp = u[0]; g_bbLo = d[0];
   return true;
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
         long dm = HistoryDealGetInteger(d, DEAL_MAGIC);
         if(!IsOurMagic(dm)) continue;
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

//+------------------------------------------------------------------+
//| Islem mantigi                                                      |
//+------------------------------------------------------------------+
bool TradingAllowed()
{
   if(MQLInfoInteger(MQL_TESTER) != 0) return true;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return false; }
   return true;
}

bool OpenTrade(int dir, ulong magic, double slMult, string tag)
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

   double slDist = MathMax(slMult * g_atr, StopsDistance() + (tk.ask - tk.bid));
   double sl = NormalizePrice(isBuy ? price - slDist : price + slDist);
   if(sl <= 0.0) return false;

   double lot = RiskLot(isBuy, price, sl);
   if(lot <= 0.0) return false;

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   { SetStatus("Yetersiz teminat", CLR_RED); return false; }

   trade.SetExpertMagicNumber(magic);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, 0.0, InpComment + tag)
                   : trade.Sell(lot, _Symbol, price, sl, 0.0, InpComment + tag);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      string lg = (tag == "") ? "[A trend] " : ((tag == "-B") ? "[B hizli] " : "[C bant] ");
      Print(lg, (isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " SL ", DoubleToString(sl, _Digits), " maliyet %", DoubleToString(cost, 4));
      string pre = (tag == "") ? "Trend: " : ((tag == "-B") ? "H{i}zl{i} hareket: " : "Bant k{i}r{i}l{i}m{i}: ");
      SetStatus(pre + (isBuy ? "LONG a{c}{i}ld{i}" : "SHORT a{c}{i}ld{i}"), CLR_GREEN);
      return true;
   }
   Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + 5;
   return false;
}

// Iz suren stop: girisden beri en iyi M1 kapanisi -/+ InpTrailATR x ATR
void TrailStop(ulong ticket, int pos)
{
   if(!PositionSelectByTicket(ticket)) return;
   double open = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl   = PositionGetDouble(POSITION_SL);
   datetime ot = (datetime)PositionGetInteger(POSITION_TIME);
   int sh = iBarShift(_Symbol, InpSignalTF, ot, false);   // giris mumunun indeksi
   if(sh < 1) return;                                   // giris mumu henuz kapanmadi
   double best = open;
   if(pos > 0) { int k = iHighest(_Symbol, InpSignalTF, MODE_CLOSE, sh, 1); if(k >= 0) best = MathMax(open, iClose(_Symbol, InpSignalTF, k)); }
   else        { int k = iLowest(_Symbol, InpSignalTF, MODE_CLOSE, sh, 1);  if(k >= 0) best = MathMin(open, iClose(_Symbol, InpSignalTF, k)); }
   double ns = NormalizePrice(pos > 0 ? best - InpTrailATR * g_atr : best + InpTrailATR * g_atr);

   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk)) return;
   double minD = StopsDistance();
   double pt = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   if(pos > 0)
   {
      if(ns > sl + pt && ns < tk.bid - minD) trade.PositionModify(ticket, ns, 0.0);
   }
   else
   {
      if((sl == 0.0 || ns < sl - pt) && ns > tk.ask + minD) trade.PositionModify(ticket, ns, 0.0);
   }
}

void TrendLeg();   // ileri bildirim

// B) Hizli hareket: son kapanan mumun log getirisi ve son InpBurstDays gunun sapmasi (o mum dahil)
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

void BurstLeg()
{
   if(!UpdateBurst()) return;
   int sig = 0;
   if(g_bRet > InpBurstK * g_bSd) sig = 1;
   else if(g_bRet < -InpBurstK * g_bSd) sig = -1;

   ulong t;
   int pos = OurPositionM(MagicB(), t);
   if(pos != 0)
   {
      bool exitNow = (sig == -pos);
      if(PositionSelectByTicket(t))
      {
         int sh = iBarShift(_Symbol, InpSignalTF, (datetime)PositionGetInteger(POSITION_TIME), false);
         if(sh >= InpBurstHoldBars) exitNow = true;            // sure doldu (testteki gibi)
      }
      if(exitNow && trade.PositionClose(t)) Print("[B hizli] pozisyon kapandi (sure doldu / ters sinyal)");
      return;                                                  // ayni mumda yeni B girisi yok
   }
   if(sig == 0 || g_userPaused) return;
   g_pendDirB = sig; g_pendBarB = iTime(_Symbol, InpSignalTF, 0);
   if(TradingAllowed() && OpenTrade(sig, MagicB(), InpBurstSLATR, "-B")) g_pendDirB = 0;
}

// C) Bant kirilimi: trend yonunde banttan disari kapanis; orta cizgiye donunce cikis
void BandLeg()
{
   if(g_bbMid <= 0.0 || g_regime == 0) return;
   double c1 = iClose(_Symbol, InpSignalTF, 1);
   int sig = 0;
   if(g_regime > 0 && c1 > g_bbUp) sig = 1;
   else if(g_regime < 0 && c1 < g_bbLo) sig = -1;

   ulong t;
   int pos = OurPositionM(MagicC(), t);
   if(pos != 0)
   {
      if((pos > 0 && c1 < g_bbMid) || (pos < 0 && c1 > g_bbMid) || sig == -pos)
      {
         if(trade.PositionClose(t)) Print("[C bant] pozisyon kapandi (orta cizgiye dondu)");
         SetStatus("Bant: pozisyon kapand{i} (orta {c}izgi)", CLR_MUTED);
      }
      return;                                                  // ayni mumda yeni C girisi yok
   }
   if(sig == 0 || g_userPaused) return;
   g_pendDirC = sig; g_pendBarC = iTime(_Symbol, InpSignalTF, 0);
   if(TradingAllowed() && OpenTrade(sig, MagicC(), InpBandSLATR, "-C")) g_pendDirC = 0;
}

void OnNewBar()
{
   if(!ReadSignalBar()) { SetStatus(TfName(InpSignalTF) + " verisi bekleniyor", CLR_MUTED); return; }
   if(!UpdateRegime()) { SetStatus(TfName(InpTrendTF) + " verisi bekleniyor", CLR_MUTED); return; }
   UpdateBurst();
   if(g_bandOn && !ReadBands()) { g_bbUp = 0; g_bbMid = 0; g_bbLo = 0; }
   double c1 = iClose(_Symbol, InpSignalTF, 1), c2 = iClose(_Symbol, InpSignalTF, 2);
   Print("[", TimeToString(iTime(_Symbol, InpSignalTF, 1), TIME_MINUTES), " ", TfName(InpSignalTF), "] kapanis ", DoubleToString(c1, 2),
         " | ", TfName(InpTrendTF), " trend ", (g_regime > 0 ? "YUKARI" : (g_regime < 0 ? "ASAGI" : "-")),
         " | alis tetik ", DoubleToString(g_dHi, 2), " satis tetik ", DoubleToString(g_dLo, 2),
         " | hizli hareket ", DoubleToString(c1 - c2, 2), " / esik +-", DoubleToString(c1 * (MathExp(InpBurstK * g_bSd) - 1.0), 2),
         " | bant ust ", DoubleToString(g_bbUp, 2), " orta ", DoubleToString(g_bbMid, 2), " alt ", DoubleToString(g_bbLo, 2));
   TrendLeg();
   if(g_burstOn) BurstLeg();
   if(g_bandOn) BandLeg();
}

// A) Trend (surum 4 ile ayni kurallar)
void TrendLeg()
{
   double c1 = iClose(_Symbol, InpSignalTF, 1);
   int sig = 0;
   if(g_regime > 0 && c1 > g_dHi) sig = 1;
   else if(g_regime < 0 && c1 < g_dLo) sig = -1;

   ulong ticket;
   int pos = OurPosition(ticket);
   if(pos != 0)
   {
      if(sig == -pos)
      {
         if(trade.PositionClose(ticket)) Print("Ters sinyal: pozisyon kapandi");
         SetStatus("Ters sinyal, pozisyon kapand{i}", CLR_MUTED);
         return;                                   // ayni mumda yeni giris yok (testteki gibi)
      }
      TrailStop(ticket, pos);
      SetStatus(pos > 0 ? "LONG a{c}{i}k, iz s{u}ren stop" : "SHORT a{c}{i}k, iz s{u}ren stop", CLR_GREEN);
      return;
   }

   if(g_regime == 0) { SetStatus("Trend verisi yok, bekleniyor", CLR_MUTED); return; }
   if(sig == 0)
   {
      // A ve C tetiklerinden fiyata en yakin olani (C pozisyonu yoksa)
      ulong tc;
      bool useC = g_bandOn && g_bbMid > 0.0 && OurPositionM(MagicC(), tc) == 0;
      double up = g_dHi, lo = g_dLo;
      if(useC) { up = MathMin(up, g_bbUp); lo = MathMax(lo, g_bbLo); }
      string need = (g_regime > 0) ? ("al{i}{s} i{c}in " + DoubleToString(up, 0) + " {u}st{u} kapan{i}{s}")
                                   : ("sat{i}{s} i{c}in " + DoubleToString(lo, 0) + " alt{i} kapan{i}{s}");
      SetStatus(TimeToString(iTime(_Symbol, InpSignalTF, 0), TIME_MINUTES) + " kontrol: sinyal yok, " + need, CLR_YELLOW);
      return;
   }
   if(g_userPaused) return;
   g_pendDir = sig; g_pendBar = iTime(_Symbol, InpSignalTF, 0);
   if(TradingAllowed() && OpenTrade(sig, InpMagic, InpSLATR, "")) g_pendDir = 0;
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
   PRect("bg",  x, y, PNL_W, 611, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("BTC {U}{C} KURAL BOT"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TfName(InpSignalTF) + TR("  S{u}r{u}m 13"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye");
   PRow("eq",   x, y + 125, "Varl{i}k");
   PRow("lev",  x, y + 146, "Algo Trading");
   PRow("risk", x, y + 167, "{I}{s}lem ba{s}{i} risk");

   PSection("s_pos", x, y + 195, "POZ{I}SYONLAR");
   PRow("dir",  x, y + 219, "Trend (A)");
   PRow("ent",  x, y + 240, "A giri{s} / stop");
   PRow("sl",   x, y + 261, "H{i}zl{i} hareket (B)");
   PRow("bnd",  x, y + 282, "Bant k{i}r{i}l{i}m{i} (C)");
   PRow("flt",  x, y + 303, "Anl{i}k K/Z (A+B+C)");

   PSection("s_mkt", x, y + 331, "P{I}YASA");
   PRow("cost", x, y + 355, "Spread / limit");
   PRow("reg",  x, y + 376, TfName(InpTrendTF) + " trend (EMA" + IntegerToString(InpTrendEMA) + ")");
   PRow("up",   x, y + 397, TfName(InpSignalTF) + " al{i}{s} tetik (A)");
   PRow("lo",   x, y + 418, TfName(InpSignalTF) + " sat{i}{s} tetik (A)");
   PRow("bst",  x, y + 439, "H{i}zl{i} hareket e{s}i{g}i (B)");
   PRow("bb",   x, y + 460, "Bant {u}st / alt (C)");
   PRow("atr",  x, y + 481, "ATR(" + TfName(InpSignalTF) + ") / stop");

   PSection("s_st", x, y + 509, "SONU{C}LAR");
   PRow("day",  x, y + 533, "Bug{u}n K/Z (i{s}lem)");
   PRow("all",  x, y + 554, "Toplam K/Z (i{s}lem, kazan{c})");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 577, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 577, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

void UpdatePanel()
{
   UpdateStats();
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
   PSetText("risk_v", "%" + DoubleToString(InpRiskPct, 2) + "  (" + Money(bal * InpRiskPct / 100.0, false) + ")", CLR_TEXT);

   double fltAll = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) fltAll += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   if(pos != 0 && PositionSelectByTicket(ticket))
   {
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL);
      double vol  = PositionGetDouble(POSITION_VOLUME);
      PSetText("dir_v", (pos > 0 ? ShortToString(0x25B2) + " LONG " : ShortToString(0x25BC) + " SHORT ") + DoubleToString(vol, 2), pos > 0 ? CLR_GREEN : CLR_RED);
      PSetText("ent_v", DoubleToString(open, _Digits) + " / " + (sl > 0.0 ? DoubleToString(sl, _Digits) : "-"), CLR_TEXT);
   }
   else
   {
      PSetText("dir_v", "Yok", CLR_MUTED);
      PSetText("ent_v", "-", CLR_MUTED);
   }
   ulong tb;
   int pb = OurPositionM(MagicB(), tb);
   if(!g_burstOn) PSetText("sl_v", TR("Kapal{i}"), CLR_MUTED);
   else if(pb != 0 && PositionSelectByTicket(tb))
   {
      int sh = iBarShift(_Symbol, InpSignalTF, (datetime)PositionGetInteger(POSITION_TIME), false);
      int left = (int)((InpBurstHoldBars - sh) * PeriodSeconds(InpSignalTF) / 60);
      PSetText("sl_v", (pb > 0 ? ShortToString(0x25B2) + " LONG " : ShortToString(0x25BC) + " SHORT ") +
               DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + ", ~" + IntegerToString(MathMax(0, left)) + " dk", pb > 0 ? CLR_GREEN : CLR_RED);
   }
   else PSetText("sl_v", "Yok", CLR_MUTED);
   ulong tcb;
   int pc = OurPositionM(MagicC(), tcb);
   if(!g_bandOn) PSetText("bnd_v", TR("Kapal{i}"), CLR_MUTED);
   else if(pc != 0 && PositionSelectByTicket(tcb))
      PSetText("bnd_v", (pc > 0 ? ShortToString(0x25B2) + " LONG " : ShortToString(0x25BC) + " SHORT ") +
               DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + TR(", {c}{i}k{i}{s} ") + DoubleToString(g_bbMid, 0), pc > 0 ? CLR_GREEN : CLR_RED);
   else PSetText("bnd_v", "Yok", CLR_MUTED);
   if(pos == 0 && pb == 0 && pc == 0) PSetText("flt_v", "-", CLR_MUTED);
   else PSetText("flt_v", Money(fltAll, true), fltAll > 0 ? CLR_GREEN : (fltAll < 0 ? CLR_RED : CLR_TEXT));

   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);
   if(g_regime > 0)      PSetText("reg_v", ShortToString(0x25B2) + TR(" YUKARI"), CLR_GREEN);
   else if(g_regime < 0) PSetText("reg_v", ShortToString(0x25BC) + TR(" A{S}A{G}I"), CLR_RED);
   else                  PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   PSetText("up_v",  g_dHi > 0.0 ? DoubleToString(g_dHi, _Digits) : "-", g_regime > 0 ? CLR_GREEN : CLR_MUTED);
   PSetText("lo_v",  g_dLo > 0.0 ? DoubleToString(g_dLo, _Digits) : "-", g_regime < 0 ? CLR_RED : CLR_MUTED);
   double c1p = iClose(_Symbol, InpSignalTF, 1);
   if(g_burstOn && g_bSd > 0.0 && c1p > 0.0)
      PSetText("bst_v", ShortToString(0x00B1) + Money(c1p * (MathExp(InpBurstK * g_bSd) - 1.0), false) + "  (son " + Money(c1p * (MathExp(g_bRet) - 1.0), true) + ")",
               MathAbs(g_bRet) > InpBurstK * g_bSd ? CLR_YELLOW : CLR_TEXT);
   else PSetText("bst_v", "-", CLR_MUTED);
   if(g_bandOn && g_bbMid > 0.0)
      PSetText("bb_v", DoubleToString(g_bbUp, 0) + " / " + DoubleToString(g_bbLo, 0), g_regime > 0 ? CLR_GREEN : (g_regime < 0 ? CLR_RED : CLR_TEXT));
   else PSetText("bb_v", g_bandOn ? "-" : TR("Kapal{i}"), CLR_MUTED);
   PSetText("atr_v", g_atr > 0.0 ? DoubleToString(g_atr, _Digits) + "  /  " + DoubleToString(g_atr * InpSLATR, _Digits) : "-", CLR_TEXT);

   PSetText("day_v", Money(g_todayPL, true) + "  (" + IntegerToString(g_todayTrades) + ")",
            g_todayPL > 0 ? CLR_GREEN : (g_todayPL < 0 ? CLR_RED : CLR_TEXT));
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
         yes = (MessageBox(TR("Botun t{u}m a{c}{i}k pozisyonlar{i} kapat{i}ls{i}n m{i}?"), "BTC Uc Kural Bot",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes)
      {
         for(int i = PositionsTotal() - 1; i >= 0; i--)
         {
            ulong tt = PositionGetTicket(i);
            if(tt != 0 && IsOurs()) trade.PositionClose(tt);
         }
         Print("Kullanici: tum pozisyonlar kapatildi");
      }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpBandPeriod < 2 || InpBandK <= 0.0 || InpBandSLATR <= 0.0 ||
      InpBurstK <= 0.0 || InpBurstHoldBars < 1 || InpBurstSLATR <= 0.0 || InpBurstDays < 2 || InpDonchian < 2 || InpSLATR <= 0.0 || InpTrailATR <= 0.0 || InpATRPeriod < 1 ||
      InpTrendEMA < 2 || InpRiskPct <= 0.0)
   {
      Print("BTC_13_Uc_Kural: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   g_atrHandle = iATR(_Symbol, InpSignalTF, InpATRPeriod);
   if(g_atrHandle == INVALID_HANDLE)
   {
      Print("BTC_13_Uc_Kural: ATR olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }
   g_emaHandle = iMA(_Symbol, InpTrendTF, InpTrendEMA, 0, MODE_EMA, PRICE_CLOSE);
   if(g_emaHandle == INVALID_HANDLE)
   {
      Print("BTC_13_Uc_Kural: EMA olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }

   g_bbHandle = iBands(_Symbol, InpSignalTF, InpBandPeriod, 0, InpBandK, PRICE_CLOSE);
   if(g_bbHandle == INVALID_HANDLE)
   {
      Print("BTC_13_Uc_Kural: Bollinger olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }

   g_burstOn = InpBurstOn;
   g_bandOn  = InpBandOn;
   if((g_burstOn || g_bandOn) && AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      g_burstOn = false;
      g_bandOn  = false;
      Print("BTC_13_Uc_Kural: hesap Hedge degil, B ve C kapatildi; sadece A calisir.");
   }
   UpdateBurst();
   g_lastBar = iTime(_Symbol, InpSignalTF, 0);   // ilk sinyal icin sonraki mum kapanisini bekle
   ReadSignalBar();
   UpdateRegime();
   if(g_bandOn) ReadBands();
   ulong t;
   int pos = OurPosition(t);
   if(pos != 0) SetStatus(pos > 0 ? "LONG a{c}{i}k, iz s{u}ren stop" : "SHORT a{c}{i}k, iz s{u}ren stop", CLR_GREEN);
   else         SetStatus("{I}lk kontrol " + TimeToString(iTime(_Symbol, InpSignalTF, 0) + PeriodSeconds(InpSignalTF), TIME_MINUTES) +
                          " (" + TfName(InpSignalTF) + " kapan{i}{s}{i})", CLR_MUTED);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_13_Uc_Kural basladi: ", _Symbol, " risk %", DoubleToString(InpRiskPct, 2),
         " maks maliyet %", DoubleToString(InpMaxCostPct, 3), " kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_atrHandle != INVALID_HANDLE) IndicatorRelease(g_atrHandle);
   if(g_emaHandle != INVALID_HANDLE) IndicatorRelease(g_emaHandle);
   if(g_bbHandle != INVALID_HANDLE) IndicatorRelease(g_bbHandle);
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTimer()
{
   // gosterge verisi acilista hazir degilse panel seviyeleri icin tekrar dene
   if(g_dHi <= 0.0 || g_regime == 0) { ReadSignalBar(); UpdateRegime(); }
   if(g_bandOn && g_bbMid <= 0.0) ReadBands();
   UpdatePanel();
}

void OnTick()
{
   datetime bar = iTime(_Symbol, InpSignalTF, 0);
   if(bar == 0) return;
   if(bar != g_lastBar)
   {
      g_lastBar = bar;
      g_pendDir = 0; g_pendDirB = 0; g_pendDirC = 0;
      OnNewBar();
      return;
   }
   // giris gonderilemediyse (orn. o an spread yuksek) ayni mumun ilk saniyelerinde tekrar dene
   if(g_userPaused || TimeCurrent() < g_errorUntil) return;
   ulong t;
   if(g_pendDir != 0)
   {
      if(OurPosition(t) != 0 || bar != g_pendBar || TimeCurrent() - bar > InpEntryWindowSec) g_pendDir = 0;
      else if(TradingAllowed() && OpenTrade(g_pendDir, InpMagic, InpSLATR, "")) g_pendDir = 0;
   }
   if(g_pendDirB != 0)
   {
      if(OurPositionM(MagicB(), t) != 0 || bar != g_pendBarB || TimeCurrent() - bar > InpEntryWindowSec) g_pendDirB = 0;
      else if(TradingAllowed() && OpenTrade(g_pendDirB, MagicB(), InpBurstSLATR, "-B")) g_pendDirB = 0;
   }
   if(g_pendDirC != 0)
   {
      if(OurPositionM(MagicC(), t) != 0 || bar != g_pendBarC || TimeCurrent() - bar > InpEntryWindowSec) g_pendDirC = 0;
      else if(TradingAllowed() && OpenTrade(g_pendDirC, MagicC(), InpBandSLATR, "-C")) g_pendDirC = 0;
   }
}
