//+------------------------------------------------------------------+
//|                                   BTC_20_Volatilite_Sistemi.mq5  |
//|   GitHub'dan: freqtrade VolatilitySystem, M15 + 2 ATR stop SURUM 20|
//+------------------------------------------------------------------+
//
// ISTEK (12 Aralik 2026): "En mantikli GitHub arastir bol islemli guzel bot bul".
//
// KAYNAK: github.com/freqtrade/freqtrade-strategies (GPL-3.0),
//   user_data/strategies/futures/VolatilitySystem.py (fikir: TradingView
//   "Volatility System" 3hhs0XbR). Bu dosya o kurali MQL5'e yeniden yazar.
//   Orijinal: 3 saatlik mum, degisim > 2 x ATR(14) -> LONG, < -2 x ATR ->
//   SHORT, ters sinyalde ters cevir, ayni yonde yeni sinyalde 1 ek birim,
//   zarar durdurma YOK.
// BU SURUM: ayni kural M15 mumda (daha cok islem) + her birime 2 x ATR stop.
//   M15 ve 2 ATR, onceden yazilan kuralla SECILDI: 2022-2024 her yil stres
//   maliyette (%0.03) artida olanlardan; sonra 2025-2026'ya bakildi.
//
// GITHUB'DA TEST EDILEN DIGERLERI (Tools/research/github_strat.py, grid_test.py,
//  0.01 lot, spread %0.0136, 2022-01 .. 2026-11):
//   Scalp (1m, gunde 13.4 islem)     -1025 $   her yil eksi
//   SmoothScalp / CofiBit (gunde 2.4)  +12 / -9 $, stres maliyette -323 / -343
//   Strategy001-004, Simple, MACD, CMCWinner, BinHV27, Quickie: toplam eksi
//   BinHV45, ClucMay, CombinedBinHAndCluc, Low_BB: kar az, gunde 0.00-0.05 islem
//   GridMaster Pro izgara (kod yazildigi haliyle calismaz; niyet edilen
//    izgara): adim 0.5 ATR gunde 48 islem, her yil yaklasik -2000 $
//   VolatilitySystem (3 saat, orijinal): +795 $ ama gunde 0.09 islem
//
// BU SURUMUN TESTI (Tools/research/volsys_stop.py, volsys_hesap.py; bu EA'nin
//  mantigi bire bir; Binance BTCUSDT 1m, fiyat 47 000 $ olcekli, swap %0.03/gun):
//  0.01 lot:   2022 +244  2023 +336  2024 +474 | 2025 +387  2026 +270 $
//  stres %0.03: +205  +286  +433 | +343  +225 $
//  Gunde 1.6 islem, kazanan gun %36, pozitif ay 36/58, en buyuk dusus 239 $,
//  en kotu gun -49 $, ortalama gun +0.96 $ (0.01 lot).
//  Orijinal (stopsuz) M15: ayni yillar +116 +430 +352 | +462 +153, dusus 422 $.
//  200 $ hesap, 0.01 lot, 57 farkli ay basi baslangic: 0/57 bitti,
//   son bakiye medyani 1 319 $ (25-75%: 549 - 1 533). 0.02 lot: 8/57 bitti.
//  1-10 Aralik 2026 (hic bakilmamis veri, 3-5 Aralik coku 59 600 -> 41 100):
//   200 $ / 0.01 lot -> 98 $ (en dusuk 86 $), 19 islem. 0.02 lot -> hesap biter.
//  Gunluk +200 $: 0.20 lot ile gunlerin %27.8'inde gun icinde +200 goruldu,
//   %14.6'sinda -200 $ goruldu; ortalama gun +19 $. Ortalama gun 200 $ icin
//   ~2.1 lot gerekir, en buyuk dusus ~50 000 $ olur (en az 50-100 bin $ hesap).
//  Gecmis sonuc gelecegi garanti etmez. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational BTC Volatility System Bot (rule from freqtrade-strategies, GPL-3.0)"
#property version   "20.00"

#include <Trade\Trade.mqh>

