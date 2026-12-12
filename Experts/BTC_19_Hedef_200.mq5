//+------------------------------------------------------------------+
//|                                       BTC_19_Hedef_200.mq5       |
//|   Surum 18 kurallari + gunluk +200 $ hedefi + yuksek lot  SURUM 19|
//+------------------------------------------------------------------+
//
// ISTEK (12 Aralik 2026): "Gunluk kazanc en az 200 dolar olmali".
//
// KURALLAR: surum 18 ile ayni (H1 Bollinger 50/2.5 rejimi + 9 kol, M15).
// EKLER:
//  GUN: sunucu saati InpDayStartHour (5 = 08:00 TR). Yeni gunde acik
//   pozisyonlar kapanir, gun basi varligi kaydedilir.
//  HEDEF: varlik gun basi + InpDailyTarget (200 $) olunca HEPSI kapanir,
//   ertesi 08:00 TR'ye kadar yeni islem yok. Gun icinde yatirilan para
//   hedefe sayilmaz.
//  VARSAYILAN: 0.20 lot, ayni anda en fazla 2 pozisyon, risk siniri YOK.
//   (Surum 18'in guvenli ayari: 0.01 lot, InpMaxRiskPct 5, InpMaxOpen 0.)
//
// TEST (Tools/research/hedef200.py, EA'nin satir satir Python kopyasi
// v18_kopya.py, Binance 2022-03 .. 2026-11, 1736 gun, spread %0.0136):
//  Her sabah 200 $ (fazlasi cekilir, biterse 200 $ eklenir):
//   lot / limit     +200 $ gun   200 $ biten gun   ortalama gun
//   0.10 / 2          %14.7           %3              +3.3 $
//   0.20 / 2 (bu)     %28.0          %16              +2.7 $
//   0.30 / 2          %33.6          %25              +2.8 $
//   0.50 / 2          %37.7          %33              -0.1 $
//   0.20 / 9          %32.4          %28              -3.0 $
//   0.20 / 2: 4.75 yilda 98 446 $ eklendi, NET +4 647 $. Gunlerin %64'unde
//   kar yok; ortalama gun +200 $ DEGIL, ~+3 $.
//  200 $ GERCEK hesap (para eklenmez), 57 ay basi baslangic, 0.20 / 2:
//   51/57 baslangicta hesap SIFIRLANDI, medyan 5 gunde; sifirlanmadan once
//   +200 $ gun sayisi medyan 0. (0.05 / 2: 37/57, medyan 36 gun.)
//  Ortalama gunde ~200 $ icin: 1.0 lot ve ~100 000 $ hesap (test: ort gun
//   +209 $, gunlerin %54'u eksi, en kotu gun -19 114 $, en dusuk bakiye
//   57 317 $).
//  Yani 200 $ hesapla gunde en az 200 $ kazandiran bir ayar testte YOK.
//  Gecmis sonuc gelecegi garanti etmez. Sadece demo.
//+------------------------------------------------------------------+
#property copyright "Educational BTC Regime Target Bot"
#property version   "19.00"

#include <Trade\Trade.mqh>

//--- Zaman dilimleri / rejim
input ENUM_TIMEFRAMES InpSignalTF       = PERIOD_M15; // Sinyal zaman dilimi (grafikten bagimsiz)
input ENUM_TIMEFRAMES InpRegimeTF       = PERIOD_H1;  // Rejim zaman dilimi
input int             InpRegimeN        = 50;         // Rejim Bollinger periyodu
input double          InpRegimeK        = 2.5;        // Rejim Bollinger sapma carpani
input int             InpATRPeriod      = 14;         // ATR periyodu
//--- Kollar
input bool            InpLegA           = true;       // A kirilim (40 mum)
input bool            InpLegB           = true;       // B hizli hareket
input bool            InpLegC           = true;       // C bant 50 / 3.0
input bool            InpLegD           = true;       // D bant 20 / 2.0
input bool            InpLegE           = true;       // E kirilim (20 mum)
input bool            InpLegF           = true;       // F bant 50 / 2.5
input bool            InpLegG           = true;       // G bant 30 / 2.0
input bool            InpLegH           = true;       // H bant 100 / 2.0
input bool            InpLegI           = true;       // I EMA 9 / 21 kesisimi
input double          InpDonSLATR       = 3.0;        // A, E stop = ATR x
input double          InpDonTrailATR    = 6.0;        // A, E iz suren stop = ATR x
input double          InpBurstK         = 3.0;        // B esik: son mum > K x normal sapma
input int             InpBurstDays      = 30;         // B normal sapma penceresi (gun)
input int             InpBurstHoldBars  = 4;          // B tutma suresi (mum)
input double          InpBurstSLATR     = 2.0;        // B stop = ATR x
input double          InpBandSLATR      = 1.5;        // Bant kollari stop = ATR x
input double          InpEmaSLATR       = 2.0;        // I stop = ATR x
//--- Lot / risk
input double          InpLot            = 0.20;       // Lot (her islem). Surum 18 guvenli ayar: 0.01
input double          InpAutoLotUSD     = 0.0;        // >0: her bu kadar $ bakiye icin InpLot (orn. 1000)
input int             InpMaxOpen        = 2;          // Ayni anda en fazla pozisyon. 0 = OTO: <500$ 2, <1000$ 3, ustu 9
input double          InpMaxRiskPct     = 0.0;        // Stop riski bakiyenin %'sini asarsa acma (0 = sinir yok; guvenli: 5)
//--- Gunluk hedef
input double          InpDailyTarget    = 200.0;      // Gunluk hedef $ (0 = yok): varlik gun basi + hedef olunca hepsi kapanir
input int             InpDayStartHour   = 5;          // Gun baslangici, sunucu saati (5 = 08:00 TR)
input bool            InpCloseAtDayStart = true;      // Yeni gunde acik pozisyonlari kapat
input double          InpMaxCostPct     = 0.030;      // Maks. maliyet % (spread+komisyon). 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus)
input double          InpMaxLot         = 5.0;        // Maksimum lot
input int             InpEntryWindowSec = 60;         // Sinyalden sonra giris deneme suresi (sn)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261236;   // Magic (A); diger kollar +1 .. +8
input string          InpComment        = "BTC-H2";   // Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi

