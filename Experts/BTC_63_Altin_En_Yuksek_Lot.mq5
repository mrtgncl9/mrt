//+------------------------------------------------------------------+
//|                                 BTC_63_Altin_En_Yuksek_Lot.mq5  |
//|   Surum 62 + LOT TEMINATIN IZIN VERDIGI EN YUKSEK    SURUM 63     |
//+------------------------------------------------------------------+
//
// ISTEK (15 Aralik 2026): "Dosya ver, lotu en yuksege cek, dene".
// NASIL: surum 62 aynen (2 saat trend yonunde RSI 72/28, 5 emir ayni anda, stop yok, +20 $ sepet, kurtarma -150 -> -50,
//  kilit 100 $ / %75, tur riski 200 $, kasa, gun +300, spread siniri 0.30 $). TEK FARK LOT: her sepet acilirken bos teminatin
//  %90'i (InpMarginUsePct) 5 emre bolunur, emir basi lot = izin verilen en yuksek (200 $, 1:2000, 3 700 $: 5 x 0.19 = 0.95 lot).
//  Sepet hedefi +20 $, kurtarma, kilit, tur riski 200 $ ve gunluk hedef +300 $ DEGISMEDI (lotla buyumez). InpMaxLotByMargin
//  false = surum 62 (5 x 0.03, bakiyeye gore).
// TEST (Tools/research/altin_en_yuksek_lot.py; 200 $ ile 22 islem gunu, Subat 2022 - Kasim 2026, panel spreadi 0.20 $,
//  1 dk mum icinde fiyat once ters ucu sonra lehte ucu gezer; 200 $ tur riski biterse bot durur):
//                         gun basi $ (2022-24 / 2025-26)  22 gunde 20 $ alti biter   ortanca bitis gunu   1-10 Ara 2026
//   0.15 lot (surum 62)   +0.95 / +2.68                   %33 / %28                  -                    200 -> 340
//   0.30 lot              -2.36 / -3.11                   %42 / %40                  -                    200 -> 165
//   0.50 lot              -3.92 / -5.33                   %49 / %51                  - / 13. gun          200 -> 158
//   1.00 lot              -5.43 / -8.67                   %59 / %91                  8. / 3. gun          200 -> 75
//   EN YUKSEK (bu surum)  -7.97 / -8.64                   %72 / %86                  5. / 3. gun          200 -> 71 (1. gun)
//  Hicbir lotta gunde +300 $ olan gun yok (%0). 1 Aralik 2026 EN YUKSEK: 5 sepet ayni dakikalarda +20 $ (0.95 -> 1.35 lot;
//  sepet basina spread 19-27 $), sonra 1.45 lot SATIS: spread yuzunden kilit (100 $ / %75) hemen -29 $ ile kapatti, sonra 1.3
//  lot SATIS -200 $ tur riskine dustu: bakiye 71 $, bot durdu. Yani: +20 $ cok hizli gelir ama 1 ters sepet 200 $ goturur;
//  1 lotta +20 $ hedef sadece 0.20 $ fiyat hareketi, spread ile ayni boyda.
// DIKKAT: Strategy Tester'da kaldirac 1:2000 secin; 1:200'de 200 $ ile en yuksek lot 5 x 0.01 olur (surum 62'den kucuk).
//  Broker teminat cagrisi / stop out tur riskinden once kapatabilir. Sadece demo. Eski EA'lari silin.
//+------------------------------------------------------------------+
#property copyright "Educational Gold Micro"
#property version   "63.00"

#include <Trade\Trade.mqh>

enum ENUM_ACILIS
{
   ACILIS_KADEMELI = 0,   // Her yeni 1 dk mumda 1 islem ekle (surum 40/41)
   ACILIS_HEPSI    = 1,   // Sepet bosken hepsini AYNI ANDA ac (surum 42-48)
   ACILIS_TERSE_EKLE = 2  // KADEMELI: az islemle ac, fiyat her InpAddStepUSD $ ters gidince 1 ekle (varsayilan)
};

enum ENUM_YON
{
   YON_SON5       = 0,   // M1: son 5 dk yonu
   YON_SON15      = 1,   // M1: son 15 dk yonu
   YON_SON30      = 2,   // M1: son 30 dk yonu
   YON_SON60      = 3,   // M1: son 60 dk yonu
   YON_EMA20_50   = 4,   // M1: EMA20 / EMA50
   YON_EMA50_200  = 5,   // M1: EMA50 / EMA200
   YON_EMA100     = 6,   // M1: fiyat EMA100 ustu al / alti sat
   YON_EGIM30     = 7,   // M1: son 30 dk egimi (regresyon)
   YON_EGIM60     = 8,   // M1: son 60 dk egimi (regresyon)
   YON_SUPERTREND = 9,   // M1: Supertrend (ATR 10 x 3)
   YON_KIRILIM20  = 10,  // M1: son 20 dk en yuksek / en dusuk kirilimi
   YON_KANAL60    = 11,  // M1: son 60 dk araliginin ust / alt yarisi
   YON_UYUM_5_60  = 12,  // M1: son 5 dk ve son 60 dk ayni yondeyse
   YON_UYUM4      = 13,  // M1: son 5, 15, 30, 60 dk HEPSI ayni yondeyse (surum 47)
   YON_TREND_GERI = 14,  // M1: EMA100 trendinde son 3 dk geri cekilince trend yonunde
   YON_OYLAMA     = 15,  // M1: 8 gosterge oylamasi (son 5/15/30/60, EMA20/50, EMA50/200, egim30, Supertrend)
   YON_RSI_GERI   = 16,  // GERI DONUS: RSI 75 ustu SAT, 25 alti AL (varsayilan)
   YON_SICRAMA_GERI = 17, // GERI DONUS: son 5 dk 4 $ yukari = SAT, 4 $ asagi = AL
   YON_BOLLINGER_GERI = 18, // GERI DONUS: Bollinger (20, 2) ust bant ustu SAT, alt bant alti AL
   YON_ORT240_GERI = 19  // GERI DONUS: 4 saat ortalamasinin (SMA240) 5 $ ustu SAT, 5 $ alti AL
};

