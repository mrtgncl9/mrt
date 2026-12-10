//+------------------------------------------------------------------+
//|                                 BTC_02_Trend_Breakout_H1.mq5  |
//|     H1 Bollinger kirilim trend takipcisi (test edilmis)  SURUM 2 |
//+------------------------------------------------------------------+
//
// STRATEJI (5 yillik BTC verisinde test edildi - README'ye bakin)
// ---------------------------------------------------------------
//   Her yeni H1 mumunda, KAPANMIS son muma bakilir:
//   - Pozisyon yoksa:
//       kapanis > Bollinger(50, 2.5) ust bandi  -> BUY
//       kapanis < Bollinger(50, 2.5) alt bandi  -> SELL
//     Stop loss = giris -/+ 1.5 x ATR(14, H1). Take profit YOK.
//   - Pozisyon varsa:
//       BUY  : kapanis orta bandin (SMA50) altina inerse kapat
//       SELL : kapanis orta bandin ustune cikarsa kapat
//   Ayni anda tek pozisyon. Martingale / grid / ortalama YOK.
//
//   Bu bir TREND TAKIP sistemidir: islemlerin ~%75'i kucuk zararla
//   kapanir, kar az sayidaki buyuk trend hareketinden gelir. Ust uste
//   10-15 zarar normaldir. Haftada ~3 islem.
//
// LOT / RISK
// ----------
//   Lot = bakiye x InpRiskPct / (stop mesafesinin 1 lottaki zarari).
//   Hesaplanan lot minimum lotun altinda kalirsa minimum lot kullanilir,
//   ancak o lotla risk InpMaxRiskPct'yi asiyorsa islem ACILMAZ.
//   (BTC'de min lot 0.01 ve stop ~600 $ -> 0.01 lotta risk ~6 $.)
//
// RESTART GUVENLIGI
// -----------------
//   Pozisyon bilgisi her zaman sunucudan okunur. EA ilk yuklendiginde
//   o anki mumu "islenmis" sayar, sinyal icin bir SONRAKI mum kapanisini
//   bekler (eski sinyale gec girmez).
//+------------------------------------------------------------------+
#property copyright "Educational BTC Trend Breakout EA"
#property version   "2.00"

#include <Trade\Trade.mqh>

enum ENUM_TB_DIR
{
   TB_BOTH = 0, // Alis + satis
   TB_LONG = 1, // Sadece alis
   TB_SHORT= 2  // Sadece satis
};

//--- Strateji
input ENUM_TIMEFRAMES InpTF             = PERIOD_H1;  // Zaman dilimi (test: H1)
input int             InpBBPeriod       = 50;         // Bollinger periyodu
input double          InpBBDev          = 2.5;        // Bollinger sapma
input int             InpATRPeriod      = 14;         // ATR periyodu
input double          InpSLATR          = 1.5;        // Stop = ATR x bu deger
input ENUM_TB_DIR     InpDirection      = TB_BOTH;    // Islem yonu
//--- Risk
input double          InpRiskPct        = 1.0;        // Islem basina risk (% bakiye)
input double          InpMaxRiskPct     = 5.0;        // Min lotta izin verilen max risk %
input double          InpMaxLot         = 5.0;        // Maksimum lot
input double          InpMaxSpreadPct   = 0.10;       // Maks. spread (fiyatin %'si)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261211;   // Magic number
input string          InpComment        = "BTC-TREND";// Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi
input bool            InpDrawLevels     = true;       // Bant seviyelerini grafikte ciz

CTrade   trade;
int      g_bbHandle   = INVALID_HANDLE;
int      g_atrHandle  = INVALID_HANDLE;
datetime g_lastBar    = 0;
int      g_pendDir    = 0;        // gonderilemeyen giris sinyali (+1/-1)
datetime g_pendBar    = 0;
datetime g_errorUntil = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_up = 0, g_mid = 0, g_lo = 0, g_atr = 0, g_close1 = 0;
// istatistik
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0;
datetime g_statsAt = 0;

const string PNL = "TBPNL_";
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

string TfName()
{
   string s = EnumToString(InpTF);
   StringReplace(s, "PERIOD_", "");
   return s;
}


//+------------------------------------------------------------------+
//| Temel yardimcilar                                                  |
//+------------------------------------------------------------------+
bool IsOurs()
{
   return (PositionGetInteger(POSITION_MAGIC) == (long)InpMagic &&
           PositionGetString(POSITION_SYMBOL) == _Symbol);
}