#define NLEG    9
#define T_DON   0
#define T_BURST 1
#define T_BAND  2
#define T_EMA   3

struct LegT
{
   int      type;
   string   code;
   string   name;
   bool     on;
   int      n;            // Donchian / Bollinger periyodu
   double   k;            // Bollinger carpani
   double   slATR;
   double   trailATR;
   int      handle;       // iBands / hizli EMA
   int      handle2;      // yavas EMA
   double   up, mid, lo;  // son kapanmis mumun seviyeleri
   bool     xUp, xDn;     // EMA kesisimi (son kapanmis mum)
   int      sig;          // son sinyal
   int      vdir;         // sanal pozisyon (limit / risk nedeniyle acilmadi)
   double   vsl, vbest;
   datetime vtime;
   int      pendDir;
   datetime pendBar;
};

CTrade   trade;
LegT     g_leg[NLEG];
int      g_atrHandle  = INVALID_HANDLE;
datetime g_lastBar    = 0;
int      g_regime     = 0;        // +1 yukari, -1 asagi, 0 yok
bool     g_regimeOk   = false;
double   g_rUp = 0, g_rMid = 0, g_rLo = 0;
double   g_atr        = 0.0;
double   g_bSd = 0.0, g_bRet = 0.0;
datetime g_errorUntil = 0;
string   g_status     = "Ba{s}lat{i}l{i}yor...";
double   g_todayPL = 0, g_allPL = 0;
int      g_allTrades = 0, g_allWins = 0, g_todayTrades = 0, g_todayOpened = 0;
datetime g_dayKey     = 0;
double   g_dayEq      = 0.0;      // 0 = yeni gun, pozisyon yokken kaydedilecek
bool     g_targetHit  = false;
double   g_deps       = 0.0;      // bugun yatirilan(+)/cekilen(-) para
datetime g_statsAt = 0;
string   g_lastSkip = "";

const string PNL = "H2PNL_";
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

//+------------------------------------------------------------------+
//| Temel yardimcilar                                                  |
//+------------------------------------------------------------------+
ulong LegMagic(int i) { return InpMagic + (ulong)i; }

bool IsOurMagic(long m) { return (m >= (long)InpMagic && m < (long)InpMagic + NLEG); }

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