//--- Islem
input double          InpLot            = 0.03;       // Lot (HER EMIR, bakiye InpLotPerBalanceUSD iken; altinda 0.01 = 1 ons)
input bool            InpMaxLotByMargin = true;       // EN YUKSEK LOT (surum 63): emir basi lot = bos teminatin InpMarginUsePct %'si / emir sayisi; false = asagidaki ayarlar (surum 62)
input double          InpMarginUsePct   = 90.0;       // EN YUKSEK LOT: bos teminatin kac %'si kullanilsin (90 = %90; az = daha kucuk lot)
input double          InpMarginMaxLot   = 50.0;       // EN YUKSEK LOT: emir basi ust sinir (lot)
input double          InpLotPerBalanceUSD = 200.0;    // LOT BAKIYEYE GORE (InpMaxLotByMargin false iken): her bu kadar $ bakiye icin InpLot (200 $ = 0.03, 400 $ = 0.06 ...); 0 = hep InpLot (surum 59)
input double          InpMaxLot         = 0.15;       // LOT BAKIYEYE GORE: emir basi en fazla lot (0.15 = 5 kat: sepet +100 $, tur riski 1000 $)
input int             InpMaxOpen        = 5;          // AYNI ANDA en fazla kac emir (piyasaya gore 5..8 icin 8 + InpRangeUSDPerTrade 40)
input int             InpMinOrders      = 5;          // AYNI ANDA en az kac emir (5 x 0.03 = +20 $ medyan 4 dk; 3 = 8 dk, daha az patlama)
input double          InpBalancePerTrade = 0.0;       // 0 = hep InpMaxOpen islem. PARAYA GORE: turdaki riskli para (200 $ + tur kari) her bu kadar $ icin 1 islem (200 $ = 2, 800 $+ = 8); 0 = hep en fazla
input double          InpRangeUSDPerTrade = 0.0;      // 0 = HEP InpMaxOpen (5) emir. PIYASAYA GORE: emir = bu / son 60 dk aralik $ (en az InpMinOrders)
input int             InpRangeBars      = 60;         // aralik icin son kac 1 dk mum
input ENUM_ACILIS     InpOpenMode       = ACILIS_HEPSI; // Acilis: HEPSI AYNI ANDA (varsayilan) / kademeli (ters gidince ekle) / her dakika 1
input int             InpFirstTrades    = 2;          // KADEMELI: sepet kac islemle AYNI ANDA acilir (surum 49: 1)
input double          InpAddStepUSD     = 3.0;        // KADEMELI: fiyat en kotu giristen bu kadar $ ters gidince 1 islem ekle (yer varsa)
input double          InpBasketTargetUSD = 20.0;      // SEPET: acik islemlerin TOPLAM kari bu kadar olunca hepsi kapanir ($, spread dahil)
input double          InpRescueAtUSD    = 150.0;      // KURTARMA: sepet bu kadar $ eksi gorurse hedef InpRescueTargetUSD olur (0 = kapali)
input double          InpRescueTargetUSD = -50.0;     // KURTARMA hedefi: sepet toplami bu $'a donunce hepsi kapanir (eksi = kucuk zararla cik)
input double          InpBasketStopUSD  = 0.0;        // SEPET: toplam zarar bu kadar olunca hepsi kapanir (0 = yok, gunluk zarar siniri calisir)
input double          InpTradeTargetUSD = 0.0;        // Tek islem TP $ (0 = yok, sepet hedefi kullanilir)
input double          InpTradeStopUSD   = 0.0;        // Tek islem stop $ (0 = YOK; surum 43'te 100)
input int             InpMaxHoldMin     = 0;          // Her islem en gec kac dk sonra kapanir (0 = sure siniri yok; 10 dk testte cok kotu)
input ENUM_YON        InpSignal         = YON_RSI_GERI; // M1 yon yontemi (her 1 dk mum kapanisinda)
input int             InpVoteMin        = 6;          // Oylama: en az oy farki (1-8)
input int             InpEmaFast        = 20;         // M1 EMA hizli
input int             InpEmaSlow        = 50;         // M1 EMA yavas
input int             InpEmaTrend       = 100;        // M1 EMA trend (fiyat ustu / alti, geri cekilme)
input int             InpEmaLong        = 200;        // M1 EMA uzun
input int             InpSuperATR       = 10;         // M1 Supertrend ATR periyodu
input double          InpSuperMult      = 3.0;        // M1 Supertrend carpani
input int             InpRsiPeriod      = 14;         // GERI DONUS: RSI periyodu (M1)
input double          InpRsiHigh        = 72.0;       // GERI DONUS: RSI bunun USTU = SAT (surum 52: 75, daha az bekler)
input double          InpRsiLow         = 28.0;       // GERI DONUS: RSI bunun ALTI = AL (surum 52: 25)
input int             InpMaxWaitMin     = 0;          // EN GEC bu kadar dk: RSI 72/28 gelmezse RSI tarafina gore gir; 0 = KAPALI (surum 58; 15 = surum 56-57, testte daha cok zarar)
input int             InpTrendGuardMin  = 60;         // TREND KORUMA: son kac dk
input double          InpTrendGuardPct  = 0.0;        // TREND KORUMA: son 60 dk fiyat bu %'den fazla yukari = SAT yok, asagi = AL yok; 0 = KAPALI (surum 61; surum 58-60: 0.25)
input int             InpTrendDirMin    = 120;        // TREND YONU: son kac dk (120 = 2 saat; 240 = 4 saat, gunde 2 sepet ama zor testte zarar); 0 = kapali (surum 60)
input double          InpTrendDirPct    = 0.10;       // TREND YONU: son 2 saat bu %'den fazla YUKARI = sadece AL, ASAGI = sadece SAT, arada sepet yok (0.10 = ~3.7 $)
input int             InpJumpMin        = 5;          // GERI DONUS sicrama: son kac dk
input double          InpJumpUSD        = 4.0;        // GERI DONUS sicrama: en az kac $ hareket
input int             InpBandPeriod     = 20;         // GERI DONUS Bollinger: periyot
input double          InpBandDev        = 2.0;        // GERI DONUS Bollinger: sapma carpani
input int             InpAvgPeriod      = 240;        // GERI DONUS ortalama: SMA periyodu (240 dk = 4 saat)
input double          InpAvgDistUSD     = 5.0;        // GERI DONUS ortalama: fiyat ortalamadan en az kac $ uzak
//--- Gun
input double          InpDailyTarget    = 300.0;      // GUNLUK HEDEF: gun (kapanan + acik) +300 $ olunca o gun yeni sepet yok (surum 58: 60 = testte daha az zarar)
input double          InpDailyLossUSD   = 0.0;        // Gunluk zarar siniri $ (0 = YOK; surum 43'te 60)
input int             InpMaxTrades      = 300;        // Gunde en fazla islem
input int             InpDayStartHour   = 5;          // Gun baslangici, SUNUCU saati (Exness UTC: 5 = TR 08:00)
input int             InpDayEndHour     = 20;         // Gun sonu saati, SUNUCU (20 + dk 45 = TR 23:45 kapanir; -1 = yok, 24 saat)
input int             InpDayEndMin      = 45;         // Gun sonu dakikasi (bundan sonra yeni sepet yok)
input bool            InpCarryOpen      = true;       // Gun sonunda acik sepeti KAPATMA: +20 $ olana kadar tut (gece / hafta sonu dahil)
//--- Kar kilidi
input double          InpLockMinUSD     = 100.0;      // KAR KILIDI: botun kari en az bu kadar olunca devreye girer ($; 0 = kilit yok)
input double          InpLockPct        = 75.0;       // KAR KILIDI: tur kari en yuksek tur karinin bu %'sine inerse hepsi kapanir, kar kasaya
input bool            InpAutoResume     = true;       // Kilitten sonra bot KENDI devam eder (false = durur, BASLAT bekler)
input int             InpLockResumeMin  = 1;          // Kilitten kac dk sonra kendi devam eder
input double          InpNewRiskMinUSD  = 50.0;       // RISK BITTI sonrasi: hesaba en az bu kadar $ yatirilirsa yeni tur KENDI baslar (riske sadece yatan para girer); 0 = kapali
input bool            InpRestartNewDay  = false;      // RISK BITTI sonrasi ertesi gun KASADAN yeni tur (DIKKAT: testte 22 gunde hesaplarin ~%94'u sifir)
input double          InpRiskUSD        = 200.0;      // KASA: her turda riske acik para $ (bakiye azsa bakiye); bu kadar kaybedilirse bot tamamen durur, kasa korunur (0 = tum bakiye)
//--- Maliyet
input double          InpMaxSpreadUSD   = 0.30;       // SPREAD SINIRI: alis-satis farki bu $'dan fazlaysa yeni emir yok (testte 0.37 $'da basa bas); 0 = yok (surum 61)
input double          InpMaxCostPct     = 0.025;      // Maks. maliyet % (spread+komisyon; %0.025 = 3 670 $'da 0.92 $). 0 = sinir yok
input double          InpCommissionLot  = 0.0;        // Komisyon $ / 1 lot (gidis-donus, Raw/Zero hesap)
input int             InpSlippagePoints = 1000;       // Maksimum kayma (point)
//--- Genel
input ulong           InpMagic          = 20261600;   // Magic number
input string          InpComment        = "ALTIN-EN-YUKSEK-LOT";// Emir yorumu
//--- Panel
input bool            InpShowPanel      = true;       // Grafik paneli goster
input int             InpPanelX         = 12;         // Panel X
input int             InpPanelY         = 28;         // Panel Y
input bool            InpStyleChart     = true;       // Koyu grafik temasi

CTrade   trade;
int      g_h1Ema      = INVALID_HANDLE;
int      g_fastEma    = INVALID_HANDLE;
int      g_slowEma    = INVALID_HANDLE;
int      g_e100       = INVALID_HANDLE;
int      g_e200       = INVALID_HANDLE;
int      g_rsi        = INVALID_HANDLE;
int      g_sma        = INVALID_HANDLE;
double   g_rsiVal     = 0.0;      // son kapanan mumun RSI degeri (panel)
datetime g_waitFrom   = 0;        // sepet yok: bekleme sayacinin basi (eklenince / sepet kapaninca)
double   g_lotOrder   = 0.0;      // EN YUKSEK LOT: bu sepetin emir basi lotu (sepet acilirken teminattan)
double   g_k          = 1.0;      // LOT KATI: bu sepetin lotu InpLot x g_k; hedef, kurtarma, kilit ve tur riski de g_k kati
bool     g_rescue     = false;    // KURTARMA: acik sepet -150 $ gordu, hedef -50 $
double   g_trendPct   = 0.0;      // son 60 dk fiyat degisimi %
int      g_blocked    = 0;        // bu mumda engellendi: trend koruma -1 SAT, 1 AL; trend yonu -2 SAT, 2 AL
double   g_dirPct     = 0.0;      // son InpTrendDirMin dk fiyat degisimi % (TREND YONU)
bool     g_forced     = false;    // bu sinyal "en gec InpMaxWaitMin" kuraliyla mi
double   g_range      = 0.0;      // son InpRangeBars mumun en yuksek - en dusuk araligi $ (panel)
double   g_nextAdd    = 0.0;      // kademeli: sonraki ekleme fiyati (0 = yok)
int      g_m5 = 0, g_m15 = 0, g_m30 = 0, g_m60 = 0;   // panel: M1 yon oklari
int      g_voteUp     = 0;        // 8 gostergeden AL diyen
int      g_voteDn     = 0;        // 8 gostergeden SAT diyen
bool     g_voteOk     = false;
int      g_fillDir    = 0;        // ayni anda acilan sepetin yonu (reddedilen emir tamamlanir)
datetime g_fillUntil  = 0;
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
int      g_basketN    = 0;        // acik sepetin hedef islem sayisi (bakiyeye gore)
datetime g_lockStart  = 0;        // kar kilidi: bu andan beri botun kari sayilir
double   g_lockPL     = 0.0;      // kar kilidi: g_lockStart'tan beri kapanan islemlerin kari
double   g_lockPeak   = 0.0;      // kar kilidi: bu turdaki en yuksek kapanan kar (g_base'e gore)
double   g_lockSaved  = 0.0;      // kar kilidi: son kilitte kasaya giren
bool     g_lockHit    = false;    // kar kilidi tetiklendi (bekleme / durdu)
double   g_base       = 0.0;      // KASA: kilitlenen toplam kar (botun kari bu seviyenin altina en fazla g_riskR iner)
double   g_riskR      = 0.0;      // KASA: turda riske acik para
datetime g_lockUntil  = 0;        // kilitten sonra kendi devam zamani
bool     g_riskOut    = false;    // turdaki risk parasi bitti, bot tamamen durdu
double   g_kasaBal    = 0.0;      // risk bitince korunan bakiye (para yatirma bunun ustune bakar)
datetime g_outDay     = 0;        // risk bittigi gun (InpRestartNewDay)
datetime g_outTime    = 0;        // risk bittigi an (bundan sonraki para yatirma sayilir)
datetime g_depAt      = 0;        // para yatirma kontrolu (2 sn'de bir)
string   g_doneWhy    = "";
color    g_doneClr    = C'125,135,158';

const string PNL = "A63PNL_";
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
// Sepette kac islem: her InpBalancePerTrade $ bakiye icin 1 (en az 1, en fazla InpMaxOpen)
double RangeUSD(int nb)
{                                                   // kapanan son nb mumun en yuksek - en dusuk fiyati
   int ih = iHighest(_Symbol, PERIOD_M1, MODE_HIGH, nb, 1), il = iLowest(_Symbol, PERIOD_M1, MODE_LOW, nb, 1);
   if(ih < 0 || il < 0) return 0.0;
   double hh = iHigh(_Symbol, PERIOD_M1, ih), ll = iLow(_Symbol, PERIOD_M1, il);
   if(hh <= 0.0 || ll <= 0.0 || hh < ll) return 0.0;
   return hh - ll;
}

// Sepette kac emir: PIYASAYA GORE InpRangeUSDPerTrade / son 60 dk aralik (en az InpMinOrders, en fazla InpMaxOpen);
// InpBalancePerTrade > 0 ise ayrica paraya gore ust sinir
int TargetCount()
{
   int n = InpMaxOpen;
   if(InpRangeUSDPerTrade > 0.0)
   {
      g_range = RangeUSD(InpRangeBars);
      int r = (g_range > 0.0) ? (int)MathFloor(InpRangeUSDPerTrade / g_range) : 1;   // veri yoksa temkinli: 1
      if(r < n) n = r;
   }
   if(InpBalancePerTrade > 0.0)
   {
      double cap = AccountInfoDouble(ACCOUNT_BALANCE);
      if(g_riskR > 0.0) cap = g_riskR + (g_lockPL - g_base);   // turdaki riskli para: risk + tur kari (kasa haric)
      int b = (int)MathFloor(cap / InpBalancePerTrade);
      if(b < n) n = b;
   }
   if(n < InpMinOrders) n = InpMinOrders;            // tek emir olmasin
   if(n < 1) n = 1;
   if(n > InpMaxOpen) n = InpMaxOpen;
   return n;
}