//--- Sistem
input ENUM_TIMEFRAMES InpSignalTF       = PERIOD_M15; // Sinyal zaman dilimi (grafikten bagimsiz)
input int             InpATRPeriod      = 14;         // ATR periyodu (Wilder, testteki gibi)
input double          InpATRMult        = 2.0;        // Esik: mum degisimi > carpan x ATR
input double          InpStopATR        = 2.0;        // Birim stopu = giris -/+ bu x ATR (0 = orijinal, stop yok)
input bool            InpAddUnit        = true;       // Ayni yonde yeni sinyalde 1 ek birim (orijinaldeki gibi)
//--- Lot / maliyet
input double          InpLot            = 0.01;       // Lot (her birim). 200 $ icin testte guvenli: 0.01
input double          InpAutoLotUSD     = 0.0;        // >0: her bu kadar $ bakiye icin InpLot (orn. 300)
input double          InpMaxLot         = 5.0;        // Maksimum lot
input double          InpMaxCostPct     = 0.030;      // Maks. maliyet % (spread+komisyon) yeni giriste. 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus)
input int             InpEntryWindowSec = 60;         // Sinyalden sonra giris deneme suresi (sn)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
input int             InpDayStartHour   = 5;          // "Bugun" sayaci baslangici, sunucu saati (5 = 08:00 TR)
//--- Genel
input ulong           InpMagic          = 20261238;   // Magic (1. birim); 2. birim +1
input string          InpComment        = "BTC-VS";   // Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi

#define NB 600          // ATR icin okunan kapanmis mum sayisi

CTrade   trade;
datetime g_lastBar    = 0;
bool     g_dataOk     = false;
double   g_atr        = 0.0;      // sinyal mumundan bir onceki mumun ATR'si (esik ve stop bununla)
double   g_chg        = 0.0;      // son kapanmis mumun degisimi (close - onceki close)
double   g_thr        = 0.0;      // esik = carpan x ATR
int      g_sig        = 0;        // son kapanmis mumun sinyali
int      g_prevSig    = 0;        // ondan onceki mumun sinyali (ek birim icin)
double   g_lastClose  = 0.0;
bool     g_hedge      = true;
int      g_pendDir    = 0;
int      g_pendUnit   = -1;
datetime g_pendBar    = 0;
datetime g_errorUntil = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0;
datetime g_statsAt = 0;
string   g_lastEvent = "-";

const string PNL = "VSPNL_";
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

string TfName(ENUM_TIMEFRAMES tf)
{
   string t = EnumToString(tf);
   if(StringFind(t, "PERIOD_") == 0) t = StringSubstr(t, 7);
   return t;
}

string Arrow(int d) { return (d > 0) ? ShortToString(0x25B2) : ShortToString(0x25BC); }

//+------------------------------------------------------------------+
//| Temel yardimcilar                                                  |
//+------------------------------------------------------------------+
ulong UnitMagic(int u) { return InpMagic + (ulong)u; }

bool IsOurMagic(long m) { return (m == (long)InpMagic || m == (long)InpMagic + 1); }

bool IsOurs()
{
   return (IsOurMagic(PositionGetInteger(POSITION_MAGIC)) && PositionGetString(POSITION_SYMBOL) == _Symbol);
}

// birim u (0/1) pozisyonu: yon (+1/-1/0) ve bilet
int UnitPos(int u, ulong &ticket)
{
   ticket = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != (long)UnitMagic(u) || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      ticket = t;
      return (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
   }
   return 0;
}

// botun su anki yonu (hangi birim acik olursa)
int CurrentDir()
{
   ulong t;
   int d = UnitPos(0, t);
   if(d != 0) return d;
   return UnitPos(1, t);
}

int CountOpen()
{
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t != 0 && IsOurs()) n++;
   }
   return n;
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