// Ayni anda en fazla pozisyon: InpMaxOpen > 0 ise o; 0 ise bakiyeye gore (testte 200 $ icin 2 en guvenlisi)
int MaxOpen()
{
   if(InpMaxOpen > 0) return InpMaxOpen;
   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   if(bal < 500.0)  return 2;
   if(bal < 1000.0) return 3;
   return NLEG;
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

string Arrow(int d) { return (d > 0) ? ShortToString(0x25B2) : ShortToString(0x25BC); }

//+------------------------------------------------------------------+
//| Kollarin tanimi                                                    |
//+------------------------------------------------------------------+
void SetLeg(int i, int type, string code, string name, bool on, int n, double k, double sl, double trail)
{
   g_leg[i].type = type;  g_leg[i].code = code;  g_leg[i].name = name;  g_leg[i].on = on;
   g_leg[i].n = n;        g_leg[i].k = k;        g_leg[i].slATR = sl;   g_leg[i].trailATR = trail;
   g_leg[i].handle = INVALID_HANDLE; g_leg[i].handle2 = INVALID_HANDLE;
   g_leg[i].up = 0; g_leg[i].mid = 0; g_leg[i].lo = 0; g_leg[i].xUp = false; g_leg[i].xDn = false;
   g_leg[i].sig = 0; g_leg[i].vdir = 0; g_leg[i].vsl = 0; g_leg[i].vbest = 0; g_leg[i].vtime = 0;
   g_leg[i].pendDir = 0; g_leg[i].pendBar = 0;
}

void DefineLegs()
{
   SetLeg(0, T_DON,   "A", "A K{i}r{i}l{i}m 40",      InpLegA, 40,  0.0, InpDonSLATR,   InpDonTrailATR);
   SetLeg(1, T_BURST, "B", "B H{i}zl{i} hareket",     InpLegB, 0,   0.0, InpBurstSLATR, 0.0);
   SetLeg(2, T_BAND,  "C", "C Bant 50 / 3.0",         InpLegC, 50,  3.0, InpBandSLATR,  0.0);
   SetLeg(3, T_BAND,  "D", "D Bant 20 / 2.0",         InpLegD, 20,  2.0, InpBandSLATR,  0.0);
   SetLeg(4, T_DON,   "E", "E K{i}r{i}l{i}m 20",      InpLegE, 20,  0.0, InpDonSLATR,   InpDonTrailATR);
   SetLeg(5, T_BAND,  "F", "F Bant 50 / 2.5",         InpLegF, 50,  2.5, InpBandSLATR,  0.0);
   SetLeg(6, T_BAND,  "G", "G Bant 30 / 2.0",         InpLegG, 30,  2.0, InpBandSLATR,  0.0);
   SetLeg(7, T_BAND,  "H", "H Bant 100 / 2.0",        InpLegH, 100, 2.0, InpBandSLATR,  0.0);
   SetLeg(8, T_EMA,   "I", "I EMA 9 / 21",            InpLegI, 9,   21.0, InpEmaSLATR,  0.0);
}

//+------------------------------------------------------------------+
//| Rejim: kapanmis H1 mumlari, Bollinger(InpRegimeN, InpRegimeK)      |
//| ust bant kirilimi -> +1 (orta cizgi altina kadar), alt -> -1       |
//+------------------------------------------------------------------+
bool UpdateRegime()
{
   int want = InpRegimeN + 700;
   MqlRates r[];
   ArraySetAsSeries(r, false);                                   // eski -> yeni
   int got = CopyRates(_Symbol, InpRegimeTF, 0, want, r);
   if(got < InpRegimeN + 20) return false;
   datetime cut = iTime(_Symbol, InpSignalTF, 0);               // bu andan once KAPANMIS mumlar
   int ps = PeriodSeconds(InpRegimeTF);
   int last = got - 1;
   while(last >= 0 && r[last].time + ps > cut) last--;
   if(last < InpRegimeN) return false;
   int reg = 0;
   double mid = 0.0, sd = 0.0;
   for(int i = InpRegimeN - 1; i <= last; i++)
   {
      double s = 0.0, q = 0.0;
      for(int j = i - InpRegimeN + 1; j <= i; j++) s += r[j].close;
      mid = s / InpRegimeN;
      for(int j = i - InpRegimeN + 1; j <= i; j++) { double d = r[j].close - mid; q += d * d; }
      sd = MathSqrt(q / InpRegimeN);
      double cl = r[i].close;
      if(reg == 1 && cl < mid) reg = 0;
      else if(reg == -1 && cl > mid) reg = 0;
      if(reg == 0)
      {
         if(cl > mid + InpRegimeK * sd) reg = 1;
         else if(cl < mid - InpRegimeK * sd) reg = -1;
      }
   }
   g_regime = reg; g_rMid = mid; g_rUp = mid + InpRegimeK * sd; g_rLo = mid - InpRegimeK * sd;
   g_regimeOk = true;
   return true;
}

bool ReadATR()
{
   double at[];
   ArraySetAsSeries(at, true);
   if(CopyBuffer(g_atrHandle, 0, 1, 1, at) < 1 || at[0] <= 0.0) return false;
   g_atr = at[0];
   return true;
}

// B) son kapanan mumun log getirisi ve son InpBurstDays gunun sapmasi (o mum dahil)
bool UpdateBurst()
{
   int bpd = (int)(86400 / PeriodSeconds(InpSignalTF));
   int n = InpBurstDays * bpd;
   double cl[];
   ArraySetAsSeries(cl, false);
   int got = CopyClose(_Symbol, InpSignalTF, 1, n + 1, cl);
   if(got < n / 2) return false;
   double sum = 0.0, sq = 0.0, last = 0.0;
   int m = 0;
   for(int i = 1; i < got; i++)
   {
      if(cl[i - 1] <= 0.0 || cl[i] <= 0.0) continue;
      double rr = MathLog(cl[i] / cl[i - 1]);
      sum += rr; sq += rr * rr; m++; last = rr;
   }
   if(m < 30) return false;
   double mean = sum / m;
   double var  = (sq - m * mean * mean) / (m - 1);
   g_bSd  = (var > 0.0) ? MathSqrt(var) : 0.0;
   g_bRet = last;
   return (g_bSd > 0.0);
}

// Kolun son kapanmis mum seviyeleri ve sinyali
bool ReadLeg(int i)
{
   g_leg[i].sig = 0;
   double c1 = iClose(_Symbol, InpSignalTF, 1);
   if(c1 <= 0.0) return false;
   int t = g_leg[i].type;
   if(t == T_DON)
   {
      int ih = iHighest(_Symbol, InpSignalTF, MODE_HIGH, g_leg[i].n, 2);
      int il = iLowest(_Symbol, InpSignalTF, MODE_LOW, g_leg[i].n, 2);
      if(ih < 0 || il < 0) return false;
      g_leg[i].up = iHigh(_Symbol, InpSignalTF, ih);
      g_leg[i].lo = iLow(_Symbol, InpSignalTF, il);
      if(g_regime > 0 && c1 > g_leg[i].up) g_leg[i].sig = 1;
      else if(g_regime < 0 && c1 < g_leg[i].lo) g_leg[i].sig = -1;
      return true;
   }
   if(t == T_BURST)
   {
      if(!UpdateBurst()) return false;
      g_leg[i].up = c1 * (MathExp(InpBurstK * g_bSd) - 1.0);       // esik ($)
      if(g_bRet > InpBurstK * g_bSd) g_leg[i].sig = 1;
      else if(g_bRet < -InpBurstK * g_bSd) g_leg[i].sig = -1;
      return true;
   }
   if(t == T_BAND)
   {
      double m[], u[], d[];
      ArraySetAsSeries(m, true); ArraySetAsSeries(u, true); ArraySetAsSeries(d, true);
      if(CopyBuffer(g_leg[i].handle, 0, 1, 1, m) < 1 || CopyBuffer(g_leg[i].handle, 1, 1, 1, u) < 1 ||
         CopyBuffer(g_leg[i].handle, 2, 1, 1, d) < 1) return false;
      if(m[0] <= 0.0 || u[0] <= 0.0 || d[0] <= 0.0) return false;
      g_leg[i].mid = m[0]; g_leg[i].up = u[0]; g_leg[i].lo = d[0];
      if(g_regime > 0 && c1 > u[0]) g_leg[i].sig = 1;
      else if(g_regime < 0 && c1 < d[0]) g_leg[i].sig = -1;
      return true;
   }
   // T_EMA
   double f[], s[];
   ArraySetAsSeries(f, true); ArraySetAsSeries(s, true);
   if(CopyBuffer(g_leg[i].handle, 0, 1, 2, f) < 2 || CopyBuffer(g_leg[i].handle2, 0, 1, 2, s) < 2) return false;
   g_leg[i].up = f[0]; g_leg[i].lo = s[0];
   g_leg[i].xUp = (f[0] > s[0] && f[1] <= s[1]);
   g_leg[i].xDn = (f[0] < s[0] && f[1] >= s[1]);
   if(g_leg[i].xUp && g_regime > 0) g_leg[i].sig = 1;
   else if(g_leg[i].xDn && g_regime < 0) g_leg[i].sig = -1;
   return true;
}

// Kolun kapanis kosulu (mum kapanisinda): ters sinyal, orta cizgi, ters kesisim, sure
bool LegExit(int i, int pos, datetime openTime)
{
   if(g_leg[i].sig == -pos) return true;
   double c1 = iClose(_Symbol, InpSignalTF, 1);
   int t = g_leg[i].type;
   if(t == T_BAND && g_leg[i].mid > 0.0)
      return ((pos > 0 && c1 < g_leg[i].mid) || (pos < 0 && c1 > g_leg[i].mid));
   if(t == T_EMA)
      return ((pos > 0 && g_leg[i].xDn) || (pos < 0 && g_leg[i].xUp));
   if(t == T_BURST)
   {
      int sh = iBarShift(_Symbol, InpSignalTF, openTime, false);
      return (sh >= InpBurstHoldBars);
   }
   return false;
}

//+------------------------------------------------------------------+
//| Istatistik                                                         |
//+------------------------------------------------------------------+
void UpdateStats(bool force)
{
   if(!force && TimeCurrent() - g_statsAt < 5) return;
   g_statsAt = TimeCurrent();
   double all = 0, today = 0, deps = 0; int n = 0, w = 0, nt = 0, no = 0;
   if(HistorySelect(0, TimeCurrent() + 60))
   {
      int total = HistoryDealsTotal();
      for(int i = 0; i < total; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         if(d == 0) continue;
         datetime dt = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
         bool isToday = (g_dayKey > 0 && dt >= g_dayKey);
         if(HistoryDealGetInteger(d, DEAL_TYPE) == DEAL_TYPE_BALANCE)
         {
            if(isToday) deps += HistoryDealGetDouble(d, DEAL_PROFIT);
            continue;
         }
         if(!IsOurMagic(HistoryDealGetInteger(d, DEAL_MAGIC))) continue;
         if(HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol) continue;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry == DEAL_ENTRY_IN) { if(isToday) no++; continue; }
         if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
         double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP)
                  + HistoryDealGetDouble(d, DEAL_COMMISSION);
         all += p; n++; if(p > 0.0) w++;
         if(isToday) { today += p; nt++; }
      }
   }
   g_allPL = all; g_allTrades = n; g_allWins = w; g_todayPL = today; g_todayTrades = nt; g_todayOpened = no; g_deps = deps;
}