int CurCap(int open) { return (open > 0 && g_basketN > 0) ? g_basketN : TargetCount(); }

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

string GvName(string k) { return "BTC63_" + k + "_" + _Symbol + "_" + IntegerToString((long)InpMagic); }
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
string Arrow(int d) { return d > 0 ? ShortToString(0x25B2) : (d < 0 ? ShortToString(0x25BC) : "-"); }

double BufAt(int handle, int shift)
{
   if(handle == INVALID_HANDLE) return 0.0;
   double b[];
   ArraySetAsSeries(b, true);
   if(CopyBuffer(handle, 0, shift, 1, b) < 1) return 0.0;
   return b[0];
}

int Mom(int k)
{                                                   // son k dakikanin yonu (kapanan mumlar)
   double c1 = iClose(_Symbol, PERIOD_M1, 1), c = iClose(_Symbol, PERIOD_M1, k + 1);
   return (c1 > 0.0 && c > 0.0) ? Sgn(c1 - c) : 0;
}

bool UpdateRegime()
{
   int t = Mom(60);
   if(t == 0) return false;
   g_regime = t;
   return true;
}

int Slope(int n)
{                                                   // son n kapanan 1 dk mumun dogrusal egimi
   double cl[];
   ArraySetAsSeries(cl, false);
   if(CopyClose(_Symbol, PERIOD_M1, 1, n, cl) < n) return 0;   // cl[0] en eski
   double s = 0.0, mid = (n - 1) / 2.0;
   for(int i = 0; i < n; i++) s += (i - mid) * cl[i];
   return Sgn(s);
}

void M1Structure(int &st, int &br)
{                                                   // Supertrend ve 20 dk kirilim durumu (son 1500 kapanan mum)
   st = 0; br = 0;
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, PERIOD_M1, 1, 1500, r);        // r[0] en eski, r[n-1] son kapanan
   if(n < InpSuperATR + 50) return;
   double atr = 0.0, up = 0.0, dn = 0.0;
   int d = 1, sb = 0;
   for(int k = 0; k < n; k++)
   {
      double tr = r[k].high - r[k].low;
      if(k > 0) tr = MathMax(tr, MathMax(MathAbs(r[k].high - r[k - 1].close), MathAbs(r[k].low - r[k - 1].close)));
      atr = (k == 0) ? tr : atr + (tr - atr) / InpSuperATR;
      double mid = 0.5 * (r[k].high + r[k].low);
      double bu = mid + InpSuperMult * atr, bl = mid - InpSuperMult * atr;
      if(k == 0) { up = bu; dn = bl; }
      else
      {
         up = (bu < up || r[k - 1].close > up) ? bu : up;
         dn = (bl > dn || r[k - 1].close < dn) ? bl : dn;
      }
      if(d == 1 && r[k].close < dn) d = -1;
      else if(d == -1 && r[k].close > up) d = 1;
      if(k >= 20)
      {
         double hh = r[k - 20].high, ll = r[k - 20].low;
         for(int j = k - 19; j < k; j++) { hh = MathMax(hh, r[j].high); ll = MathMin(ll, r[j].low); }
         if(r[k].close > hh) sb = 1;
         else if(r[k].close < ll) sb = -1;
      }
   }
   st = d; br = sb;
}

int Channel(int nb)
{
   int ih = iHighest(_Symbol, PERIOD_M1, MODE_HIGH, nb, 1), il = iLowest(_Symbol, PERIOD_M1, MODE_LOW, nb, 1);
   if(ih < 0 || il < 0) return 0;
   double hh = iHigh(_Symbol, PERIOD_M1, ih), ll = iLow(_Symbol, PERIOD_M1, il), c1 = iClose(_Symbol, PERIOD_M1, 1);
   if(hh <= 0.0 || ll <= 0.0 || c1 <= 0.0) return 0;
   return Sgn(c1 - 0.5 * (hh + ll));
}

int Revert(double x, double lim)
{                                                   // geri donus: x yukari asiri = SAT (-1), asagi asiri = AL (+1)
   return (x >= lim) ? -1 : ((x <= -lim) ? 1 : 0);
}

int BandRevert()
{                                                   // Bollinger (testteki gibi: son InpBandPeriod kapanis, ornek std)
   double cl[];
   ArraySetAsSeries(cl, false);
   int n = InpBandPeriod;
   if(CopyClose(_Symbol, PERIOD_M1, 1, n, cl) < n) return 0;
   double m = 0.0, s = 0.0;
   for(int i = 0; i < n; i++) m += cl[i];
   m /= n;
   for(int i = 0; i < n; i++) s += (cl[i] - m) * (cl[i] - m);
   double sd = MathSqrt(s / (n - 1)), c1 = cl[n - 1];
   if(c1 > m + InpBandDev * sd) return -1;
   if(c1 < m - InpBandDev * sd) return 1;
   return 0;
}

int MikroSignal()
{                                                   // M1 YON MOTORU (testteki ile ayni hesap, sadece 1 dk mumlar)
   int m5 = Mom(5), m15 = Mom(15), m30 = Mom(30), m60 = Mom(60);
   double c1 = iClose(_Symbol, PERIOD_M1, 1);
   double e20 = BufAt(g_fastEma, 1), e50 = BufAt(g_slowEma, 1), e100 = BufAt(g_e100, 1), e100b = BufAt(g_e100, 11), e200 = BufAt(g_e200, 1);
   int x2050  = (e20 > 0.0 && e50 > 0.0) ? Sgn(e20 - e50) : 0;
   int x50200 = (e50 > 0.0 && e200 > 0.0) ? Sgn(e50 - e200) : 0;
   int p100   = (e100 > 0.0 && c1 > 0.0) ? Sgn(c1 - e100) : 0;
   int s30 = Slope(30);
   int st, br;
   M1Structure(st, br);
   g_m5 = m5; g_m15 = m15; g_m30 = m30; g_m60 = m60;
   if(m60 != 0) g_regime = m60;
   int v[8];
   v[0] = m5; v[1] = m15; v[2] = m30; v[3] = m60; v[4] = x2050; v[5] = x50200; v[6] = s30; v[7] = st;
   g_voteUp = 0; g_voteDn = 0;
   for(int i = 0; i < 8; i++) { if(v[i] > 0) g_voteUp++; else if(v[i] < 0) g_voteDn++; }
   g_voteOk = true;
   int vote = g_voteUp - g_voteDn;
   g_rsiVal = BufAt(g_rsi, 1);
   switch(InpSignal)
   {
      case YON_RSI_GERI:
         if(g_rsiVal <= 0.0) return 0;
         return (g_rsiVal > InpRsiHigh) ? -1 : ((g_rsiVal < InpRsiLow) ? 1 : 0);
      case YON_SICRAMA_GERI:
      {
         double cj = iClose(_Symbol, PERIOD_M1, InpJumpMin + 1);
         return (c1 > 0.0 && cj > 0.0) ? Revert(c1 - cj, InpJumpUSD) : 0;
      }
      case YON_BOLLINGER_GERI: return BandRevert();
      case YON_ORT240_GERI:
      {
         double sm = BufAt(g_sma, 1);
         return (c1 > 0.0 && sm > 0.0) ? Revert(c1 - sm, InpAvgDistUSD) : 0;
      }
      case YON_SON5:       return m5;
      case YON_SON15:      return m15;
      case YON_SON30:      return m30;
      case YON_SON60:      return m60;
      case YON_EMA20_50:   return x2050;
      case YON_EMA50_200:  return x50200;
      case YON_EMA100:     return p100;
      case YON_EGIM30:     return s30;
      case YON_EGIM60:     return Slope(60);
      case YON_SUPERTREND: return st;
      case YON_KIRILIM20:  return br;
      case YON_KANAL60:    return Channel(60);
      case YON_UYUM_5_60:  return (m5 == m60) ? m5 : 0;
      case YON_UYUM4:      return (m5 == m15 && m15 == m30 && m30 == m60) ? m5 : 0;
      case YON_TREND_GERI:
      {
         int tr = (e100 > 0.0 && e100b > 0.0 && Sgn(e100 - e100b) == p100) ? p100 : 0;
         int m3 = Mom(3);
         return (tr != 0 && m3 == -tr) ? tr : 0;
      }
   }
   return (vote >= InpVoteMin) ? 1 : ((vote <= -InpVoteMin) ? -1 : 0);
}

string SignalName()
{
   switch(InpSignal)
   {
      case YON_SON5:       return "M1 son 5 dk";
      case YON_SON15:      return "M1 son 15 dk";
      case YON_SON30:      return "M1 son 30 dk";
      case YON_SON60:      return "M1 son 60 dk";
      case YON_EMA20_50:   return "M1 EMA" + IntegerToString(InpEmaFast) + " / EMA" + IntegerToString(InpEmaSlow);
      case YON_EMA50_200:  return "M1 EMA" + IntegerToString(InpEmaSlow) + " / EMA" + IntegerToString(InpEmaLong);
      case YON_EMA100:     return "M1 fiyat / EMA" + IntegerToString(InpEmaTrend);
      case YON_EGIM30:     return "M1 30 dk e{g}im";
      case YON_EGIM60:     return "M1 60 dk e{g}im";
      case YON_SUPERTREND: return "M1 Supertrend";
      case YON_KIRILIM20:  return "M1 20 dk k{i}r{i}l{i}m";
      case YON_KANAL60:    return "M1 60 dk kanal";
      case YON_UYUM_5_60:  return "M1 5 + 60 dk ayn{i}";
      case YON_UYUM4:      return "M1 uyum 5/15/30/60 dk";
      case YON_TREND_GERI: return "M1 trend + geri {c}ekilme";
      case YON_RSI_GERI:   return "RSI" + IntegerToString(InpRsiPeriod) + " a{s}{i}r{i} u{c} geri d{o}n{u}{s}";
      case YON_SICRAMA_GERI: return IntegerToString(InpJumpMin) + " dk " + DoubleToString(InpJumpUSD, 0) + " $ s{i}{c}rama geri";
      case YON_BOLLINGER_GERI: return "Bollinger " + IntegerToString(InpBandPeriod) + " geri d{o}n{u}{s}";
      case YON_ORT240_GERI: return "SMA" + IntegerToString(InpAvgPeriod) + " " + DoubleToString(InpAvgDistUSD, 0) + " $ geri d{o}n{u}{s}";
   }
   return "M1 oylama (fark >= " + IntegerToString(InpVoteMin) + ")";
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
datetime WaitFrom()
{                                                   // bekleme sayacinin basi: sepet kapanisi / bot eklenmesi, en erken gun basi (TR 08:00)
   if(g_waitFrom == 0) return 0;
   return (g_dayKey > g_waitFrom) ? g_dayKey : g_waitFrom;
}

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
   if(InpDayEndHour >= 0 && !InpCarryOpen && OurCount(nb, ns, v, f) > 0) { CloseAllOurs(); Print("Yeni gun: onceki gunden kalan islemler kapatildi"); }
   g_dayKey = k; g_done = false; g_doneWhy = ""; g_dayTrades = 0; g_expired = 0; g_baskets = 0; g_basketWins = 0; g_histDirty = true;
   SaveDay();
}

