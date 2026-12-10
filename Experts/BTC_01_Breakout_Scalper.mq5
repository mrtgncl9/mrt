//+------------------------------------------------------------------+
//|                                  BTC_01_Breakout_Scalper.mq5  |
//|   Tick-tabanli mikro kirilim scalper'i (cok islemli)  SURUM 1    |
//+------------------------------------------------------------------+
//
// SURUM GECMISI (dosya adindaki numara = surum)
// v1.0.0 - ilk surum (videodaki scalper)
//
// v1.2.0 - GRAFIK PANEL
// ----------------------
//   - Duz yazi (Comment) yerine renkli panel: durum, hesap, islemler,
//     pozisyon slotlari, gunluk K/Z ve kazanma orani, spread, trend.
//   - DURDUR/BASLAT ve HEPSINI KAPAT dugmeleri.
//   - Istege bagli koyu grafik temasi (InpStyleChart).
//
// v1.1.0 - HATA DUZELTMELERI
// --------------------------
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
#property version   "1.00"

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
//--- Panel
input bool            InpShowPanel        = true;         // Grafik paneli goster
input int             InpPanelX           = 12;           // Panel X konumu
input int             InpPanelY           = 28;           // Panel Y konumu
input bool            InpStyleChart       = true;         // Koyu grafik temasi uygula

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
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_todayPL    = 0.0;
datetime g_todayPLAt  = 0;

//+------------------------------------------------------------------+
//| GRAFIK PANEL                                                       |
//+------------------------------------------------------------------+
const string PNL = "BRKPNL_";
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
int    g_todayTrades = 0;
int    g_todayWins   = 0;
int    g_slots       = 0;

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
   int nTr = 0, nWin = 0;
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
         double dp = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                   + HistoryDealGetDouble(d, DEAL_COMMISSION);
         pl += dp;
         nTr++;
         if(dp > 0.0) nWin++;
      }
   }
   g_todayPL     = pl;
   g_todayTrades = nTr;
   g_todayWins   = nWin;
   return pl;
}