// Lot: sabit InpLot; InpAutoLotUSD > 0 ise her InpAutoLotUSD $ bakiye icin InpLot
double CalcLot()
{
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 0.01;
   double lot = InpLot;
   if(InpAutoLotUSD > 0.0)
   {
      double m = MathFloor(AccountInfoDouble(ACCOUNT_BALANCE) / InpAutoLotUSD);
      if(m < 1.0) m = 1.0;
      lot = InpLot * m;
   }
   if(lot > InpMaxLot) lot = InpMaxLot;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   lot = MathFloor(lot / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   return NormalizeDouble(lot, LotDigits(step));
}

double CostPct(double bid, double ask)
{
   if(bid <= 0.0) return 999.0;
   double contract = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   if(contract <= 0.0) contract = 1.0;
   return ((ask - bid) / bid + InpCommissionLot / (contract * bid)) * 100.0;
}

//+------------------------------------------------------------------+
//| Sinyal: son kapanmis mumun degisimi vs carpan x ATR(onceki mum)   |
//| ATR Wilder (TA-Lib ile ayni); MT5 iATR basit ortalama oldugu icin |
//| burada mumlardan hesaplanir.                                       |
//+------------------------------------------------------------------+
bool ReadSignal()
{
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int got = CopyRates(_Symbol, InpSignalTF, 1, NB, r);          // r[0] en eski ... r[got-1] = son kapanmis mum
   if(got < InpATRPeriod + 30) { g_dataOk = false; return false; }
   double tr[], atr[];
   ArrayResize(tr, got); ArrayResize(atr, got);
   tr[0] = r[0].high - r[0].low; atr[0] = 0.0;
   for(int j = 1; j < got; j++)
   {
      double a = r[j].high - r[j].low;
      double b = MathAbs(r[j].high - r[j - 1].close);
      double c = MathAbs(r[j].low - r[j - 1].close);
      tr[j] = MathMax(a, MathMax(b, c));
      atr[j] = 0.0;
   }
   int N = InpATRPeriod;
   double s = 0.0;
   for(int j = 1; j <= N; j++) s += tr[j];
   atr[N] = s / N;
   for(int j = N + 1; j < got; j++) atr[j] = (atr[j - 1] * (N - 1) + tr[j]) / N;

   int L = got - 1;                                              // son kapanmis mum
   g_lastClose = r[L].close;
   g_chg  = r[L].close - r[L - 1].close;
   g_atr  = atr[L - 1];
   g_thr  = InpATRMult * g_atr;
   g_sig  = (g_chg > g_thr) ? 1 : ((-g_chg > g_thr) ? -1 : 0);
   double chg2 = r[L - 1].close - r[L - 2].close, thr2 = InpATRMult * atr[L - 2];
   g_prevSig = (chg2 > thr2) ? 1 : ((-chg2 > thr2) ? -1 : 0);
   g_dataOk = (g_atr > 0.0);
   return g_dataOk;
}

//+------------------------------------------------------------------+
//| Istatistik                                                         |
//+------------------------------------------------------------------+
datetime DayKeyNow()
{
   long off = (long)InpDayStartHour * 3600;
   long t = (long)TimeCurrent() - off;
   if(t < 0) t = 0;
   return (datetime)(t / 86400 * 86400 + off);
}

void UpdateStats(bool force)
{
   if(!force && TimeCurrent() - g_statsAt < 5) return;
   g_statsAt = TimeCurrent();
   datetime dk = DayKeyNow();
   double all = 0, today = 0; int n = 0, w = 0, nt = 0;
   if(HistorySelect(0, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         if(!IsOurMagic(HistoryDealGetInteger(d, DEAL_MAGIC))) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         all += p; n++; if(p > 0.0) w++;
         if((datetime)HistoryDealGetInteger(d, DEAL_TIME) >= dk) { today += p; nt++; }
      }
   }
   g_allPL = all; g_allTrades = n; g_allWins = w; g_todayPL = today; g_todayTrades = nt;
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

double StopRiskUSD(double lot)
{
   MqlTick tk;
   if(InpStopATR <= 0.0 || !SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0 || g_atr <= 0.0) return 0.0;
   return lot * LossPerLot(true, tk.ask, tk.ask - InpStopATR * g_atr);
}

void CloseAllOurs(string why)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs())
      {
         if(trade.PositionClose(tt)) Print("Kapandi (", why, ") bilet ", tt);
         else Print("Kapatma hatasi ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
      }
   }
}