// LOT KATI: bakiye / InpLotPerBalanceUSD (asagi yuvarlanir), 1 .. InpMaxLot / InpLot
double LotMult()
{
   if(InpLotPerBalanceUSD <= 0.0 || InpLot <= 0.0) return 1.0;
   double km = MathFloor(InpMaxLot / InpLot + 1e-9);
   if(km < 1.0) km = 1.0;
   double k = MathFloor(AccountInfoDouble(ACCOUNT_BALANCE) / InpLotPerBalanceUSD + 1e-9);
   if(k < 1.0) k = 1.0;
   if(k > km) k = km;
   return k;
}

double BasketTgt() { return InpBasketTargetUSD * g_k; }

// EN YUKSEK LOT (surum 63): bos teminat x InpMarginUsePct % / (1 lot teminati x n emir), adima asagi yuvarlanir
double MarginLot(int n)
{
   if(n < 1) n = 1;
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), m1 = 0.0;
   if(ask <= 0.0 || !OrderCalcMargin(ORDER_TYPE_BUY, _Symbol, 1.0, ask, m1) || m1 <= 0.0) return InpLot;
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(step <= 0.0) step = 0.01;
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double lot = MathFloor(AccountInfoDouble(ACCOUNT_MARGIN_FREE) * InpMarginUsePct / 100.0 / m1 / n / step + 1e-9) * step;
   if(lot > InpMarginMaxLot) lot = MathFloor(InpMarginMaxLot / step + 1e-9) * step;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   if(lot < vmin) lot = vmin;
   return lot;
}

// Emir basi lot: EN YUKSEK modda sepet acilirken hesaplanan, degilse InpLot x g_k (surum 62)
double OrderLot()
{
   if(InpMaxLotByMargin && g_lotOrder > 0.0) return g_lotOrder;
   return InpLot * g_k;
}
double LockMin()   { return InpLockMinUSD * g_k; }
double CurTarget() { return g_rescue ? InpRescueTargetUSD * g_k : BasketTgt(); }

void SetRescue(bool on)
{
   g_rescue = on;
   GlobalVariableSet(GvName("RS"), on ? 1.0 : 0.0);
}

// son InpTrendGuardMin dk (kapanan mumlar) fiyat degisimi %
double TrendPct()
{
   double c1 = iClose(_Symbol, PERIOD_M1, 1), c0 = iClose(_Symbol, PERIOD_M1, 1 + InpTrendGuardMin);
   if(c1 <= 0.0 || c0 <= 0.0) return 0.0;
   return (c1 / c0 - 1.0) * 100.0;
}

// son InpTrendDirMin dk (kapanan mumlar) fiyat degisimi % (TREND YONU)
double DirPct()
{
   if(InpTrendDirMin <= 0) return 0.0;
   double c1 = iClose(_Symbol, PERIOD_M1, 1), c0 = iClose(_Symbol, PERIOD_M1, 1 + InpTrendDirMin);
   if(c1 <= 0.0 || c0 <= 0.0) return 0.0;
   return (c1 / c0 - 1.0) * 100.0;
}

// "2 saat" / "90 dk"
string DirName()
{
   if(InpTrendDirMin % 60 == 0) return IntegerToString(InpTrendDirMin / 60) + " saat";
   return IntegerToString(InpTrendDirMin) + " dk";
}