// Acik pozisyonu bulur: yon (+1/-1/0) ve ticket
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

// 1 lotun, entry -> sl arasindaki zarari (hesap para birimi)
double LossPerLot(bool isBuy, double entry, double sl)
{
   double p = 0.0;
   ENUM_ORDER_TYPE ot = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(OrderCalcProfit(ot, _Symbol, 1.0, entry, sl, p)) return MathAbs(p);
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tv > 0.0 && ts > 0.0) return MathAbs(entry - sl) / ts * tv;
   return 0.0;
}

// Risk'e gore lot. 0 = islem acilmamali (sebep g_status'ta)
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

// Kapanmis son mumun gosterge degerleri
bool ReadIndicators()
{
   double up[], mid[], lo[], at[];
   ArraySetAsSeries(up, true); ArraySetAsSeries(mid, true);
   ArraySetAsSeries(lo, true); ArraySetAsSeries(at, true);
   if(CopyBuffer(g_bbHandle, 0, 1, 1, mid) < 1) return false;   // BASE_LINE
   if(CopyBuffer(g_bbHandle, 1, 1, 1, up)  < 1) return false;   // UPPER_BAND
   if(CopyBuffer(g_bbHandle, 2, 1, 1, lo)  < 1) return false;   // LOWER_BAND
   if(CopyBuffer(g_atrHandle, 0, 1, 1, at) < 1) return false;
   double cl = iClose(_Symbol, InpTF, 1);
   if(cl <= 0.0 || at[0] <= 0.0) return false;
   g_mid = mid[0]; g_up = up[0]; g_lo = lo[0]; g_atr = at[0]; g_close1 = cl;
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

bool OpenTrade(int dir)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0) return false;
   bool   isBuy = (dir > 0);
   double price = isBuy ? tk.ask : tk.bid;

   if((tk.ask - tk.bid) > price * InpMaxSpreadPct / 100.0)
   { SetStatus("Spread y{u}ksek, bekleniyor", CLR_ORANGE); return false; }

   long tm = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE);
   if(tm == SYMBOL_TRADE_MODE_DISABLED || tm == SYMBOL_TRADE_MODE_CLOSEONLY ||
      (isBuy && tm == SYMBOL_TRADE_MODE_SHORTONLY) || (!isBuy && tm == SYMBOL_TRADE_MODE_LONGONLY))
   { SetStatus("Sembolde i{s}lem kapal{i}", CLR_RED); return false; }

   double slDist = MathMax(InpSLATR * g_atr, StopsDistance() + (tk.ask - tk.bid));
   double sl = NormalizePrice(isBuy ? price - slDist : price + slDist);
   if(sl <= 0.0) return false;

   double lot = RiskLot(isBuy, price, sl);
   if(lot <= 0.0) return false;

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   { SetStatus("Yetersiz teminat", CLR_RED); return false; }

   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, 0.0, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, 0.0, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print((isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " SL ", DoubleToString(sl, _Digits), " (ATR ", DoubleToString(g_atr, _Digits), ")");
      SetStatus(isBuy ? "LONG pozisyon a{c}{i}ld{i}" : "SHORT pozisyon a{c}{i}ld{i}", CLR_GREEN);
      return true;
   }
   Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + 10;
   return false;
}