//+------------------------------------------------------------------+
//| Gun ve hedef                                                       |
//+------------------------------------------------------------------+
string GvName(string k) { return "BTC19_" + k + "_" + _Symbol + "_" + IntegerToString((long)InpMagic); }

datetime DayKeyNow()
{
   long off = (long)InpDayStartHour * 3600;
   long t = (long)TimeCurrent() - off;
   if(t < 0) t = 0;
   return (datetime)(t / 86400 * 86400 + off);
}

void ClearVirtual()
{
   for(int i = 0; i < NLEG; i++) { g_leg[i].vdir = 0; g_leg[i].pendDir = 0; }
}

void CloseAllOurs()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) trade.PositionClose(tt);
   }
   ClearVirtual();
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
         if(!first && InpCloseAtDayStart) CloseAllOurs();       // test gibi: gun sonunda acik pozisyonlar kapanir
         g_dayEq = 0.0; g_targetHit = false;
         ClearVirtual();
         GlobalVariableSet(GvName("D"), (double)(long)k);
         GlobalVariableSet(GvName("H"), 0.0);
      }
      UpdateStats(true);
   }
   if(g_dayEq <= 0.0)                                          // gun basi varligi: pozisyon yokken kaydet
   {
      if(CountOpen() != 0 && InpCloseAtDayStart) return;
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
   Print("GUNLUK HEDEF TAMAM: +", DoubleToString(gain, 2), " $. Pozisyonlar kapandi, sabaha kadar islem yok.");
   SetStatus("G{u}nl{u}k hedef tamam, " + IntegerToString((InpDayStartHour + 3) % 24) + ":00 TR'de devam", CLR_GREEN);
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

// Bu kol simdi acilsa stop riski ($)
double LegRiskUSD(int i, int dir, double lot)
{
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0 || g_atr <= 0.0) return 0.0;
   double price = (dir > 0) ? tk.ask : tk.bid;
   double sl = (dir > 0) ? price - g_leg[i].slATR * g_atr : price + g_leg[i].slATR * g_atr;
   return lot * LossPerLot(dir > 0, price, sl);
}