// bugun (g_dayKey'den beri) kapanan islemlerin kari; islem olunca / 2 sn'de bir yenilenir
void UpdateRealized()
{
   if(!g_histDirty && TimeCurrent() - g_realAt < 2) return;
   g_realAt = TimeCurrent(); g_histDirty = false;
   double r = 0.0, lk = 0.0; int n = 0, w = 0;
   datetime from = g_dayKey;
   if(g_lockStart > 0 && (from == 0 || g_lockStart < from)) from = g_lockStart;
   if(from > 0 && HistorySelect(from, TimeCurrent() + 60))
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
         datetime dt = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
         if(g_lockStart > 0 && dt >= g_lockStart) lk += p;                 // kar kilidi: takildigindan beri
         if(g_dayKey == 0 || dt < g_dayKey) continue;
         r += p;
         long entry = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY) { n++; if(p > 0.0) w++; }
      }
   }
   g_realToday = r; g_todayTrades = n; g_todayWins = w;
   g_lockPL = lk;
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
   int openN = OurCount(nb, ns, v, f);
   if(!InpCarryOpen && openN > 0 && TimeCurrent() - g_closeTry >= 5)
   {
      CloseAllOurs();
      Print("Gun sonu (", HM(DayEnd()), " sunucu): acik islemler kapatildi");
   }
   if(!g_done) { g_done = true; SaveDay(); }
   if(InpCarryOpen && openN > 0)                    // stopsuz: acik sepet +20 $ olana kadar tutulur, yeni sepet yok
      SetStatus("G{u}n sonu: a{c}{i}k sepet " + Money(f, true) + ", " + Money(CurTarget(), true) + " bekleniyor", CLR_ORANGE);
   else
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
   double spr = tk.ask - tk.bid;
   if(InpMaxSpreadUSD > 0.0 && spr > InpMaxSpreadUSD + 0.0000001)
   {                                                // SPREAD SINIRI (surum 62): pahali giris yok, spread dusunce girer
      SetStatus("Spread " + DoubleToString(spr, 2) + " $ > " + DoubleToString(InpMaxSpreadUSD, 2) + " $, bekleniyor", CLR_ORANGE);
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
   double lot = MathFloor(OrderLot() / step + 1e-9) * step;
   if(lot < vmin) lot = vmin;
   if(vmax > 0.0 && lot > vmax) lot = vmax;
   lot = NormalizeDouble(lot, LotDigits(step));

   double margin = 0.0;
   if(OrderCalcMargin(isBuy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, margin) &&
      margin > (InpMaxLotByMargin ? 0.98 : 0.9) * AccountInfoDouble(ACCOUNT_MARGIN_FREE))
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
   PRect("bg",  x, y, PNL_W, 582, CLR_BG, CLR_BORDER);
   PRect("hdr", x, y, PNL_W, 38, CLR_HEADER, CLR_HEADER);
   PText("title", x + 14, y + 10, TR("ALTIN KASA + DEVAM"), clrWhite, 10, "Segoe UI Semibold", ANCHOR_LEFT_UPPER);
   PText("ver", x + PNL_W - 14, y + 12, TR("S{u}r{u}m 63"), C'200,220,255', 8, "Segoe UI", ANCHOR_RIGHT_UPPER);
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
   string hl = "RSI / 60 dk trend";
   if(InpTrendDirMin > 0) hl = "RSI / " + DirName() + " trend";
   PRow("hold", x, y + 282, hl);

   PSection("s_sig", x, y + 310, "M{I}KRO S{I}NYAL");
   PRow("sig",  x, y + 334, "Y{o}n y{o}ntemi");
   PRow("last", x, y + 355, "Se{c}ilen y{o}n (son mum)");
   PRow("reg",  x, y + 376, "M1 y{o}n 5 / 15 / 30 / 60 dk");
   PRow("cost", x, y + 397, "Spread / limit");

   PSection("s_day", x, y + 425, "G{U}N");
   PRow("cnt",  x, y + 449, "Bug{u}n i{s}lem / sepet (hedefle)");
   PRow("hrs",  x, y + 470, "Saat: sunucu / TR");
   PRow("all",  x, y + 491, "Toplam K/Z (i{s}lem, kazan{c})");
   PRow("lock", x, y + 512, "Kasa / tur kar{i} (kilit)");

   int bw = (PNL_W - 28 - 8) / 2;
   PButton("btnPause", x + 14,          y + 542, bw, 26, "DURDUR", CLR_ORANGE, clrBlack);
   PButton("btnClose", x + 14 + bw + 8, y + 542, bw, 26, TR("HEPS{I}N{I} KAPAT"), CLR_RED, clrWhite);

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

   string st = g_riskOut ? TR("R{I}SK B{I}TT{I}, ") + DoubleToString(g_kasaBal > 0.0 ? g_kasaBal : AccountInfoDouble(ACCOUNT_BALANCE), 0) + TR(" $ korundu") +
                           (InpRestartNewDay ? TR(", yar{i}n devam") : (InpNewRiskMinUSD > 0.0 ? TR(", para yat=devam") : ""))
             : (g_lockHit ? TR("K{I}L{I}T: kasa ") + Money(g_base + g_lockSaved, true) + (InpAutoResume ? TR(", devam ") + HM(g_lockUntil) : "")
             : (g_userPaused ? TR("Durduruldu (yeni i{s}lem yok)") : TR(g_status)));
   color  sc = g_riskOut ? CLR_RED : (g_lockHit ? CLR_GREEN : (g_userPaused ? CLR_ORANGE : g_statusClr));
   PSetText("dot", ShortToString(0x25CF), sc);
   PSetText("status", st, sc);

   PSetText("bal_v", Money(bal, false), CLR_TEXT);
   PSetText("eq_v",  Money(eq, false), eq >= bal ? CLR_GREEN : CLR_RED);
   double pl = g_realToday + g_flt;
   PSetText("day_v", Money(pl, true), pl > 0 ? CLR_GREEN : (pl < 0 ? CLR_RED : CLR_TEXT));
   PSetText("lim_v", Money(InpDailyTarget, true) + " / " + (InpDailyLossUSD > 0.0 ? Money(-InpDailyLossUSD, true) : TR("YOK (stopsuz)")),
            InpDailyLossUSD > 0.0 ? CLR_TEXT : CLR_ORANGE);

   int nb, ns; double vol, flt;
   int open = OurCount(nb, ns, vol, flt);
   int capN = CurCap(open);
   PSetText("open_v", IntegerToString(open) + " / " + IntegerToString(capN) + TR("  (") + IntegerToString(nb) + TR(" al{i}{s}, ") + IntegerToString(ns) + TR(" sat{i}{s})"),
            open >= capN ? CLR_ORANGE : CLR_TEXT);
   string nextLot = "";
   if(open == 0 && InpMaxLotByMargin)
   {
      int nn = TargetCount();
      nextLot = TR(" | sonraki ") + IntegerToString(nn) + " x " + DoubleToString(MarginLot(nn), 2);
   }
   else if(open == 0 && InpLotPerBalanceUSD > 0.0)
      nextLot = TR(" | sonraki ") + DoubleToString(InpLot * LotMult(), 2);
   PSetText("vol_v", DoubleToString(vol, 2) + " lot" + nextLot, CLR_TEXT);
   PSetText("flt_v", (open > 0 ? Money(flt, true) : "-") + " / " + Money(CurTarget(), true) + (g_rescue ? TR(" kurtarma") : ""), flt > 0 ? CLR_GREEN : (flt < 0 ? CLR_RED : CLR_MUTED));
   {
      int tc = TargetCount();
      string hv = (g_rsiVal > 0.0 ? "RSI " + DoubleToString(g_rsiVal, 0) : (g_voteOk ? TR("AL ") + IntegerToString(g_voteUp) + TR(" / SAT ") + IntegerToString(g_voteDn) : "-"));
      if(InpRangeUSDPerTrade > 0.0) hv += " | " + DoubleToString(g_range, 1) + " $ = " + IntegerToString(tc) + TR(" i{s}lem");
      else if(InpTrendDirMin > 0)
      {
         string sg = (g_dirPct > 0.0) ? "+" : "";
         string sd = " yatay";
         if(g_dirPct > InpTrendDirPct) sd = " AL"; else if(g_dirPct < -InpTrendDirPct) sd = " SAT";
         hv += " | " + sg + DoubleToString(g_dirPct, 2) + "%" + sd;
      }
      else if(InpTrendGuardPct > 0.0) { string sg = (g_trendPct > 0.0) ? "+" : ""; hv += " | " + sg + DoubleToString(g_trendPct, 2) + "%"; }
      PSetText("hold_v", hv, (g_rsiVal > InpRsiHigh) ? CLR_RED : ((g_rsiVal > 0.0 && g_rsiVal < InpRsiLow) ? CLR_GREEN : CLR_TEXT));
   }

   PSetText("sig_v", TR(SignalName()), CLR_TEXT);
   if(g_sigAt > 0)
   {
      string d = (g_sig > 0) ? ShortToString(0x25B2) + TR(" AL") : (g_sig < 0 ? ShortToString(0x25BC) + TR(" SAT") : TR("yok"));
      PSetText("last_v", d + "  (" + HM(g_sigAt) + ")", g_sig > 0 ? CLR_GREEN : (g_sig < 0 ? CLR_RED : CLR_MUTED));
   }
   else PSetText("last_v", "-", CLR_MUTED);
   if(g_voteOk)
   {
      int ts = g_m5 + g_m15 + g_m30 + g_m60;
      PSetText("reg_v", Arrow(g_m5) + "  " + Arrow(g_m15) + "  " + Arrow(g_m30) + "  " + Arrow(g_m60),
               ts == 4 ? CLR_GREEN : (ts == -4 ? CLR_RED : CLR_YELLOW));
   }
   else PSetText("reg_v", TR("veri bekleniyor"), CLR_MUTED);
   double cost = CostPct(bid, ask);
   if(InpMaxSpreadUSD > 0.0)
   {
      bool okS = (ask - bid <= InpMaxSpreadUSD + 0.0000001) && (InpMaxCostPct <= 0.0 || cost <= InpMaxCostPct);
      PSetText("cost_v", DoubleToString(ask - bid, 2) + " $ / " + DoubleToString(InpMaxSpreadUSD, 2) + " $", okS ? CLR_GREEN : CLR_RED);
   }
   else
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

   double curTur = (g_lockHit || g_riskOut) ? g_lockSaved : (g_lockPL - g_base + flt);
   string kasaS  = Money(g_base + (g_lockHit ? g_lockSaved : 0.0), false);
   if(g_riskOut) PSetText("lock_v", kasaS + TR(" / risk bitti"), CLR_RED);
   else if(g_lockHit) PSetText("lock_v", kasaS + TR(" / kilitlendi"), CLR_GREEN);
   else if(InpLockMinUSD <= 0.0 || g_lockPeak < LockMin())
      PSetText("lock_v", kasaS + " / " + Money(curTur, true) + " (+" + DoubleToString(LockMin(), 0) + ")", CLR_MUTED);
   else PSetText("lock_v", kasaS + " / " + Money(curTur, true) + " (" + Money(g_lockPeak * InpLockPct / 100.0, true) + ")", CLR_GREEN);

   string bn = PNL + "btnPause";
   ObjectSetString(0, bn, OBJPROP_TEXT, g_userPaused ? TR("BA{S}LAT") : "DURDUR");
   ObjectSetInteger(0, bn, OBJPROP_BGCOLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
   ObjectSetInteger(0, bn, OBJPROP_BORDER_COLOR, g_userPaused ? CLR_GREEN : CLR_ORANGE);
   ChartRedraw(0);
}

void LockSave()
{
   GlobalVariableSet(GvName("LS"), (double)(long)g_lockStart);
   GlobalVariableSet(GvName("LP"), g_lockPeak);
   GlobalVariableSet(GvName("LH"), g_lockHit ? 1.0 : 0.0);
   GlobalVariableSet(GvName("LV"), g_lockSaved);
   GlobalVariableSet(GvName("LB"), g_base);
   GlobalVariableSet(GvName("LR"), g_riskR);
   GlobalVariableSet(GvName("LU"), (double)(long)g_lockUntil);
   GlobalVariableSet(GvName("LO"), g_riskOut ? 1.0 : 0.0);
   GlobalVariableSet(GvName("KB"), g_kasaBal);
   GlobalVariableSet(GvName("KD"), (double)(long)g_outDay);
   GlobalVariableSet(GvName("KT"), (double)(long)g_outTime);
}

double RiskFor(double bal) { return (InpRiskUSD <= 0.0 || InpRiskUSD > bal) ? bal : InpRiskUSD; }

void LockReset()
{                                                   // BASLAT (risk bitti ya da elle): sifirdan, kasa 0
   g_lockStart = TimeCurrent(); g_lockPeak = 0.0; g_lockSaved = 0.0; g_lockHit = false; g_lockPL = 0.0;
   g_base = 0.0; g_lockUntil = 0; g_riskOut = false; g_riskR = RiskFor(AccountInfoDouble(ACCOUNT_BALANCE));
   g_kasaBal = 0.0; g_outDay = 0; g_outTime = 0;
   g_histDirty = true;
   LockSave();
   Print("Kasa sifirlandi: bot kari ", TimeToString(g_lockStart), "'den sayilir, turda risk ", DoubleToString(g_riskR, 2), " $");
}

// risk bittikten sonra hesaba yatirilan para (hesap gecmisindeki BALANCE kayitlari; cekim eksi sayilir)
double DepositsSince(datetime from)
{
   double s = 0.0;
   if(from <= 0 || !HistorySelect(from, TimeCurrent() + 60)) return 0.0;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0) continue;
      if(HistoryDealGetInteger(d, DEAL_TYPE) != (long)DEAL_TYPE_BALANCE) continue;
      s += HistoryDealGetDouble(d, DEAL_PROFIT);
   }
   g_histDirty = true;                              // HistorySelect secimi degisti
   return s;
}

void FreshRound(double risk, string why)
{                                                   // risk bittikten sonra yeni tur: kar sayimi bastan, riske sadece 'risk' $ girer
   double kept = AccountInfoDouble(ACCOUNT_BALANCE) - risk;
   LockReset();
   g_riskR = risk; g_userPaused = false; g_fillDir = 0;
   LockSave();
   SetStatus("Yeni tur: risk " + Money(risk, false) + ", " + Money(kept, false) + " korunur", CLR_GREEN);
   Print("YENI TUR (", why, "): turda risk ", DoubleToString(risk, 2), " $, korunan bakiye ", DoubleToString(kept, 2), " $");
}

void NewRound()
{                                                   // kilitten sonra yeni tur: kasa = simdiye kadar kilitlenen kar
   g_base = g_lockPL; g_lockPeak = 0.0; g_lockHit = false; g_lockUntil = 0; g_userPaused = false;
   LockSave();
   Print("KENDI DEVAM: yeni tur, kasa ", DoubleToString(g_base, 2), " $ (riske girmez), turda risk ", DoubleToString(g_riskR, 2), " $");
}