void OnNewBar()
{
   if(!ReadIndicators()) { SetStatus("G{o}sterge verisi bekleniyor", CLR_MUTED); return; }

   ulong ticket;
   int pos = OurPosition(ticket);
   bool closedNow = false;

   // cikis: orta banda donus
   if(pos == 1 && g_close1 < g_mid)
   {
      if(trade.PositionClose(ticket)) { closedNow = true; Print("LONG kapandi: kapanis orta bandin altinda"); }
   }
   else if(pos == -1 && g_close1 > g_mid)
   {
      if(trade.PositionClose(ticket)) { closedNow = true; Print("SHORT kapandi: kapanis orta bandin ustunde"); }
   }
   if(pos != 0 && !closedNow) { SetStatus(pos > 0 ? "LONG pozisyonda, trend s{u}r{u}yor" : "SHORT pozisyonda, trend s{u}r{u}yor", CLR_GREEN); return; }
   if(closedNow) { SetStatus("Pozisyon kapand{i}, yeni sinyal bekleniyor", CLR_MUTED); return; }

   // giris
   int dir = 0;
   if(g_close1 > g_up && InpDirection != TB_SHORT) dir = 1;
   else if(g_close1 < g_lo && InpDirection != TB_LONG) dir = -1;
   if(dir == 0) { SetStatus("Bant k{i}r{i}l{i}m{i} bekleniyor", CLR_YELLOW); return; }

   if(g_userPaused) { g_pendDir = 0; return; }
   if(!TradingAllowed()) { g_pendDir = dir; g_pendBar = iTime(_Symbol, InpTF, 0); return; }
   if(!OpenTrade(dir)) { g_pendDir = dir; g_pendBar = iTime(_Symbol, InpTF, 0); }
   else g_pendDir = 0;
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
   PRect("bg",  x, y, PNL_W, 548, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, "BTC TREND BREAKOUT", clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("H1  S{u}r{u}m 2"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 9, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye");
   PRow("eq",   x, y + 125, "Varl{i}k");
   PRow("lev",  x, y + 146, "Kald{i}ra{c}");
   PRow("risk", x, y + 167, "{I}{s}lem ba{s}{i} risk");

   PSection("s_pos", x, y + 195, "POZ{I}SYON");
   PRow("dir",  x, y + 219, "Y{o}n");
   PRow("ent",  x, y + 240, "Giri{s} / lot");
   PRow("sl",   x, y + 261, "Stop loss");
   PRow("ext",  x, y + 282, "{C}{i}k{i}{s} (orta bant)");
   PRow("flt",  x, y + 303, "Anl{i}k K/Z");

   PSection("s_mkt", x, y + 331, "P{I}YASA (" + TfName() + ")");
   PRow("prc",  x, y + 355, "Fiyat");
   PRow("up",   x, y + 376, "{U}st bant (al{i}{s} tetik)");
   PRow("lo",   x, y + 397, "Alt bant (sat{i}{s} tetik)");
   PRow("atr",  x, y + 418, "ATR / stop mesafesi");

   PSection("s_st", x, y + 446, "SONU{C}LAR");
   PRow("day",  x, y + 470, "Bug{u}n K/Z");
   PRow("all",  x, y + 491, "Toplam K/Z (i{s}lem, kazan{c})");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 514, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 514, bw, 26, TR("POZ{I}SYONU KAPAT"), CLR_RED, clrWhite);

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
   PSetText("lev_v", "1:" + IntegerToString(AccountInfoInteger(ACCOUNT_LEVERAGE)), CLR_TEXT);
   PSetText("risk_v", "%" + DoubleToString(InpRiskPct, 1) + "  (" + Money(bal * InpRiskPct / 100.0, false) + ")", CLR_TEXT);

   if(pos != 0)
   {
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL);
      double vol  = PositionGetDouble(POSITION_VOLUME);
      double pr   = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      PSetText("dir_v", pos > 0 ? ShortToString(0x25B2) + " LONG" : ShortToString(0x25BC) + " SHORT", pos > 0 ? CLR_GREEN : CLR_RED);
      PSetText("ent_v", DoubleToString(open, _Digits) + "  /  " + DoubleToString(vol, 2), CLR_TEXT);
      PSetText("sl_v",  sl > 0.0 ? DoubleToString(sl, _Digits) : "-", CLR_RED);
      PSetText("ext_v", g_mid > 0.0 ? DoubleToString(g_mid, _Digits) : "-", CLR_BLUE);
      PSetText("flt_v", Money(pr, true), pr > 0 ? CLR_GREEN : (pr < 0 ? CLR_RED : CLR_TEXT));
   }
   else
   {
      PSetText("dir_v", "Yok", CLR_MUTED);
      PSetText("ent_v", "-", CLR_MUTED);
      PSetText("sl_v",  "-", CLR_MUTED);
      PSetText("ext_v", "-", CLR_MUTED);
      PSetText("flt_v", "-", CLR_MUTED);
   }

   PSetText("prc_v", DoubleToString(bid, _Digits) + "   spr " + DoubleToString(ask - bid, _Digits), CLR_TEXT);
   PSetText("up_v",  g_up  > 0.0 ? DoubleToString(g_up, _Digits) : "-", CLR_GREEN);
   PSetText("lo_v",  g_lo  > 0.0 ? DoubleToString(g_lo, _Digits) : "-", CLR_RED);
   PSetText("atr_v", g_atr > 0.0 ? DoubleToString(g_atr, _Digits) + "  /  " + DoubleToString(g_atr * InpSLATR, _Digits) : "-", CLR_TEXT);

   PSetText("day_v", Money(g_todayPL, true), g_todayPL > 0 ? CLR_GREEN : (g_todayPL < 0 ? CLR_RED : CLR_TEXT));
   string wr = (g_allTrades > 0) ? ("%" + DoubleToString(100.0 * g_allWins / g_allTrades, 0)) : "-";
   PSetText("all_v", Money(g_allPL, true) + "  (" + IntegerToString(g_allTrades) + ", " + wr + ")",
            g_allPL > 0 ? CLR_GREEN : (g_allPL < 0 ? CLR_RED : CLR_TEXT));

   string bn = PNL + "btnPause";
   ObjectSetString(0, bn, OBJPROP_TEXT, g_userPaused ? TR("BA{S}LAT") : "DURDUR");
   ObjectSetInteger(0, bn, OBJPROP_BGCOLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
   ObjectSetInteger(0, bn, OBJPROP_BORDER_COLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);

   DrawLevel("lvl_up",  g_up,  C'38,200,140', "Ust bant - alis tetik");
   DrawLevel("lvl_mid", g_mid, C'90,150,255', "Orta bant - cikis");
   DrawLevel("lvl_lo",  g_lo,  C'240,84,84', "Alt bant - satis tetik");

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
      ulong ticket;
      if(OurPosition(ticket) != 0)
      {
         bool yes = true;
         if(MQLInfoInteger(MQL_TESTER) == 0)
            yes = (MessageBox(TR("A{c}{i}k pozisyon kapat{i}ls{i}n m{i}?"), "BTC Trend Breakout",
                              MB_YESNO | MB_ICONQUESTION) == IDYES);
         if(yes && trade.PositionClose(ticket)) Print("Kullanici: pozisyon kapatildi");
      }
      UpdatePanel();
   }
}