bool DailyLimitsOk()
{
   if(InpDailyTargetUSD <= 0.0 && InpDailyMaxLossUSD <= 0.0) return true;
   double pl = TodayClosedPL();
   if(InpDailyTargetUSD > 0.0 && pl >= InpDailyTargetUSD)   { SetStatus("G{u}nl{u}k hedef tamam", CLR_GREEN); return false; }
   if(InpDailyMaxLossUSD > 0.0 && pl <= -InpDailyMaxLossUSD) { SetStatus("G{u}nl{u}k zarar limiti", CLR_RED); return false; }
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

void UpdatePanel();   // ileri bildirim

void BuildPanel()
{
   long dpi = TerminalInfoInteger(TERMINAL_SCREEN_DPI);
   g_dpi = (dpi > 96) ? dpi / 96.0 : 1.0;
   ChartSetInteger(0, CHART_FOREGROUND, false);   // panel mumlarin ustunde
   Comment("");

   int x = InpPanelX, y = InpPanelY;
   int H = 500;
   PRect("bg",  x, y, PNL_W, H, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, "BTC BREAKOUT SCALPER", clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 1"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);

   // durum
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   // hesap
   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal", x, y + 104, "Bakiye");
   PRow("eq",  x, y + 125, "Varl{i}k");
   PRow("fm",  x, y + 146, "Serbest teminat");
   PRow("ml",  x, y + 167, "Marjin seviyesi");
   PRow("lev", x, y + 188, "Kald{i}ra{c}");

   // islemler
   PSection("s_trd", x, y + 216, "{I}{S}LEMLER");
   PRow("pos", x, y + 240, "A{c}{i}k pozisyon");
   g_slots = (int)MathMin(12, MathMax(1, InpMaxPositions));
   int gap = 4;
   int sw  = (PNL_W - 28 - gap * (g_slots - 1)) / g_slots;
   for(int i = 0; i < g_slots; i++)
      PRect("slot" + IntegerToString(i), x + 14 + i * (sw + gap), y + 262, sw, 6, CLR_SLOT, CLR_SLOT);
   PRow("flt", x, y + 276, "Anl{i}k K/Z");
   PRow("day", x, y + 297, "Bug{u}n kapanan K/Z");
   PRow("cnt", x, y + 318, "Bug{u}n i{s}lem / kazan{c}");

   // piyasa
   PSection("s_mkt", x, y + 346, "P{I}YASA");
   PRow("sym", x, y + 370, "Sembol");
   PRow("prc", x, y + 391, "Fiyat");
   PRow("spr", x, y + 412, "Spread");
   PRow("trd", x, y + 433, "Trend (EMA " + IntegerToString(InpEMAPeriod) + ")");

   // dugmeler
   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 460, bw, 28, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 460, bw, 28, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

string Money(double v, bool sign)
{
   string s = DoubleToString(MathAbs(v), 2) + " $";
   if(v < 0.0)       return "-" + s;
   if(sign && v > 0) return "+" + s;
   return s;
}

void UpdatePanel()
{
   if(!g_panelOn) return;

   int    count = 0;
   double floating = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !IsOurs()) continue;
      count++;
      floating += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   double bal  = AccountInfoDouble(ACCOUNT_BALANCE);
   double eq   = AccountInfoDouble(ACCOUNT_EQUITY);
   double ml   = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   double bid  = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask  = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double dayPL = TodayClosedPL();
   int    maxPos = g_hedging ? InpMaxPositions : 1;

   // durum
   string st = g_userPaused ? TR("Durduruldu (yeni i{s}lem yok)") : TR(g_status);
   color  sc = g_userPaused ? CLR_ORANGE : g_statusClr;
   PSetText("dot", ShortToString(0x25CF), sc);
   PSetText("status", st, sc);

   // hesap
   PSetText("bal_v", Money(bal, false), CLR_TEXT);
   PSetText("eq_v",  Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   PSetText("fm_v",  Money(AccountInfoDouble(ACCOUNT_MARGIN_FREE), false), CLR_TEXT);
   if(AccountInfoDouble(ACCOUNT_MARGIN) > 0.0)
      PSetText("ml_v", "%" + DoubleToString(ml, 0),
               ml >= InpMinMarginLevel ? CLR_GREEN : (ml >= 150.0 ? CLR_ORANGE : CLR_RED));
   else
      PSetText("ml_v", "-", CLR_MUTED);
   PSetText("lev_v", "1:" + IntegerToString(AccountInfoInteger(ACCOUNT_LEVERAGE)), CLR_TEXT);

   // islemler
   PSetText("pos_v", IntegerToString(count) + " / " + IntegerToString(maxPos), count > 0 ? CLR_BLUE : CLR_TEXT);
   for(int i = 0; i < g_slots; i++)
   {
      color c = CLR_SLOT;
      if(i < count) c = (floating >= 0.0) ? CLR_GREEN : CLR_RED;
      ObjectSetInteger(0, PNL + "slot" + IntegerToString(i), OBJPROP_BGCOLOR, c);
      ObjectSetInteger(0, PNL + "slot" + IntegerToString(i), OBJPROP_COLOR, c);
   }
   PSetText("flt_v", Money(floating, true), floating > 0 ? CLR_GREEN : (floating < 0 ? CLR_RED : CLR_TEXT));
   PSetText("day_v", Money(dayPL, true), dayPL > 0 ? CLR_GREEN : (dayPL < 0 ? CLR_RED : CLR_TEXT));
   string wr = (g_todayTrades > 0) ? ("%" + DoubleToString(100.0 * g_todayWins / g_todayTrades, 0)) : "-";
   PSetText("cnt_v", IntegerToString(g_todayTrades) + "  |  " + wr, CLR_TEXT);

   // piyasa
   PSetText("sym_v", _Symbol, CLR_TEXT);
   PSetText("prc_v", DoubleToString(bid, _Digits), CLR_TEXT);
   double spr = ask - bid;
   PSetText("spr_v", DoubleToString(spr, _Digits),
            spr > InpMaxSpreadPrice * DistScale(bid) ? CLR_RED : CLR_TEXT);
   if(!InpUseTrend)
      PSetText("trd_v", TR("Kapal{i}"), CLR_MUTED);
   else
   {
      int tr = TrendDir(bid);
      if(tr > 0)      PSetText("trd_v", ShortToString(0x25B2) + TR(" YUKARI"), CLR_GREEN);
      else if(tr < 0) PSetText("trd_v", ShortToString(0x25BC) + TR(" A{S}A{G}I"), CLR_RED);
      else            PSetText("trd_v", TR("YATAY"), CLR_MUTED);
   }

   // durdur / baslat dugmesi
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
         yes = (MessageBox(TR("Bu EA'n{i}n t{u}m a{c}{i}k pozisyonlar{i} kapat{i}ls{i}n m{i}?"),
                           "BTC Breakout Scalper", MB_YESNO | MB_ICONQUESTION) == IDYES);
      if(yes)
      {
         CloseAll();
         Print("Kullanici: tum pozisyonlar kapatildi");
      }
      UpdatePanel();
   }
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
   { SetStatus("Algo Trading kapal{i}", CLR_RED); return; }

   long tradeMode = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE);
   if(tradeMode == SYMBOL_TRADE_MODE_DISABLED || tradeMode == SYMBOL_TRADE_MODE_CLOSEONLY)
   { SetStatus("Sembolde i{s}lem kapal{i}", CLR_RED); return; }

   datetime now = TimeCurrent();
   if(g_userPaused) return;
   if(now < g_errorUntil) return;
   if(now < g_pauseUntil) { SetStatus("Zarar sonras{i} bekleme", CLR_ORANGE); return; }
   if(!DailyLimitsOk()) return;

   double sc = DistScale(bid);
   if(ask - bid > InpMaxSpreadPrice * sc) { SetStatus("Spread y{u}ksek, bekleniyor", CLR_ORANGE); return; }

   double hi, lo;
   if(!WindowHiLo(nowMs, hi, lo)) { SetStatus("Piyasa taran{i}yor", CLR_MUTED); return; }
   if(hi - lo < InpMinRangePrice * sc) { SetStatus("Piyasa taran{i}yor", CLR_MUTED); return; }

   SetStatus("K{i}r{i}l{i}m bekleniyor", CLR_YELLOW);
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
      { SetStatus("Pozisyonlar a{c}{i}k", CLR_GREEN); return; }
   }
   if(count >= maxPos) { SetStatus("Pozisyonlar a{c}{i}k", CLR_GREEN); return; }
   if(now - g_lastOpen < InpCooldownSec) { SetStatus("Pozisyonlar a{c}{i}k", CLR_GREEN); return; }

   // lot + marjin
   double lot = CalcLot();
   if(lot <= 0.0) return;
   ENUM_ORDER_TYPE otype = isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double needMargin = 0.0;
   if(!OrderCalcMargin(otype, _Symbol, lot, price, needMargin) || needMargin <= 0.0)
   { SetStatus("Marjin hesaplanamad{i}", CLR_RED); return; }
   double equity    = AccountInfoDouble(ACCOUNT_EQUITY);
   double usedAfter = AccountInfoDouble(ACCOUNT_MARGIN) + needMargin;
   if(needMargin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE)) { SetStatus("Yetersiz marjin", CLR_ORANGE); return; }
   if(InpMinMarginLevel > 0.0 && equity / usedAfter * 100.0 < InpMinMarginLevel)
   { SetStatus("Marjin seviyesi limiti", CLR_ORANGE); return; }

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
      if(tp <= 0.0) { SetStatus("TP ge{c}ersiz", CLR_RED); return; }
   }

   SetStatus("Giri{s} bulundu!", CLR_GREEN);
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, tp, InpComment)
                   : trade.Sell(lot, _Symbol, price, sl, tp, InpComment);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      g_lastOpen = now;
      SetStatus("Pozisyonlar a{c}{i}k", CLR_GREEN);
   }
   else
   {
      Print("Emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(),
            " | lot=", DoubleToString(lot, 2), " fiyat=", DoubleToString(price, _Digits),
            " sl=", DoubleToString(sl, _Digits), " tp=", DoubleToString(tp, _Digits));
      SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
      g_errorUntil = now + 10;
   }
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
   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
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
   UpdatePanel();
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