// KAR KILIDI + KASA. true = yeni islem yok (kilit beklemesi ya da risk bitti)
bool LockCheck()
{
   if(g_lockStart == 0 || (InpLockMinUSD <= 0.0 && InpRiskUSD <= 0.0)) return false;
   int nb, ns; double v, f;
   int open = OurCount(nb, ns, v, f);
   if(g_riskOut || g_lockHit)
   {
      if(open > 0 && TimeCurrent() - g_closeTry >= 3) CloseAllOurs();   // kapanmayan kaldiysa tekrar
      if(g_riskOut && open == 0)
      {                                             // RISK BITTI: kasa korunur; para yatirilirsa (ya da istenirse ertesi gun) yeni tur
         double bal = AccountInfoDouble(ACCOUNT_BALANCE);
         if(g_kasaBal <= 0.0)
         {
            g_kasaBal = bal; g_outDay = DayKeyNow(); g_outTime = TimeCurrent(); LockSave();
            Print("KASA: ", DoubleToString(bal, 2), " $ korunuyor. ", (InpNewRiskMinUSD > 0.0 ? "Hesaba en az " + DoubleToString(InpNewRiskMinUSD, 0) +
                  " $ yatirilinca yeni tur kendi baslar. " : ""), (InpRestartNewDay ? "Ertesi gun kasadan yeni tur." : ""));
         }
         if(InpNewRiskMinUSD > 0.0 && TimeCurrent() - g_depAt >= 2)
         {
            g_depAt = TimeCurrent();
            double dep = DepositsSince(g_outTime);
            if(dep >= InpNewRiskMinUSD)
            {
               FreshRound(MathMin(dep, RiskFor(bal)), "para yatirildi " + DoubleToString(dep, 2) + " $");
               return false;
            }
         }
         if(InpRestartNewDay && DayKeyNow() > g_outDay)
         {
            FreshRound(RiskFor(bal), "yeni gun, kasadan");
            return false;
         }
      }
      if(!g_riskOut && InpAutoResume && open == 0 && TimeCurrent() >= g_lockUntil)
      {
         UpdateRealized();
         NewRound();
         return false;
      }
      g_userPaused = true;
      return true;
   }
   UpdateRealized();
   double cyc = g_lockPL - g_base;                  // bu turun kapanan kari
   if(cyc > g_lockPeak) { g_lockPeak = cyc; GlobalVariableSet(GvName("LP"), g_lockPeak); }
   double now = g_lockPL + f;                       // botun kari (kapanan + acik)
   if(g_riskR > 0.0 && now <= g_base - g_riskR)
   {                                                // turdaki risk parasi bitti: kasa korunur, bot durur
      if(open > 0) CloseAllOurs();
      g_riskOut = true; g_userPaused = true; g_fillDir = 0;
      LockSave();
      Print("RISK PARASI BITTI: tur ", DoubleToString(now - g_base, 2), " $, kasa ", DoubleToString(g_base, 2), " $ korundu. ", open,
            " islem kapatildi, bot durdu. Hesaba para yatirilinca kendi devam; BASLAT = sifirdan.");
      return true;
   }
   if(InpLockMinUSD <= 0.0 || g_lockPeak < LockMin()) return false;
   double fl = g_lockPeak * InpLockPct / 100.0;
   if(now - g_base > fl) return false;
   if(open > 0) CloseAllOurs();
   g_lockHit = true; g_userPaused = true; g_lockSaved = now - g_base; g_fillDir = 0;
   g_lockUntil = TimeCurrent() + (datetime)(60 * (InpLockResumeMin < 0 ? 0 : InpLockResumeMin));
   LockSave();
   Print("KAR KILIDI: tur kari ", DoubleToString(now - g_base, 2), " $ (en yuksek ", DoubleToString(g_lockPeak, 2), " $, kilit %",
         DoubleToString(InpLockPct, 0), " = ", DoubleToString(fl, 2), " $) kasaya. ", open, " islem kapatildi. ",
         (InpAutoResume ? "Bot " + TimeToString(g_lockUntil, TIME_MINUTES) + " sunucu saatinde kendi devam eder." : "Bot durdu; BASLAT = yeni tur."));
   return true;
}

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id != CHARTEVENT_OBJECT_CLICK) return;
   if(sparam == PNL + "btnPause")
   {
      g_userPaused = !g_userPaused;
      if(!g_userPaused && g_riskOut) LockReset();                   // risk bitti: BASLAT = sifirdan
      else if(!g_userPaused && g_lockHit) { UpdateRealized(); NewRound(); }   // kilit beklemesi: BASLAT = hemen yeni tur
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
   if(InpLot <= 0.0 || InpMarginUsePct <= 0.0 || InpMarginUsePct > 100.0 || InpMarginMaxLot <= 0.0 || InpLotPerBalanceUSD < 0.0 || InpMaxLot < InpLot || InpMaxOpen < 1 || InpNewRiskMinUSD < 0.0 || InpTrendGuardMin < 1 || InpTrendGuardPct < 0.0 || InpTrendDirMin < 0 || InpTrendDirPct < 0.0 || InpMaxSpreadUSD < 0.0 || InpRescueAtUSD < 0.0 ||
      (InpRescueAtUSD > 0.0 && (InpRescueTargetUSD <= -InpRescueAtUSD || InpRescueTargetUSD >= InpBasketTargetUSD)) || InpMaxWaitMin < 0 || InpMinOrders < 1 || InpRangeUSDPerTrade < 0.0 || InpRangeBars < 2 || InpMaxOpen > 100 || InpBalancePerTrade < 0.0 || InpBasketTargetUSD <= 0.0 || InpBasketStopUSD < 0.0 || InpTradeTargetUSD < 0.0 || InpTradeStopUSD < 0.0 ||
      InpDailyTarget <= 0.0 || InpDailyLossUSD < 0.0 || InpMaxTrades < 1 ||
      InpDayStartHour < 0 || InpDayStartHour > 23 || InpDayEndHour < -1 || InpDayEndHour > 23 || InpDayEndMin < 0 || InpDayEndMin > 59 ||
      (InpDayEndHour >= 0 && InpDayEndHour * 60 + InpDayEndMin <= InpDayStartHour * 60) ||
      InpEmaFast < 2 || InpEmaSlow <= InpEmaFast || InpEmaTrend < 2 || InpEmaLong <= InpEmaSlow || InpSuperATR < 2 || InpSuperMult <= 0.0 ||
      InpVoteMin < 1 || InpVoteMin > 8 || InpMaxHoldMin < 0 || InpLockMinUSD < 0.0 || InpLockPct <= 0.0 || InpLockPct >= 100.0 || InpRiskUSD < 0.0 || InpLockResumeMin < 0 ||
      InpRsiPeriod < 2 || InpRsiLow <= 0.0 || InpRsiHigh >= 100.0 || InpRsiLow >= InpRsiHigh || InpJumpMin < 1 || InpJumpUSD <= 0.0 ||
      InpBandPeriod < 3 || InpBandDev <= 0.0 || InpAvgPeriod < 2 || InpAvgDistUSD <= 0.0 || InpFirstTrades < 1 || InpAddStepUSD <= 0.0)
   {
      Print("BTC_63_Altin_En_Yuksek_Lot: gecersiz girdi.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(MQLInfoInteger(MQL_TESTER) == 0 && AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
   {
      Print("BTC_63_Altin_En_Yuksek_Lot: hesap HEDGE degil; ayni anda 10 ayri islem acilamaz. Hedge hesapta calistirin.");
      return INIT_FAILED;
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints((ulong)InpSlippagePoints);
   trade.SetAsyncMode(false);
   SetupFilling();
   g_fastEma = iMA(_Symbol, PERIOD_M1, InpEmaFast, 0, MODE_EMA, PRICE_CLOSE);
   g_slowEma = iMA(_Symbol, PERIOD_M1, InpEmaSlow, 0, MODE_EMA, PRICE_CLOSE);
   g_e100    = iMA(_Symbol, PERIOD_M1, InpEmaTrend, 0, MODE_EMA, PRICE_CLOSE);
   g_e200    = iMA(_Symbol, PERIOD_M1, InpEmaLong, 0, MODE_EMA, PRICE_CLOSE);
   g_rsi     = iRSI(_Symbol, PERIOD_M1, InpRsiPeriod, PRICE_CLOSE);
   g_sma     = iMA(_Symbol, PERIOD_M1, InpAvgPeriod, 0, MODE_SMA, PRICE_CLOSE);
   if(g_fastEma == INVALID_HANDLE || g_slowEma == INVALID_HANDLE || g_e100 == INVALID_HANDLE || g_e200 == INVALID_HANDLE ||
      g_rsi == INVALID_HANDLE || g_sma == INVALID_HANDLE)
   {
      Print("BTC_63_Altin_En_Yuksek_Lot: gosterge olusturulamadi, hata ", GetLastError());
      return INIT_FAILED;
   }
   if(GlobalVariableCheck(GvName("LS")) && GlobalVariableGet(GvName("LS")) > 0.0)
   {                                                // kar kilidi durumu (yeniden baslatma / MT5 kapanip acilma)
      g_lockStart = (datetime)(long)GlobalVariableGet(GvName("LS"));
      g_lockPeak  = GlobalVariableCheck(GvName("LP")) ? GlobalVariableGet(GvName("LP")) : 0.0;
      g_lockHit   = GlobalVariableCheck(GvName("LH")) && GlobalVariableGet(GvName("LH")) > 0.5;
      g_lockSaved = GlobalVariableCheck(GvName("LV")) ? GlobalVariableGet(GvName("LV")) : 0.0;
      g_base      = GlobalVariableCheck(GvName("LB")) ? GlobalVariableGet(GvName("LB")) : 0.0;
      g_riskR     = GlobalVariableCheck(GvName("LR")) ? GlobalVariableGet(GvName("LR")) : RiskFor(AccountInfoDouble(ACCOUNT_BALANCE));
      g_lockUntil = GlobalVariableCheck(GvName("LU")) ? (datetime)(long)GlobalVariableGet(GvName("LU")) : 0;
      g_riskOut   = GlobalVariableCheck(GvName("LO")) && GlobalVariableGet(GvName("LO")) > 0.5;
      g_kasaBal   = GlobalVariableCheck(GvName("KB")) ? GlobalVariableGet(GvName("KB")) : 0.0;
      g_rescue    = GlobalVariableCheck(GvName("RS")) && GlobalVariableGet(GvName("RS")) > 0.5;
      g_k         = GlobalVariableCheck(GvName("KK")) ? GlobalVariableGet(GvName("KK")) : 1.0;
      if(g_k < 1.0) g_k = 1.0;
      g_lotOrder  = GlobalVariableCheck(GvName("LM")) ? GlobalVariableGet(GvName("LM")) : 0.0;
      g_outDay    = GlobalVariableCheck(GvName("KD")) ? (datetime)(long)GlobalVariableGet(GvName("KD")) : 0;
      g_outTime   = GlobalVariableCheck(GvName("KT")) ? (datetime)(long)GlobalVariableGet(GvName("KT")) : 0;
      if(g_lockHit || g_riskOut) g_userPaused = true;
   }
   else
   {
      g_lockStart = TimeCurrent();
      g_riskR = RiskFor(AccountInfoDouble(ACCOUNT_BALANCE));
      LockSave();
   }
   g_histDirty = true; UpdateRealized();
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
   Print("BTC_63_Altin_En_Yuksek_Lot basladi: ", _Symbol, " ", DoubleToString(InpLot, 2), " lot, ayni anda en fazla ", InpMaxOpen, " (piyasaya gore simdi ", TargetCount(), ": son ", InpRangeBars, " dk aralik ", DoubleToString(g_range, 1), " $, ", DoubleToString(InpRangeUSDPerTrade, 0), " / aralik)",
         " islem, sepet +", DoubleToString(InpBasketTargetUSD, 0), " $ / sepet stop ", DoubleToString(InpBasketStopUSD, 0), " $, acilis ", (InpOpenMode == ACILIS_HEPSI ? "hepsi birden" : (InpOpenMode == ACILIS_TERSE_EKLE ? IntegerToString(InpFirstTrades) + " islem + her " + DoubleToString(InpAddStepUSD, 1) + " $ terste 1 ekle" : "her dakika 1")),
         ", gun +", DoubleToString(InpDailyTarget, 0), " / -", DoubleToString(InpDailyLossUSD, 0), " $, yon: ", TR(SignalName()),
         ", gun ", InpDayStartHour, ":00-", InpDayEndHour, ":", IntegerToString(InpDayEndMin, 2, '0'), " (sunucu), kaldirac 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   if(InpMaxLotByMargin)
      Print("EN YUKSEK LOT: bos teminatin %", DoubleToString(InpMarginUsePct, 0), "'i emirlere bolunur (simdi ", TargetCount(), " x ",
            DoubleToString(MarginLot(TargetCount()), 2), " lot, bos teminat ", DoubleToString(AccountInfoDouble(ACCOUNT_MARGIN_FREE), 2),
            " $); sepet +", DoubleToString(InpBasketTargetUSD, 0), " $, tur riski ", DoubleToString(InpRiskUSD, 0), " $ degismez");
   if(InpMaxSpreadUSD > 0.0)
      Print("SPREAD SINIRI: alis-satis farki ", DoubleToString(InpMaxSpreadUSD, 2), " $ ustundeyse yeni emir yok (simdi ",
            DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID), 2), " $)");
   if(InpTrendDirMin > 0)
      Print("TREND YONU: son ", DirName(), " fiyat %", DoubleToString(InpTrendDirPct, 2), " ustu yukari = sadece AL (RSI ", DoubleToString(InpRsiLow, 0),
            " alti), asagi = sadece SAT (RSI ", DoubleToString(InpRsiHigh, 0), " ustu), arada sepet yok");
   if(InpLockMinUSD > 0.0)
      Print("Kar kilidi: bot kari +", DoubleToString(InpLockMinUSD, 0), " $ olduktan sonra en yuksek karin %", DoubleToString(InpLockPct, 0),
            "'sine inerse hepsi kapanir, bot durur. Sayim ", TimeToString(g_lockStart), "; en yuksek ", DoubleToString(g_lockPeak, 2), " $",
            (g_lockHit ? ", KILIT BEKLEMESI" : ""), "; kasa ", DoubleToString(g_base, 2), " $, turda risk ", DoubleToString(g_riskR, 2), " $",
            (InpAutoResume ? ", kilitten " + IntegerToString(InpLockResumeMin) + " dk sonra kendi devam" : ", kilitte durur"), (g_riskOut ? ", RISK BITTI (BASLAT = sifirdan)" : ""));
   if(InpTradeStopUSD <= 0.0 && InpDailyLossUSD <= 0.0 && InpBasketStopUSD <= 0.0)
      Print("UYARI: stop yok. ", TargetCount(), " x ", DoubleToString(InpLot, 2), " lot; fiyat ters giderse sepet +", DoubleToString(InpBasketTargetUSD, 0),
            " $ olana kadar tutulur, hesap sifirlanabilir.");
   EventSetTimer(1);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(g_h1Ema != INVALID_HANDLE)   IndicatorRelease(g_h1Ema);
   if(g_fastEma != INVALID_HANDLE) IndicatorRelease(g_fastEma);
   if(g_slowEma != INVALID_HANDLE) IndicatorRelease(g_slowEma);
   if(g_e100 != INVALID_HANDLE)    IndicatorRelease(g_e100);
   if(g_e200 != INVALID_HANDLE)    IndicatorRelease(g_e200);
   if(g_rsi != INVALID_HANDLE)     IndicatorRelease(g_rsi);
   if(g_sma != INVALID_HANDLE)     IndicatorRelease(g_sma);
   if(reason == REASON_REMOVE || reason == REASON_CHARTCLOSE)
   {                                                // bot kaldirildi: kar kilidi bir sonraki takista sifirdan
      GlobalVariableDel(GvName("LS")); GlobalVariableDel(GvName("LP"));
      GlobalVariableDel(GvName("LH")); GlobalVariableDel(GvName("LV"));
      GlobalVariableDel(GvName("LB")); GlobalVariableDel(GvName("LR"));
      GlobalVariableDel(GvName("LU")); GlobalVariableDel(GvName("LO"));
   }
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
   if(LockCheck()) { UpdatePanel(); return; }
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

bool BasketCheck()
{                                                   // SEPET: toplam kar +20 $ -> hepsi kapanir (gun bitmis / gece olsa da)
   int nb0, ns0; double v0, f0;
   int open = OurCount(nb0, ns0, v0, f0);
   if(open == 0 && g_rescue) SetRescue(false);
   if(open > 0 && !g_rescue && InpRescueAtUSD > 0.0 && f0 <= -InpRescueAtUSD * g_k)
   {                                                // KURTARMA: sepet -150 $ gordu -> hedef -50 $ (fiyat biraz donunce cik)
      SetRescue(true);
      Print("KURTARMA: sepet ", DoubleToString(f0, 2), " $, hedef ", DoubleToString(BasketTgt(), 0), " $ yerine ",
            DoubleToString(InpRescueTargetUSD * g_k, 0), " $ oldu");
   }
   double tgt = CurTarget();
   if(open > 0 && (f0 >= tgt || (InpBasketStopUSD > 0.0 && f0 <= -InpBasketStopUSD)))
   {                                                // SEPET: toplam kar hedefte (ya da sepet stopunda) -> hepsi kapanir
      bool win = (f0 >= BasketTgt());
      bool resc = (!win && g_rescue && f0 >= tgt);
      CloseAllOurs();
      g_baskets++; if(win) g_basketWins++;
      g_fillDir = 0;
      g_histDirty = true;
      Print(win ? "SEPET HEDEF: " : (resc ? "KURTARMA KAPANIS: " : "SEPET STOP: "), open, " islem, toplam ", DoubleToString(f0, 2), " $ -> hepsi kapatildi");
      SetStatus((win ? "Sepet kapand{i} " : (resc ? "Kurtar{i}ld{i} " : "Sepet stop ")) + Money(f0, true) + " (" + IntegerToString(open) + " i{s}lem)",
                win ? CLR_GREEN : (resc ? CLR_ORANGE : CLR_RED));
      open = OurCount(nb0, ns0, v0, f0);
      if(open > 0) return true;                     // kapanmayan kaldiysa sonraki tikte tekrar
      SetRescue(false);
   }
   return false;
}

// KADEMELI GIRIS: fiyat sepetin en kotu girisinden InpAddStepUSD $ ters gidince 1 islem ekler (testteki gibi;
// gun sonundan sonra tasinan sepete de). true = bu tikte islem eklendi.
bool AddCheck()
{
   g_nextAdd = 0.0;
   if(InpOpenMode != ACILIS_TERSE_EKLE) return false;
   int nBuy = 0, nSell = 0;
   double worstBuy = 0.0, worstSell = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !PositionSelectByTicket(t) || !IsOurs()) continue;
      double op = PositionGetDouble(POSITION_PRICE_OPEN);
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) { if(nBuy == 0 || op < worstBuy) worstBuy = op; nBuy++; }
      else { if(nSell == 0 || op > worstSell) worstSell = op; nSell++; }
   }
   int open = nBuy + nSell;
   if(open == 0 || (nBuy > 0 && nSell > 0)) return false;
   int cap = CurCap(open);
   if(open >= cap) return false;
   int dir = (nBuy > 0) ? 1 : -1;
   double lvl = (dir > 0) ? worstBuy - InpAddStepUSD : worstSell + InpAddStepUSD;
   g_nextAdd = lvl;
   if(g_userPaused || g_lockHit || g_riskOut || g_doneWhy != "") return false;
   if(TimeCurrent() < g_errorUntil || !TradingAllowed()) return false;
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0.0 || TimeCurrent() - tk.time > 120) return false;
   if(dir > 0 ? (tk.ask > lvl) : (tk.bid < lvl)) return false;
   if(!OpenOne(dir)) return false;
   g_dayTrades++; g_histDirty = true; SaveDay();
   g_nextAdd = (dir > 0) ? MathMin(lvl, tk.ask) - InpAddStepUSD : MathMax(lvl, tk.bid) + InpAddStepUSD;
   SetStatus("Kademe: " + IntegerToString(open + 1) + "/" + IntegerToString(cap) + (dir > 0 ? " ALI{S}" : " SATI{S}") + " eklendi, hedef " +
             Money(BasketTgt(), true), dir > 0 ? CLR_GREEN : CLR_RED);
   Print("KADEME EKLENDI: ", open + 1, "/", cap, " ", (dir > 0 ? "BUY" : "SELL"), " fiyat ", DoubleToString(dir > 0 ? tk.ask : tk.bid, _Digits),
         " (en kotu giris ", DoubleToString(dir > 0 ? worstBuy : worstSell, _Digits), ")");
   return true;
}