//+------------------------------------------------------------------+
//| Olaylar                                                            |
//+------------------------------------------------------------------+
int OnInit()
{
   if(InpBBPeriod < 2 || InpBBDev <= 0.0 || InpATRPeriod < 1 || InpSLATR <= 0.0 || InpRiskPct <= 0.0)
   {
      Print("BTC_Trend_Breakout: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   g_bbHandle  = iBands(_Symbol, InpTF, InpBBPeriod, 0, InpBBDev, PRICE_CLOSE);
   g_atrHandle = iATR(_Symbol, InpTF, InpATRPeriod);
   if(g_bbHandle == INVALID_HANDLE || g_atrHandle == INVALID_HANDLE)
   {
      Print("BTC_Trend_Breakout: gosterge olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }

   // mevcut mumu islenmis say: sinyal icin sonraki kapanisi bekle
   g_lastBar = iTime(_Symbol, InpTF, 0);
   ReadIndicators();
   ulong t;
   int pos = OurPosition(t);
   if(pos != 0) SetStatus(pos > 0 ? "LONG pozisyonda, trend s{u}r{u}yor" : "SHORT pozisyonda, trend s{u}r{u}yor", CLR_GREEN);
   else         SetStatus("Sonraki mum kapan{i}{s}{i} bekleniyor", CLR_MUTED);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_Trend_Breakout basladi: ", _Symbol, " ", TfName(), " risk %", DoubleToString(InpRiskPct, 1),
         " kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_bbHandle  != INVALID_HANDLE) IndicatorRelease(g_bbHandle);
   if(g_atrHandle != INVALID_HANDLE) IndicatorRelease(g_atrHandle);
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTimer()
{
   UpdatePanel();
}

void OnTick()
{
   datetime bar = iTime(_Symbol, InpTF, 0);
   if(bar == 0) return;
   if(bar != g_lastBar)
   {
      g_lastBar = bar;
      g_pendDir = 0;
      OnNewBar();
      return;
   }
   // ayni mumda gonderilemeyen girisi tekrar dene (en fazla 15 dk)
   if(g_pendDir != 0 && !g_userPaused && TimeCurrent() >= g_errorUntil)
   {
      ulong t;
      if(OurPosition(t) != 0 || bar != g_pendBar || TimeCurrent() - bar > 900) { g_pendDir = 0; return; }
      if(TradingAllowed() && OpenTrade(g_pendDir)) g_pendDir = 0;
   }
}