bool OpenTrade(int i, int dir)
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

   double slDist = MathMax(g_leg[i].slATR * g_atr, StopsDistance() + (tk.ask - tk.bid));
   double sl = NormalizePrice(isBuy ? price - slDist : price + slDist);
   if(sl <= 0.0) return false;
   double lot = CalcLot();
   if(lot <= 0.0) return false;

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin >= AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   { SetStatus("Yetersiz teminat", CLR_RED); return false; }

   trade.SetExpertMagicNumber(LegMagic(i));
   string cm = InpComment + "-" + g_leg[i].code;
   bool ok = isBuy ? trade.Buy(lot, _Symbol, price, sl, 0.0, cm) : trade.Sell(lot, _Symbol, price, sl, 0.0, cm);
   uint rc = trade.ResultRetcode();
   if(ok && (rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL))
   {
      Print("[", g_leg[i].code, "] ", (isBuy ? "BUY " : "SELL "), DoubleToString(lot, 2), " @ ", DoubleToString(price, _Digits),
            " SL ", DoubleToString(sl, _Digits), " maliyet %", DoubleToString(cost, 4));
      SetStatus(g_leg[i].name + ": " + (isBuy ? "LONG a{c}{i}ld{i}" : "SHORT a{c}{i}ld{i}"), CLR_GREEN);
      return true;
   }
   Print("[", g_leg[i].code, "] emir hatasi: ", rc, " ", trade.ResultRetcodeDescription(), " lot=", DoubleToString(lot, 2),
         " fiyat=", DoubleToString(price, _Digits), " sl=", DoubleToString(sl, _Digits));
   SetStatus("Emir hatas{i} " + IntegerToString((int)rc), CLR_RED);
   g_errorUntil = TimeCurrent() + 5;
   return false;
}

// Iz suren stop: girisden beri en iyi kapanis -/+ mult x ATR
void TrailStop(ulong ticket, int pos, double mult)
{
   if(mult <= 0.0 || !PositionSelectByTicket(ticket)) return;
   double open = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl   = PositionGetDouble(POSITION_SL);
   datetime ot = (datetime)PositionGetInteger(POSITION_TIME);
   int sh = iBarShift(_Symbol, InpSignalTF, ot, false);
   if(sh < 1) return;
   double best = open;
   if(pos > 0) { int k = iHighest(_Symbol, InpSignalTF, MODE_CLOSE, sh, 1); if(k >= 0) best = MathMax(open, iClose(_Symbol, InpSignalTF, k)); }
   else        { int k = iLowest(_Symbol, InpSignalTF, MODE_CLOSE, sh, 1);  if(k >= 0) best = MathMin(open, iClose(_Symbol, InpSignalTF, k)); }
   double ns = NormalizePrice(pos > 0 ? best - mult * g_atr : best + mult * g_atr);
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk)) return;
   double minD = StopsDistance();
   double pt = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   if(pos > 0) { if(ns > sl + pt && ns < tk.bid - minD) trade.PositionModify(ticket, ns, 0.0); }
   else        { if((sl == 0.0 || ns < sl - pt) && ns > tk.ask + minD) trade.PositionModify(ticket, ns, 0.0); }
}

// Sanal pozisyon (limit / risk nedeniyle acilmayan sinyal): testteki gibi o kol bitene kadar bekler
void StartVirtual(int i, int dir, string why)
{
   double op = iOpen(_Symbol, InpSignalTF, 0);
   if(op <= 0.0) op = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   g_leg[i].vdir  = dir;
   g_leg[i].vbest = op;
   g_leg[i].vsl   = (dir > 0) ? op - g_leg[i].slATR * g_atr : op + g_leg[i].slATR * g_atr;
   g_leg[i].vtime = iTime(_Symbol, InpSignalTF, 0);
   g_lastSkip = g_leg[i].code + " " + why;
   Print("[", g_leg[i].code, "] sinyal ", (dir > 0 ? "AL" : "SAT"), " ACILMADI (", why, "), sanal izleniyor");
}

// Mum kapanisinda bir kol
void ProcessLeg(int i)
{
   if(!g_leg[i].on) return;
   if(!ReadLeg(i)) return;
   int sig = g_leg[i].sig;

   ulong t;
   int pos = OurPositionM(LegMagic(i), t);
   if(pos != 0)
   {
      g_leg[i].vdir = 0;
      datetime ot = PositionSelectByTicket(t) ? (datetime)PositionGetInteger(POSITION_TIME) : 0;
      if(LegExit(i, pos, ot))
      {
         if(trade.PositionClose(t)) Print("[", g_leg[i].code, "] pozisyon kapandi (cikis kosulu)");
         return;                                         // ayni mumda yeni giris yok (testteki gibi)
      }
      TrailStop(t, pos, g_leg[i].trailATR);
      return;
   }

   if(g_leg[i].vdir != 0)
   {
      int vd = g_leg[i].vdir;
      double h1 = iHigh(_Symbol, InpSignalTF, 1), l1 = iLow(_Symbol, InpSignalTF, 1), c1 = iClose(_Symbol, InpSignalTF, 1);
      if((vd > 0 && l1 <= g_leg[i].vsl) || (vd < 0 && h1 >= g_leg[i].vsl))
         g_leg[i].vdir = 0;                              // sanal stop: ayni mumda giris olabilir
      else
      {
         if(g_leg[i].trailATR > 0.0)
         {
            if(vd > 0) { g_leg[i].vbest = MathMax(g_leg[i].vbest, c1); g_leg[i].vsl = MathMax(g_leg[i].vsl, g_leg[i].vbest - g_leg[i].trailATR * g_atr); }
            else       { g_leg[i].vbest = MathMin(g_leg[i].vbest, c1); g_leg[i].vsl = MathMin(g_leg[i].vsl, g_leg[i].vbest + g_leg[i].trailATR * g_atr); }
         }
         if(LegExit(i, vd, g_leg[i].vtime)) g_leg[i].vdir = 0;
         return;
      }
   }

   if(sig == 0 || g_userPaused || g_targetHit || g_dayEq <= 0.0) return;
   if(CountOpen() >= MaxOpen()) { StartVirtual(i, sig, "limit " + IntegerToString(MaxOpen()) + " dolu"); return; }
   double lot = CalcLot();
   double risk = LegRiskUSD(i, sig, lot), bal = AccountInfoDouble(ACCOUNT_BALANCE);
   if(InpMaxRiskPct > 0.0 && bal > 0.0 && risk > bal * InpMaxRiskPct / 100.0)
   {
      StartVirtual(i, sig, "risk %" + DoubleToString(100.0 * risk / bal, 1) + " > %" + DoubleToString(InpMaxRiskPct, 1));
      return;
   }
   g_leg[i].pendDir = sig; g_leg[i].pendBar = iTime(_Symbol, InpSignalTF, 0);
   if(TradingAllowed() && OpenTrade(i, sig)) g_leg[i].pendDir = 0;
}