void OnTick()
{
   if(BasketCheck()) return;
   if(LockCheck()) return;
   int open;
   bool stopNew = Guard(open);
   if(open > 0) g_waitFrom = 0;
   else if(g_waitFrom == 0) g_waitFrom = TimeCurrent();   // sepet kapandi / bot eklendi: bekleme sayaci baslar
   if(AddCheck()) return;
   if(stopNew) return;
   CloseExpired();                                  // 10 dk dolanlar once kapanir, yer acilir
   int nb0, ns0; double v0, f0;
   open = OurCount(nb0, ns0, v0, f0);

   if(InpOpenMode == ACILIS_HEPSI && open > 0 && open < CurCap(open) && g_fillDir != 0 && TimeCurrent() <= g_fillUntil &&
      !g_userPaused && TimeCurrent() >= g_errorUntil && g_dayTrades < InpMaxTrades && TradingAllowed())
   {                                                // emirlerden biri reddedildiyse sepeti ayni yonde tamamla
      int made = 0;
      int capF = CurCap(open);
      for(int i = open; i < capF && g_dayTrades + made < InpMaxTrades; i++) { if(!OpenOne(g_fillDir)) break; made++; }
      if(made > 0)
      {
         g_dayTrades += made; g_histDirty = true; SaveDay();
         open = OurCount(nb0, ns0, v0, f0);
         SetStatus("Sepet tamamland{i} (" + IntegerToString(open) + "/" + IntegerToString(capF) + ")", CLR_GREEN);
      }
   }

   datetime bar = iTime(_Symbol, PERIOD_M1, 0);
   if(bar != 0 && bar != g_lastBar)
   {                                                // yeni 1 dk mum: kapanan mumun mikro sinyali, bu mumda en fazla 1 giris
      g_lastBar  = bar;
      g_sig      = MikroSignal();
      g_forced   = false;
      datetime wf = WaitFrom();
      if(g_sig == 0 && InpMaxWaitMin > 0 && open == 0 && g_rsiVal > 0.0 && wf > 0 && TimeCurrent() - wf >= (datetime)(InpMaxWaitMin * 60))
      {                                             // EN GEC 15 DK: RSI tarafina gore (50 ustu SAT, alti AL)
         g_sig = (g_rsiVal >= 50.0) ? -1 : 1;
         g_forced = true;
      }
      g_trendPct = TrendPct();
      g_blocked  = 0;
      if(InpTrendGuardPct > 0.0 && g_sig != 0)
      {                                             // TREND KORUMA: yukselen piyasada SAT, dusen piyasada AL yok
         if(g_sig < 0 && g_trendPct > InpTrendGuardPct)  { g_blocked = -1; g_sig = 0; g_forced = false; }
         if(g_sig > 0 && g_trendPct < -InpTrendGuardPct) { g_blocked = 1;  g_sig = 0; g_forced = false; }
      }
      g_dirPct = DirPct();
      if(InpTrendDirMin > 0 && g_sig != 0)
      {                                             // TREND YONU (surum 61): sadece trend yonundeki geri donus, yatayda yok
         if(g_sig > 0 && g_dirPct <= InpTrendDirPct)       { g_blocked = 2;  g_sig = 0; g_forced = false; }
         else if(g_sig < 0 && g_dirPct >= -InpTrendDirPct) { g_blocked = -2; g_sig = 0; g_forced = false; }
      }
      g_sigAt    = bar;
      g_barReady = true;
   }
   if(g_userPaused) return;
   if(!g_barReady)
   {
      if(open > 0) SetStatus(IntegerToString(open) + "/" + IntegerToString(CurCap(open)) + " a{c}{i}k, sonraki mum " + HM(g_lastBar + (datetime)60), CLR_GREEN);
      return;
   }
   if(g_sig == 0)
   {
      g_barReady = false;
      datetime wf2 = WaitFrom();
      if(g_blocked != 0 && open == 0)
      {
         string side = (g_blocked < 0) ? "SAT yok" : "AL yok";
         if(g_blocked == 2 || g_blocked == -2)
         {                                          // TREND YONU engelledi
            string tw = "yatay";
            if(g_dirPct > InpTrendDirPct) tw = "yukar{i}"; else if(g_dirPct < -InpTrendDirPct) tw = "a{s}a{g}{i}";
            SetStatus("RSI " + DoubleToString(g_rsiVal, 0) + " ama " + DirName() + " " + tw + ": " + side, CLR_ORANGE);
         }
         else
         {
            string sg = (g_trendPct > 0.0) ? "+" : "";
            SetStatus("RSI " + DoubleToString(g_rsiVal, 0) + ", trend " + sg + DoubleToString(g_trendPct, 2) + "%: " + side, CLR_ORANGE);
         }
      }
      else if(InpSignal == YON_RSI_GERI && g_rsiVal > 0.0 && InpMaxWaitMin > 0 && open == 0 && wf2 > 0)
         SetStatus("RSI " + DoubleToString(g_rsiVal, 0) + " | " + DoubleToString(InpRsiHigh, 0) + "/" + DoubleToString(InpRsiLow, 0) +
                   " bekler, en ge{c} TR " + TrHM(wf2 + (datetime)(InpMaxWaitMin * 60)) + "'ta girer", CLR_YELLOW);
      else if(InpSignal == YON_RSI_GERI && g_rsiVal > 0.0 && InpTrendDirMin > 0)
      {                                             // TREND YONU: hangi tarafi bekledigini yaz
         string w = " yatay: sepet yok, bekler";
         if(g_dirPct > InpTrendDirPct)       w = " yukar{i}: RSI " + DoubleToString(InpRsiLow, 0) + " alt{i} AL bekler";
         else if(g_dirPct < -InpTrendDirPct) w = " a{s}a{g}{i}: RSI " + DoubleToString(InpRsiHigh, 0) + " {u}st{u} SAT bekler";
         SetStatus(DirName() + w, CLR_YELLOW);
      }
      else if(InpSignal == YON_RSI_GERI && g_rsiVal > 0.0)
         SetStatus("RSI " + DoubleToString(g_rsiVal, 0) + " | " + DoubleToString(InpRsiHigh, 0) + " {u}st{u} SAT, " + DoubleToString(InpRsiLow, 0) +
                   " alt{i} AL bekler", CLR_YELLOW);
      else SetStatus("Sinyal yok, sonraki mum " + HM(g_lastBar + (datetime)60), CLR_YELLOW);
      return;
   }
   if(InpOpenMode != ACILIS_KADEMELI && open > 0)
   {                                                // hepsi birden / kademeli: sepet kapanmadan yeni sepet yok
      g_barReady = false;
      if(InpOpenMode == ACILIS_TERSE_EKLE && g_nextAdd > 0.0)
         SetStatus("Sepet " + IntegerToString(open) + "/" + IntegerToString(CurCap(open)) + ", hedef " + Money(BasketTgt(), true) +
                   ", ekleme " + DoubleToString(g_nextAdd, _Digits), CLR_GREEN);
      else
         SetStatus("Sepet a{c}{i}k (" + IntegerToString(open) + " i{s}lem), " + (g_rescue ? "kurtarma " : "hedef ") + Money(CurTarget(), true),
                   g_rescue ? CLR_ORANGE : CLR_GREEN);
      return;
   }
   if(open >= CurCap(open))
   {                                                // testteki gibi: mum basinda yer yoksa bu mum giris yok
      g_barReady = false;
      SetStatus(IntegerToString(open) + "/" + IntegerToString(CurCap(open)) + " dolu, yer bekleniyor", CLR_ORANGE);
      return;
   }
   if(g_dayTrades >= InpMaxTrades) return;
   if(TimeCurrent() < g_errorUntil || !TradingAllowed()) return;
   MqlTick lt;
   if(SymbolInfoTick(_Symbol, lt) && TimeCurrent() - lt.time > 120)
   { SetStatus("Piyasa kapal{i} (son fiyat " + HM(lt.time) + ")", CLR_MUTED); return; }   // hafta sonu / gunluk ara
   if(InpOpenMode == ACILIS_HEPSI || InpOpenMode == ACILIS_TERSE_EKLE)
   {
      int made = 0;
      g_k = InpMaxLotByMargin ? 1.0 : LotMult();    // EN YUKSEK LOT modunda hedef / kurtarma / kilit / risk sabit; LOT BAKIYEYE GORE: her 200 $ = 0.03 (en fazla 0.15); hedef / kurtarma / kilit / risk de k kati
      GlobalVariableSet(GvName("KK"), g_k);
      if(InpRiskUSD > 0.0 && InpLotPerBalanceUSD > 0.0)
      {
         g_riskR = MathMin(InpRiskUSD * g_k, AccountInfoDouble(ACCOUNT_BALANCE));
         LockSave();
      }
      int want = TargetCount();                     // riskli paraya gore: 200 $ = 2, 800 $+ = 8
      g_lotOrder = InpMaxLotByMargin ? MarginLot(want) : 0.0;   // EN YUKSEK LOT: bos teminat / emir sayisi
      GlobalVariableSet(GvName("LM"), g_lotOrder);
      g_basketN = want;
      if(InpOpenMode == ACILIS_TERSE_EKLE && InpFirstTrades < want) want = InpFirstTrades;   // kademeli: once az, ters gidince ekle
      for(int i = 0; i < want && g_dayTrades + made < InpMaxTrades; i++) { if(!OpenOne(g_sig)) break; made++; }
      if(made > 0)
      {                                             // ayni tikte hepsi; eksik kalirsa 60 sn icinde tamamlanir
         g_barReady = false; g_dayTrades += made; g_histDirty = true; SaveDay();
         string side = (g_sig > 0) ? "ALI{S}" : "SATI{S}";
         if(InpOpenMode == ACILIS_HEPSI)
         {
            g_fillDir = g_sig; g_fillUntil = TimeCurrent() + 60;
            SetStatus(IntegerToString(made) + "/" + IntegerToString(want) + " " + side + " a{c}{i}ld{i} (RSI " + DoubleToString(g_rsiVal, 0) +
                      (g_forced ? ", " + IntegerToString(InpMaxWaitMin) + " dk doldu" : "") + "), " + DoubleToString(OrderLot(), 2) + " lot, hedef " + Money(BasketTgt(), true),
                      g_sig > 0 ? CLR_GREEN : CLR_RED);
         }
         else
            SetStatus(IntegerToString(made) + "/" + IntegerToString(g_basketN) + " " + side + " a{c}{i}ld{i}" +
                      (g_basketN > made ? ", ters " + DoubleToString(InpAddStepUSD, 0) + " $'da ekler" : ", hedef " + Money(BasketTgt(), true)),
                      g_sig > 0 ? CLR_GREEN : CLR_RED);
         Print("SEPET ACILDI: ", made, "/", g_basketN, " x ", DoubleToString(OrderLot(), 2), " lot ", (g_sig > 0 ? "BUY" : "SELL"), ", RSI ", DoubleToString(g_rsiVal, 1),
               (g_forced ? " (en gec " + IntegerToString(InpMaxWaitMin) + " dk kurali)" : " (RSI asiri uc)"), ", son ", InpRangeBars, " dk aralik ", DoubleToString(g_range, 2), " $",
               (InpOpenMode == ACILIS_TERSE_EKLE ? ", kademeli her " + DoubleToString(InpAddStepUSD, 1) + " $" : ""));
      }
      return;
   }
   if(OpenOne(g_sig))
   {
      g_barReady = false; g_dayTrades++; g_histDirty = true; SaveDay();
      string side = (g_sig > 0) ? "ALI{S}" : "SATI{S}";
      SetStatus(side + " a{c}{i}ld{i} (" + IntegerToString(open + 1) + "/" + IntegerToString(CurCap(open)) + ")", g_sig > 0 ? CLR_GREEN : CLR_RED);
   }
}