bool OpenUnit(int u, int dir)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0 || g_atr <= 0.0) return false;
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

   double sl = 0.0;
   if(InpStopATR > 0.0)
   {
      double slDist = MathMax(InpStopATR * g_atr, StopsDistance() + (tk.ask - tk.bid));
      sl = NormalizePrice(isBuy ? price - slDist : price + slDist);
      if(sl <= 0.0) return false;
   }
   double lot = CalcLot();
   if(lot <= 0.0) return false;

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   { SetStatus("Yetersiz teminat", CLR_RED); return false; }

   trade.SetExpertMagicNumber(UnitMagic(u));
   string cm = InpComment + "-" + IntegerToString(u + 1);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, 0.0, cm) : trade.Sell(lot, _Symbol, price, sl, 0.0, cm);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print("[birim ", u + 1, "] ", (isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            (sl > 0.0 ? " SL " + DoubleToString(sl, _Digits) : " stopsuz"), " maliyet %", DoubleToString(cost, 4));
      g_lastEvent = TimeToString(TimeCurrent(), TIME_MINUTES) + (isBuy ? " LONG" : " SHORT") + " birim " + IntegerToString(u + 1);
      SetStatus(isBuy ? "LONG a{c}{i}ld{i} (birim " + IntegerToString(u + 1) + ")" : "SHORT a{c}{i}ld{i} (birim " + IntegerToString(u + 1) + ")", CLR_GREEN);
      return true;
   }
   Print("[birim ", u + 1, "] emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + 5;
   return false;
}

// Mum kapanisinda sinyal islemi (test ile ayni sira):
//  ters sinyal -> hepsini kapat; pozisyon yoksa 1. birimi ac;
//  ayni yonde YENI sinyal (onceki mumda ayni yon sinyal yok) -> bos birimi ac (en fazla 2)
void Process()
{
   int s = g_sig;
   if(s == 0) return;
   int dir = CurrentDir();
   if(dir == -s)
   {
      CloseAllOurs("ters sinyal");
      dir = CurrentDir();
      if(dir != 0) { SetStatus("Kapatma bekleniyor", CLR_ORANGE); return; }
   }
   if(g_userPaused) return;
   int unit = -1;
   ulong t0, t1;
   if(dir == 0) unit = 0;
   else if(dir == s && InpAddUnit && g_hedge && g_prevSig != s)
   {
      if(UnitPos(0, t0) == 0)      unit = 0;
      else if(UnitPos(1, t1) == 0) unit = 1;
   }
   if(unit < 0) return;
   g_pendDir = s; g_pendUnit = unit; g_pendBar = iTime(_Symbol, InpSignalTF, 0);
   if(TradingAllowed() && OpenUnit(unit, s)) { g_pendDir = 0; g_pendUnit = -1; }
}

void OnNewBar()
{
   if(!ReadSignal()) { SetStatus(TfName(InpSignalTF) + " verisi bekleniyor", CLR_MUTED); return; }
   Process();
   Print("[", TimeToString(iTime(_Symbol, InpSignalTF, 1), TIME_MINUTES), " ", TfName(InpSignalTF), "] kapanis ",
         DoubleToString(g_lastClose, 2), " degisim ", DoubleToString(g_chg, 2), " esik +/-", DoubleToString(g_thr, 2),
         " (ATR ", DoubleToString(g_atr, 2), ") sinyal ", (g_sig > 0 ? "AL" : (g_sig < 0 ? "SAT" : "-")),
         " | acik ", CountOpen());
   int dir = CurrentDir();
   if(g_pendDir != 0) return;
   if(dir != 0) SetStatus(IntegerToString(CountOpen()) + (dir > 0 ? " LONG birim a{c}{i}k" : " SHORT birim a{c}{i}k"), dir > 0 ? CLR_GREEN : CLR_RED);
   else SetStatus("Sinyal bekleniyor: |de{g}i{s}im| > " + DoubleToString(g_thr, 0), CLR_YELLOW);
}

//+------------------------------------------------------------------+
//| Panel                                                              |
//+------------------------------------------------------------------+
void UpdatePanel();