void OnNewBar()
{
   if(!ReadATR()) { SetStatus(TfName(InpSignalTF) + " verisi bekleniyor", CLR_MUTED); return; }
   if(!UpdateRegime()) { SetStatus(TfName(InpRegimeTF) + " verisi bekleniyor", CLR_MUTED); return; }
   g_lastSkip = "";
   if(g_targetHit)
   {
      SetStatus("G{u}nl{u}k hedef tamam, " + IntegerToString((InpDayStartHour + 3) % 24) + ":00 TR'de devam", CLR_GREEN);
      return;
   }
   for(int i = 0; i < NLEG; i++) ProcessLeg(i);
   string sg = "";
   for(int i = 0; i < NLEG; i++) if(g_leg[i].on && g_leg[i].sig != 0) sg += g_leg[i].code + (g_leg[i].sig > 0 ? "+ " : "- ");
   Print("[", TimeToString(iTime(_Symbol, InpSignalTF, 1), TIME_MINUTES), " ", TfName(InpSignalTF), "] kapanis ",
         DoubleToString(iClose(_Symbol, InpSignalTF, 1), 2), " | ", TfName(InpRegimeTF), " rejim ",
         (g_regime > 0 ? "YUKARI" : (g_regime < 0 ? "ASAGI" : "YOK")), " (ust ", DoubleToString(g_rUp, 0), " orta ",
         DoubleToString(g_rMid, 0), " alt ", DoubleToString(g_rLo, 0), ") | sinyal: ", (sg == "" ? "-" : sg),
         " | acik ", CountOpen(), "/", MaxOpen());
   if(CountOpen() > 0) SetStatus(IntegerToString(CountOpen()) + " pozisyon a{c}{i}k", CLR_GREEN);
   else if(g_lastSkip != "") SetStatus("Sinyal a{c}{i}lmad{i}: " + g_lastSkip, CLR_ORANGE);
   else if(g_regime == 0)
      SetStatus(TfName(InpRegimeTF) + " rejim yok: " + DoubleToString(g_rUp, 0) + " {u}st{u} / " + DoubleToString(g_rLo, 0) + " alt{i} kapan{i}{s} bekleniyor", CLR_YELLOW);
   else
   {
      string rs = (g_regime > 0) ? "YUKARI (AL)" : "A{S}A{G}I (SAT)";
      SetStatus("Rejim " + rs + ", sinyal bekleniyor", CLR_YELLOW);
   }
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
   PRect("bg",  x, y, PNL_W, 695, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("BTC HEDEF 200 BOT"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TfName(InpSignalTF) + TR("  S{u}r{u}m 19"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
   PText("dot",    x + 14, y + 47, ShortToString(0x25CF), CLR_MUTED, 12, "Segoe UI", ANCHOR_LEFT_UPPER);
   PText("status", x + 34, y + 50, "-", CLR_TEXT, 8, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);

   PSection("s_acc", x, y + 80, "HESAP");
   PRow("bal",  x, y + 104, "Bakiye / Varl{i}k");
   PRow("lev",  x, y + 125, "Algo Trading");
   PRow("risk", x, y + 146, "Lot / en b{u}y{u}k stop riski");
   PRow("cost", x, y + 167, "Spread / limit");

   PSection("s_reg", x, y + 195, "REJ{I}M (" + TfName(InpRegimeTF) + " BOLLINGER " + IntegerToString(InpRegimeN) + " / " + DoubleToString(InpRegimeK, 1) + ")");
   PRow("reg",  x, y + 219, "Rejim");
   PRow("rb",   x, y + 240, "{U}st / orta / alt");

   PSection("s_leg", x, y + 268, "KOLLAR");
   for(int i = 0; i < NLEG; i++) PRow("leg" + IntegerToString(i), x, y + 292 + 21 * i, g_leg[i].name);
   PRow("open", x, y + 292 + 21 * NLEG, "A{c}{i}k pozisyon / limit");
   PRow("flt",  x, y + 313 + 21 * NLEG, "Anl{i}k K/Z (hepsi)");

   PSection("s_st", x, y + 530, "BUG{U}N (" + IntegerToString((InpDayStartHour + 3) % 24) + ":00 TR'DEN BER{I})");
   PRow("deq",  x, y + 554, "G{u}n ba{s}{i} varl{i}k");
   PRow("dpl",  x, y + 575, "Bug{u}n K/Z / hedef");
   PRow("left", x, y + 596, "Hedefe kalan");
   PRow("day",  x, y + 617, "Bug{u}n i{s}lem (kapanan, a{c}{i}lan)");
   PRow("all",  x, y + 638, "Toplam K/Z (i{s}lem, kazanan)");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 661, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 661, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

   g_panelOn = true;
   UpdatePanel();
}

void UpdatePanel()
{
   UpdateStats(false);
   if(!g_panelOn) return;

   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   double eq  = AccountInfoDouble(ACCOUNT_EQUITY);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);

   string st = g_userPaused ? TR("Durduruldu (yeni i{s}lem yok)") : TR(g_status);
   color  sc = g_userPaused ? CLR_ORANGE : g_statusClr;
   PSetText("dot", ShortToString(0x25CF), sc);
   PSetText("status", st, sc);

   PSetText("bal_v", Money(bal, false) + " / " + Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   bool algoOn = TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) != 0 && MQLInfoInteger(MQL_TRADE_ALLOWED) != 0;
   PSetText("lev_v", algoOn ? TR("A{C}IK") : TR("KAPALI - d{u}{g}meye bas"), algoOn ? CLR_GREEN : CLR_RED);
   double lot = CalcLot();
   if(g_atr > 0.0 && bid > 0.0)
   {
      double rk = LegRiskUSD(0, 1, lot), pct = (bal > 0.0) ? 100.0 * rk / bal : 0.0;
      bool blocked = (InpMaxRiskPct > 0.0 && pct > InpMaxRiskPct);
      PSetText("risk_v", DoubleToString(lot, 2) + " lot / " + DoubleToString(rk, 2) + " $ (%" + DoubleToString(pct, 1) + ")" +
               (blocked ? TR(" A{C}ILMAZ") : ""), (blocked || pct > 10.0) ? CLR_RED : CLR_TEXT);
   }
   else PSetText("risk_v", DoubleToString(lot, 2) + " lot", CLR_TEXT);
   double cost = CostPct(bid, ask);
   PSetText("cost_v", DoubleToString(ask - bid, _Digits) + " (%" + DoubleToString(cost, 3) + ") / " +
            (InpMaxCostPct > 0.0 ? "%" + DoubleToString(InpMaxCostPct, 3) : TR("s{i}n{i}r yok")),
            (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct) ? CLR_GREEN : CLR_RED);

   if(!g_regimeOk)        PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   else if(g_regime > 0)  PSetText("reg_v", Arrow(1) + TR(" YUKARI (sadece AL)"), CLR_GREEN);
   else if(g_regime < 0)  PSetText("reg_v", Arrow(-1) + TR(" A{S}A{G}I (sadece SAT)"), CLR_RED);
   else                   PSetText("reg_v", TR("YOK (sadece B)"), CLR_YELLOW);
   PSetText("rb_v", g_rMid > 0.0 ? DoubleToString(g_rUp, 0) + " / " + DoubleToString(g_rMid, 0) + " / " + DoubleToString(g_rLo, 0) : "-", CLR_TEXT);

   double fltAll = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tt = PositionGetTicket(i);
      if(tt != 0 && IsOurs()) fltAll += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   int nOpen = 0;
   for(int i = 0; i < NLEG; i++)
   {
      string key = "leg" + IntegerToString(i) + "_v";
      if(!g_leg[i].on) { PSetText(key, TR("Kapal{i}"), CLR_MUTED); continue; }
      ulong t;
      int p = OurPositionM(LegMagic(i), t);
      if(p != 0 && PositionSelectByTicket(t))
      {
         nOpen++;
         double pr = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
         PSetText(key, Arrow(p) + (p > 0 ? " LONG " : " SHORT ") + DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + "  " + Money(pr, true),
                  p > 0 ? CLR_GREEN : CLR_RED);
      }
      else if(g_leg[i].vdir != 0)
         PSetText(key, Arrow(g_leg[i].vdir) + TR(" sanal (a{c}{i}lmad{i})"), CLR_ORANGE);
      else PSetText(key, "Yok", CLR_MUTED);
   }
   PSetText("open_v", IntegerToString(nOpen) + " / " + IntegerToString(MaxOpen()) + (InpMaxOpen > 0 ? "" : " (oto)"), nOpen >= MaxOpen() ? CLR_ORANGE : CLR_TEXT);
   if(nOpen == 0) PSetText("flt_v", "-", CLR_MUTED);
   else PSetText("flt_v", Money(fltAll, true), fltAll > 0 ? CLR_GREEN : (fltAll < 0 ? CLR_RED : CLR_TEXT));

   double gain = DayGain();
   PSetText("deq_v", g_dayEq > 0.0 ? Money(g_dayEq, false) : TR("pozisyon kapan{i}nca"), CLR_TEXT);
   PSetText("dpl_v", Money(gain, true) + " / " + (InpDailyTarget > 0.0 ? Money(InpDailyTarget, true) : "yok"),
            gain > 0 ? CLR_GREEN : (gain < 0 ? CLR_RED : CLR_TEXT));
   if(InpDailyTarget <= 0.0)  PSetText("left_v", "-", CLR_MUTED);
   else if(g_targetHit)       PSetText("left_v", TR("TAMAM - sabah devam"), CLR_GREEN);
   else                       PSetText("left_v", Money(MathMax(0.0, InpDailyTarget - gain), false), CLR_YELLOW);
   PSetText("day_v", Money(g_todayPL, true) + "  (" + IntegerToString(g_todayTrades) + ", " + IntegerToString(g_todayOpened) + ")",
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
         yes = (MessageBox(TR("Botun t{u}m a{c}{i}k pozisyonlar{i} kapat{i}ls{i}n m{i}?"), "BTC Hedef 200 Bot",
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
   if(InpRegimeN < 2 || InpRegimeK <= 0.0 || InpATRPeriod < 1 || InpDonSLATR <= 0.0 || InpDonTrailATR < 0.0 ||
      InpBurstK <= 0.0 || InpBurstDays < 2 || InpBurstHoldBars < 1 || InpBurstSLATR <= 0.0 || InpBandSLATR <= 0.0 ||
      InpEmaSLATR <= 0.0 || InpLot <= 0.0 || InpMaxOpen < 0 || InpMaxRiskPct < 0.0 || InpDailyTarget < 0.0 ||
      InpDayStartHour < 0 || InpDayStartHour > 23)
   {
      Print("BTC_19_Hedef_200: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();

   DefineLegs();
   g_atrHandle = iATR(_Symbol, InpSignalTF, InpATRPeriod);
   if(g_atrHandle == INVALID_HANDLE) { Print("BTC_19: ATR olusturulamadi, hata ", GetLastError()); return INIT_FAILED; }
   for(int i = 0; i < NLEG; i++)
   {
      if(g_leg[i].type == T_BAND)
      {
         g_leg[i].handle = iBands(_Symbol, InpSignalTF, g_leg[i].n, 0, g_leg[i].k, PRICE_CLOSE);
         if(g_leg[i].handle == INVALID_HANDLE) { Print("BTC_19: Bollinger olusturulamadi, hata ", GetLastError()); return INIT_FAILED; }
      }
      else if(g_leg[i].type == T_EMA)
      {
         g_leg[i].handle  = iMA(_Symbol, InpSignalTF, g_leg[i].n, 0, MODE_EMA, PRICE_CLOSE);             // 9
         g_leg[i].handle2 = iMA(_Symbol, InpSignalTF, (int)g_leg[i].k, 0, MODE_EMA, PRICE_CLOSE);        // 21
         if(g_leg[i].handle == INVALID_HANDLE || g_leg[i].handle2 == INVALID_HANDLE)
         { Print("BTC_19: EMA olusturulamadi, hata ", GetLastError()); return INIT_FAILED; }
      }
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      for(int i = 1; i < NLEG; i++) g_leg[i].on = false;
      Print("BTC_19: hesap Hedge degil, sadece A kolu calisir.");
   }

   g_lastBar = iTime(_Symbol, InpSignalTF, 0);   // ilk sinyal icin sonraki mum kapanisini bekle
   DayCheck();
   ReadATR();
   UpdateRegime();
   for(int i = 0; i < NLEG; i++) if(g_leg[i].on) ReadLeg(i);
   SetStatus("{I}lk kontrol " + TimeToString(iTime(_Symbol, InpSignalTF, 0) + PeriodSeconds(InpSignalTF), TIME_MINUTES) +
             " (" + TfName(InpSignalTF) + " kapan{i}{s}{i})", CLR_MUTED);

   bool showPanel = InpShowPanel && (MQLInfoInteger(MQL_TESTER) == 0 || MQLInfoInteger(MQL_VISUAL_MODE) != 0);
   if(showPanel)
   {
      if(InpStyleChart) StyleChart();
      BuildPanel();
   }
   Print("BTC_19_Hedef_200 basladi: ", _Symbol, " lot ", DoubleToString(CalcLot(), 2), " en fazla ", MaxOpen(),
         " pozisyon, risk siniri %", DoubleToString(InpMaxRiskPct, 1), " gunluk hedef +", DoubleToString(InpDailyTarget, 0),
         " $ kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_atrHandle != INVALID_HANDLE) IndicatorRelease(g_atrHandle);
   for(int i = 0; i < NLEG; i++)
   {
      if(g_leg[i].handle != INVALID_HANDLE) IndicatorRelease(g_leg[i].handle);
      if(g_leg[i].handle2 != INVALID_HANDLE) IndicatorRelease(g_leg[i].handle2);
   }
   ObjectsDeleteAll(0, PNL);
   Comment("");
   ChartRedraw(0);
}

void OnTimer()
{
   DayCheck();
   CheckTarget();
   if(!g_regimeOk || g_atr <= 0.0)
   {
      ReadATR(); UpdateRegime();
      for(int i = 0; i < NLEG; i++) if(g_leg[i].on) ReadLeg(i);
   }
   UpdatePanel();
}

void OnTick()
{
   DayCheck();
   CheckTarget();
   datetime bar = iTime(_Symbol, InpSignalTF, 0);
   if(bar == 0) return;
   if(bar != g_lastBar)
   {
      g_lastBar = bar;
      for(int i = 0; i < NLEG; i++) g_leg[i].pendDir = 0;
      OnNewBar();
      return;
   }
   // giris gonderilemediyse (orn. o an spread yuksek) ayni mumun ilk saniyelerinde tekrar dene
   if(g_userPaused || g_targetHit || TimeCurrent() < g_errorUntil) return;
   for(int i = 0; i < NLEG; i++)
   {
      if(g_leg[i].pendDir == 0) continue;
      ulong t;
      if(OurPositionM(LegMagic(i), t) != 0 || bar != g_leg[i].pendBar || TimeCurrent() - bar > InpEntryWindowSec ||
         CountOpen() >= MaxOpen())
      { g_leg[i].pendDir = 0; continue; }
      if(TradingAllowed() && OpenTrade(i, g_leg[i].pendDir)) g_leg[i].pendDir = 0;
   }
}