void BuildPanel()
{
   long dpi = TerminalInfoInteger(TERMINAL_SCREEN_DPI);
   g_dpi = (dpi > 96) ? dpi / 96.0 : 1.0;
   ChartSetInteger(0, CHART_FOREGROUND, false);
   Comment("");

   int x = InpPanelX, y = InpPanelY;
   PRect("bg",  x, y, PNL_W, 510, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("BTC VOLAT{I}L{I}TE S{I}STEM{I}"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TfName(InpSignalTF) + TR("  S{u}r{u}m 20"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 8, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye / Varl{i}k");
   PRow("lev",  x, y + 125, "Algo Trading");
   PRow("risk", x, y + 146, "Lot / stop riski (birim)");
   PRow("cost", x, y + 167, "Spread / limit");

   PSection("s_sys", x, y + 195, "S{I}STEM (" + TfName(InpSignalTF) + ", " + DoubleToString(InpATRMult, 1) + " x ATR " + IntegerToString(InpATRPeriod) + ")");
   PRow("chg",  x, y + 219, "Son mum de{g}i{s}imi / e{s}ik");
   PRow("atr",  x, y + 240, "ATR / stop mesafesi");
   PRow("sig",  x, y + 261, "Son sinyal");
   PRow("evt",  x, y + 282, "Son i{s}lem");

   PSection("s_pos", x, y + 310, "POZ{I}SYON");
   PRow("u1",   x, y + 334, "Birim 1");
   PRow("u2",   x, y + 355, "Birim 2 (ek)");
   PRow("flt",  x, y + 376, "Anl{i}k K/Z");

   PSection("s_st", x, y + 404, "SONU{C}LAR");
   PRow("day",  x, y + 428, "Bug{u}n (" + IntegerToString((InpDayStartHour + 3) % 24) + ":00 TR'den) K/Z, i{s}lem");
   PRow("all",  x, y + 449, "Toplam K/Z (i{s}lem, kazanan)");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 474, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 474, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

void UnitText(int u, string key)
{
   ulong t;
   int p = UnitPos(u, t);
   if(p != 0 && PositionSelectByTicket(t))
   {
      double pr = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      double sl = PositionGetDouble(POSITION_SL);
      PSetText(key, Arrow(p) + (p > 0 ? " LONG " : " SHORT ") + DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + "  " +
               Money(pr, true) + (sl > 0.0 ? "  SL " + DoubleToString(sl, 0) : ""), p > 0 ? CLR_GREEN : CLR_RED);
   }
   else PSetText(key, "Yok", CLR_MUTED);
}

void UpdatePanel()
{
   UpdateStats(false);
   if(!g_panelOn) return;

   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   double eq  = AccountInfoDouble(ACCOUNT_EQUITY);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);

   string st = g_userPaused ? TR("Durduruldu (yeni i{s}lem yok, ters sinyalde kapat{i}r)") : TR(g_status);
   color  sc = g_userPaused ? CLR_ORANGE : g_statusClr;
   PSetText("dot", ShortToString(0x25CF), sc);
   PSetText("status", st, sc);

   PSetText("bal_v", Money(bal, false) + " / " + Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   bool algoOn = TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) != 0 && MQLInfoInteger(MQL_TRADE_ALLOWED) != 0;
   PSetText("lev_v", algoOn ? TR("A{C}IK") : TR("KAPALI - d{u}{g}meye bas"), algoOn ? CLR_GREEN : CLR_RED);
   double lot = CalcLot();
   if(InpStopATR > 0.0 && g_atr > 0.0 && bid > 0.0)
   {
      double rk = StopRiskUSD(lot), pct = (bal > 0.0) ? 100.0 * rk / bal : 0.0;
      PSetText("risk_v", DoubleToString(lot, 2) + " lot / " + DoubleToString(rk, 2) + " $ (%" + DoubleToString(pct, 1) + ")",
               pct > 10.0 ? CLR_RED : CLR_TEXT);
   }
   else PSetText("risk_v", DoubleToString(lot, 2) + TR(" lot / stopsuz"), InpStopATR > 0.0 ? CLR_TEXT : CLR_ORANGE);
   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);

   if(!g_dataOk)
   {
      PSetText("chg_v", TR("veri bekleniyor"), CLR_MUTED);
      PSetText("atr_v", "-", CLR_MUTED);
      PSetText("sig_v", "-", CLR_MUTED);
   }
   else
   {
      PSetText("chg_v", (g_chg >= 0 ? "+" : "") + DoubleToString(g_chg, 0) + " / " + ShortToString(0x00B1) + DoubleToString(g_thr, 0),
               MathAbs(g_chg) > g_thr ? (g_chg > 0 ? CLR_GREEN : CLR_RED) : CLR_TEXT);
      PSetText("atr_v", DoubleToString(g_atr, 0) + " / " + (InpStopATR > 0.0 ? DoubleToString(InpStopATR * g_atr, 0) : TR("stop yok")), CLR_TEXT);
      if(g_sig > 0)      PSetText("sig_v", Arrow(1) + " AL", CLR_GREEN);
      else if(g_sig < 0) PSetText("sig_v", Arrow(-1) + " SAT", CLR_RED);
      else               PSetText("sig_v", TR("yok (e{s}ik a{s}{i}lmad{i})"), CLR_MUTED);
   }
   PSetText("evt_v", g_lastEvent, CLR_TEXT);

   UnitText(0, "u1_v");
   UnitText(1, "u2_v");
   double flt = 0.0; int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) { flt += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP); n++; }
   }
   if(n == 0) PSetText("flt_v", "-", CLR_MUTED);
   else PSetText("flt_v", Money(flt, true), flt > 0 ? CLR_GREEN : (flt < 0 ? CLR_RED : CLR_TEXT));

   PSetText("day_v", Money(g_todayPL, true) + "  (" + IntegerToString(g_todayTrades) + ")",
            g_todayPL > 0 ? CLR_GREEN : (g_todayPL < 0 ? CLR_RED : CLR_TEXT));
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
         yes = (MessageBox(TR("Botun t{u}m a{c}{i}k pozisyonlar{i} kapat{i}ls{i}n m{i}?"), "BTC Volatilite Sistemi",
                           MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes) { CloseAllOurs("kullanici"); Print("Kullanici: tum pozisyonlar kapatildi"); }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpATRPeriod < 1 || InpATRPeriod > 200 || InpATRMult <= 0.0 || InpStopATR < 0.0 || InpLot <= 0.0 ||
      InpAutoLotUSD < 0.0 || InpDayStartHour < 0 || InpDayStartHour > 23)
   {
      Print("BTC_20_Volatilite_Sistemi: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   g_hedge = (AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING);
   if(!g_hedge) Print("BTC_20: hesap Hedge degil, ek birim kapali (tek pozisyon).");

   g_lastBar = iTime(_Symbol, InpSignalTF, 0);   // ilk sinyal icin sonraki mum kapanisini bekle
   ReadSignal();
   UpdateStats(true);
   SetStatus("{I}lk kontrol " + TimeToString(iTime(_Symbol, InpSignalTF, 0) + PeriodSeconds(InpSignalTF), TIME_MINUTES) +
             " (" + TfName(InpSignalTF) + " kapan{i}{s}{i})", CLR_MUTED);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_20_Volatilite_Sistemi basladi: ", _Symbol, " ", TfName(InpSignalTF), " lot ", DoubleToString(CalcLot(), 2),
         " esik ", DoubleToString(InpATRMult, 1), " x ATR(", InpATRPeriod, ") stop ", DoubleToString(InpStopATR, 1),
         " x ATR, ek birim ", (InpAddUnit && g_hedge ? "acik" : "kapali"), " kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTimer()
{
   if(!g_dataOk) ReadSignal();
   UpdatePanel();
}

void OnTick()
{
   datetime bar = iTime(_Symbol, InpSignalTF, 0);
   if(bar == 0) return;
   if(bar != g_lastBar)
   {
      g_lastBar = bar;
      g_pendDir = 0; g_pendUnit = -1;
      OnNewBar();
      return;
   }
   // giris gonderilemediyse (orn. o an spread yuksek) ayni mumun ilk saniyelerinde tekrar dene
   if(g_pendDir == 0 || g_userPaused || TimeCurrent() < g_errorUntil) return;
   ulong t;
   if(bar != g_pendBar || TimeCurrent() - bar > InpEntryWindowSec || UnitPos(g_pendUnit, t) != 0 ||
      (CurrentDir() != 0 && CurrentDir() != g_pendDir))
   { g_pendDir = 0; g_pendUnit = -1; return; }
   if(TradingAllowed() && OpenUnit(g_pendUnit, g_pendDir)) { g_pendDir = 0; g_pendUnit = -1; }
}
