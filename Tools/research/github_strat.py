"""GitHub'daki acik kaynak stratejilerin BTC verimizde durust testi.
Kaynak: github.com/freqtrade/freqtrade-strategies (GPL-3.0) -> user_data/strategies/...
Her strateji orijinal kosullari, ROI tablosu, zarar durdur (stoploss) ve cikis sinyaliyle ayni yazildi (TA-Lib ile).
Freqtrade mantigi: sinyal mum kapanisinda, giris bir sonraki mumun acilisinda; ayni anda tek pozisyon;
stoploss ve ROI mum ici (once stop), cikis sinyali sonraki acilista.
Ek: 'ayna' surum = ayni kurallar ters cevrilmis fiyatta (K/fiyat) hesaplanip SHORT olarak da islem (orijinal sadece long).
Maliyet: spread 0.000136 (Exness BTCUSDTm) ve stres 0.0003, swap %0.03/gun. Sonuc: 0.01 lot (47.000 $ fiyatla) $.
Veri: Binance BTCUSDT 1m (hacimli) 2022-01 .. 2026-12-10. Ortam degiskeni BTC1MV ile dosya yolu."""
import os, sys
import numpy as np, pandas as pd, talib as ta
from numba import njit

PX = 47000.0; LOT = 0.01; SWAPD = 0.0003
F = os.environ.get('BTC1MV', '/tmp/claude-0/s/906187380471/scratchpad/btc1m_v.pkl')

def load():
    d = pd.read_pickle(F)
    return d

def rs(d, mins):
    if mins == 1: return d
    r = d.resample(f'{mins}min', label='left', closed='left').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last', 'v': 'sum'})
    return r.dropna()

def inv(d):
    K = 1e9
    return pd.DataFrame({'o': K / d.o, 'h': K / d.l, 'l': K / d.h, 'c': K / d.c, 'v': d.v}, index=d.index)

# ---- qtpylib karsiliklari ----
def bb(s, w, k):
    m = s.rolling(w, min_periods=1).mean(); sd = s.rolling(w, min_periods=1).std()
    return m - k * sd, m, m + k * sd
def tp(d): return (d.h + d.l + d.c) / 3
def xa(a, b):
    a = pd.Series(np.asarray(a, float)); b = pd.Series(np.asarray(b, float)) if np.ndim(b) else pd.Series(np.full(len(a), b))
    return ((a > b) & (a.shift(1) <= b.shift(1))).values
def xb(a, b):
    a = pd.Series(np.asarray(a, float)); b = pd.Series(np.asarray(b, float)) if np.ndim(b) else pd.Series(np.full(len(a), b))
    return ((a < b) & (a.shift(1) >= b.shift(1))).values

def A(d):
    return d.o.values, d.h.values, d.l.values, d.c.values, d.v.values.astype(float)

# ---- stratejiler: (enter, exit) dizileri doner ----
def s_binhv45(d):
    o, h, l, c, v = A(d); C = d.c
    m = C.rolling(40, min_periods=1).mean(); lo = m - 2 * C.rolling(40, min_periods=1).std()
    bbd = (m - lo).abs(); cd = (C - C.shift()).abs(); tail = (C - d.l).abs()
    e = (lo.shift() > 0) & (bbd > C * 7 / 1000) & (cd > C * 17 / 1000) & (tail < bbd * 25 / 1000) & (C < lo.shift()) & (C <= C.shift())
    return e.values, np.zeros(len(d), bool)

def s_cluc(d):
    o, h, l, c, v = A(d)
    lo, mid, up = bb(tp(d), 20, 2); ema = ta.EMA(c, 50)
    vm = d.v.rolling(30).mean().shift(1)
    e = (c < ema) & (c < 0.985 * lo.values) & (v < vm.values * 20)
    return e, c > mid.values

def s_combined(d):
    o, h, l, c, v = A(d); C = d.c
    m = C.rolling(40).mean().fillna(0); lo = (m - 2 * C.rolling(40).std()).fillna(0)
    bbd = (m - lo).abs(); cd = (C - C.shift()).abs(); tail = (C - d.l).abs()
    b1 = (lo.shift() > 0) & (bbd > C * 0.008) & (cd > C * 0.0175) & (tail < bbd * 0.25) & (C < lo.shift()) & (C <= C.shift())
    l2, m2, u2 = bb(tp(d), 20, 2); ema = ta.EMA(c, 50); vms = d.v.rolling(30).mean()
    b2 = (c < ema) & (c < 0.985 * l2.values) & (v < vms.shift(1).values * 20)
    return b1.values | b2, c > m2.values

def _scalp_ind(d):
    o, h, l, c, v = A(d)
    eh, el = ta.EMA(h, 5), ta.EMA(l, 5)
    fk, fd = ta.STOCHF(h, l, c, 5, 3, 0)
    adx = ta.ADX(h, l, c, 14)
    return o, h, l, c, v, eh, el, fk, fd, adx

def s_scalp(d):
    o, h, l, c, v, eh, el, fk, fd, adx = _scalp_ind(d)
    e = (o < el) & (adx > 30) & (fk < 30) & (fd < 30) & xa(fk, fd)
    x = (o >= eh) | xa(fk, 70) | xa(fd, 70)
    return e, x

def s_smoothscalp(d):
    o, h, l, c, v, eh, el, fk, fd, adx = _scalp_ind(d)
    mfi = ta.MFI(h, l, c, v, 14); cci = ta.CCI(h, l, c, 14)   # son tanim CCI() varsayilan 14 gecerli
    e = (o < el) & (adx > 30) & (mfi < 30) & (fk < 30) & (fd < 30) & xa(fk, fd) & (cci < -150)
    x = ((o >= eh) | xa(fk, 70) | xa(fd, 70)) & (cci > 150)
    return e, x

def s_cofibit(d):
    o, h, l, c, v, eh, el, fk, fd, adx = _scalp_ind(d)
    e = (o < el) & xa(fk, fd) & (fk < 25) & (fd < 25) & (adx > 25)
    x = (o >= eh) | xa(fk, 75) | xa(fd, 75)
    return e, x

def s_lowbb(d):
    o, h, l, c, v = A(d)
    lo, mid, up = bb(d.c, 20, 2)
    return c <= 0.98 * lo.values, np.ones(len(d), bool)

def s_quickie(d):
    o, h, l, c, v = A(d)
    tema = ta.TEMA(c, 9); sma200 = ta.SMA(c, 200); adx = ta.ADX(h, l, c, 14)
    lo, mid, up = bb(d.c, 20, 2); mid = mid.values; tp1 = np.roll(tema, 1)
    e = (adx > 30) & (tema < mid) & (tema > tp1) & (sma200 > c)
    x = (adx > 70) & (tema > mid) & (tema < tp1)
    return e, x

def _ha(d):
    o, h, l, c, v = A(d)
    hc = (o + h + l + c) / 4; ho = np.empty_like(hc); ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(hc)): ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return ho, hc

def s_strat001(d):
    o, h, l, c, v = A(d)
    e20, e50, e100 = ta.EMA(c, 20), ta.EMA(c, 50), ta.EMA(c, 100); ho, hc = _ha(d)
    e = xa(e20, e50) & (hc > e20) & (ho < hc)
    x = xa(e50, e100) & (hc < e20) & (ho > hc)
    return e, x

def _fisher(c):
    rsi = 0.1 * (ta.RSI(c, 14) - 50)
    return (np.exp(2 * rsi) - 1) / (np.exp(2 * rsi) + 1)

def s_strat002(d):
    o, h, l, c, v = A(d)
    sk, sd = ta.STOCH(h, l, c); rsi = ta.RSI(c, 14); fr = _fisher(c)
    lo, mid, up = bb(tp(d), 20, 2); sar = ta.SAR(h, l); ham = ta.CDLHAMMER(o, h, l, c)
    e = (rsi < 30) & (sk < 20) & (lo.values > c) & (ham == 100)
    x = (sar > c) & (fr > 0.3)
    return e, x

def s_strat003(d):
    o, h, l, c, v = A(d)
    mfi = ta.MFI(h, l, c, v, 14); fk, fd = ta.STOCHF(h, l, c, 5, 3, 0); rsi = ta.RSI(c, 14); fr = _fisher(c)
    e5, e10, e50, e100 = ta.EMA(c, 5), ta.EMA(c, 10), ta.EMA(c, 50), ta.EMA(c, 100); sar = ta.SAR(h, l); sma = ta.SMA(c, 40)
    e = (rsi < 28) & (rsi > 0) & (c < sma) & (fr < -0.94) & (mfi < 16.0) & ((e50 > e100) | xa(e5, e10)) & (fd > fk) & (fd > 0)
    x = (sar > c) & (fr > 0.3)
    return e, x

def s_strat004(d):
    o, h, l, c, v = A(d)
    adx = ta.ADX(h, l, c, 14); sadx = ta.ADX(h, l, c, 35); cci = ta.CCI(h, l, c, 14)
    fk, fd = ta.STOCHF(h, l, c, 5, 3, 0); sfk, sfd = ta.STOCHF(h, l, c, 50, 3, 0)
    fkp, fdp, sfkp, sfdp = np.roll(fk, 1), np.roll(fd, 1), np.roll(sfk, 1), np.roll(sfd, 1); e5 = ta.EMA(c, 5)
    mv = d.v.rolling(12).mean().values
    e = ((adx > 50) | (sadx > 26)) & (cci < -100) & ((fkp < 20) & (fdp < 20)) & ((sfkp < 30) & (sfdp < 30)) & (fkp < fdp) & (fk > fd) & (mv > 0.75) & (c > 1e-6)
    x = (sadx < 25) & ((fk > 70) | (fd > 70)) & (fkp < fdp) & (c > e5)
    return e, x

def s_simple(d):
    o, h, l, c, v = A(d)
    macd, sig, hist = ta.MACD(c, 12, 26, 9); rsi = ta.RSI(c, 7); lo, mid, up = bb(d.c, 12, 2); up = up.values
    e = (macd > 0) & (macd > sig) & (up > np.roll(up, 1)) & (rsi > 70)
    return e, rsi > 80

def s_macd(d):
    o, h, l, c, v = A(d)
    macd, sig, hist = ta.MACD(c, 12, 26, 9); cci = ta.CCI(h, l, c, 14)
    return (macd > sig) & (cci <= -48) & (v > 0), (macd < sig) & (cci >= 687) & (v > 0)

def s_macdx(d):
    o, h, l, c, v = A(d)
    macd, sig, hist = ta.MACD(c, 12, 26, 9); cci = ta.CCI(h, l, c, 14)
    return xa(macd, sig) & (cci <= -50.0), xb(macd, sig) & (cci >= 100.0)

def s_cmc(d):
    o, h, l, c, v = A(d)
    cci = np.roll(ta.CCI(h, l, c, 14), 1); mfi = np.roll(ta.MFI(h, l, c, v, 14), 1); cmo = np.roll(ta.CMO(c, 14), 1)
    return (cci < -100) & (mfi < 20) & (cmo < -50), (cci > 100) & (mfi > 80) & (cmo > 50)

def s_binhv27(d):
    o, h, l, c, v = A(d); n0 = np.nan_to_num
    rsi = n0(ta.RSI(c, 5)); emarsi = n0(ta.EMA(rsi, 5)); adx = n0(ta.ADX(h, l, c, 14))
    mdi = n0(ta.MINUS_DI(h, l, c, 14)); mdie = n0(ta.EMA(mdi, 25)); pdi = n0(ta.PLUS_DI(h, l, c, 14))
    lows, highs = n0(ta.EMA(c, 60)), n0(ta.EMA(c, 120)); fast, slow = n0(ta.SMA(c, 120)), n0(ta.SMA(c, 240))
    S = pd.Series
    bigup = (fast > slow) & ((fast - slow) > c / 300); bigdown = ~bigup
    trend = S(fast - slow); pct = (trend > trend.shift()).values
    pctc = pct & (trend.shift() > trend.shift(2)).values
    ss = S(slow); cup = ((ss > ss.shift()) & (ss.shift() > ss.shift(2))).values
    dl = S(fast) - S(fast).shift(); slowd = (dl < dl.shift()).values
    rr = S(rsi)
    e = (slow > 0) & (c < highs) & (c < lows) & (mdi > mdie) & (rr >= rr.shift()).values & (
        (~pct & ~cup & (adx > 25) & bigdown & (emarsi <= 20)) | (~pct & cup & (adx > 30) & bigdown & (emarsi <= 20)) |
        (~cup & (adx > 35) & bigup & (emarsi <= 20)) | (cup & (adx > 30) & bigup & (emarsi <= 25)))
    x = ((~pctc & ~cup & ((c > lows) | (c > highs)) & (highs > 0) & bigdown) |
         (~pctc & ~cup & (c > highs) & (highs > 0) & ((emarsi >= 75) | (c > slow)) & bigdown) |
         (~pctc & (c > highs) & (highs > 0) & (adx > 30) & (emarsi >= 80) & bigup) |
         (pctc & ~cup & slowd & (emarsi >= 75) & (slow > 0)) |
         (pctc & (mdi < pdi) & (c > lows) & (slow > 0)))
    return e, x

def s_umacd(d):
    o, h, l, c, v = A(d)
    u = ta.EMA(c, 12) / ta.EMA(c, 26) - 1
    return (u >= -0.01416) & (u <= -0.01176), (u >= -0.00707) & (u <= -0.02323)   # cikis araligi bos (orijinalde de)

def s_trendfollow(d):
    o, h, l, c, v = A(d)
    obv = ta.OBV(c, v); tr = d.c.ewm(span=20, adjust=False).mean().values
    up = (c > tr) & (np.roll(c, 1) <= np.roll(tr, 1)); dn = (c < tr) & (np.roll(c, 1) >= np.roll(tr, 1))
    ob_up = obv > np.roll(obv, 1); ob_dn = obv < np.roll(obv, 1)
    return up & ob_up, dn & ob_up, dn & ob_dn, up & ob_dn   # long giris, long cikis, short giris, short cikis

def s_volsys(d):
    r = rs(d, 180)
    o, h, l, c, v = A(r)
    atr = ta.ATR(h, l, c, 14) * 2.0; cc = np.diff(c, prepend=np.nan)
    el = pd.Series(cc > np.roll(atr, 1), index=r.index); es = pd.Series(-cc > np.roll(atr, 1), index=r.index)
    # 3 saatlik mum kapaninca (sonraki 3s dilimin basinda) 1 saatlik veriye tasinir: ileriye bakmasiz
    el.index = el.index + pd.Timedelta(minutes=180) - pd.Timedelta(minutes=60)
    es.index = es.index + pd.Timedelta(minutes=180) - pd.Timedelta(minutes=60)
    el = el.reindex(d.index).fillna(False).values.astype(bool); es = es.reindex(d.index).fillna(False).values.astype(bool)
    return el, es, es, el

STRATS = {
    # ad: (fonksiyon, tf dk, roi {dk: oran}, stoploss, exit_profit_only, use_exit, trailing(pos, off, only_off) ya da None, long/short?)
    'BinHV45':        (s_binhv45, 1, {0: 0.0125}, -0.05, False, False, None, False),
    'ClucMay72018':   (s_cluc, 5, {0: 0.01}, -0.05, False, True, None, False),
    'CombinedBinHAndCluc': (s_combined, 5, {0: 0.05}, -0.05, True, True, None, False),
    'Scalp':          (s_scalp, 1, {0: 0.01}, -0.04, False, True, None, False),
    'SmoothScalp':    (s_smoothscalp, 1, {0: 0.01}, -0.5, False, True, None, False),
    'CofiBitStrategy': (s_cofibit, 5, {0: 0.10, 20: 0.07, 30: 0.06, 40: 0.05}, -0.25, False, True, None, False),
    'Low_BB':         (s_lowbb, 1, {0: 0.9, 1: 0.05, 10: 0.04, 15: 0.5}, -0.015, False, True, None, False),
    'Quickie':        (s_quickie, 5, {10: 0.15, 15: 0.06, 30: 0.03, 100: 0.01}, -0.25, False, True, None, False),
    'Strategy001':    (s_strat001, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.10, True, True, None, False),
    'Strategy002':    (s_strat002, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.10, True, True, None, False),
    'Strategy003':    (s_strat003, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.10, True, True, None, False),
    'Strategy004':    (s_strat004, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.10, True, True, None, False),
    'Simple':         (s_simple, 5, {0: 0.01}, -0.25, False, True, None, False),
    'MACDStrategy':   (s_macd, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.3, False, True, None, False),
    'MACDStrategy_crossed': (s_macdx, 5, {0: 0.05, 20: 0.04, 30: 0.03, 60: 0.01}, -0.3, False, True, None, False),
    'CMCWinner':      (s_cmc, 15, {0: 0.05, 20: 0.03, 30: 0.02, 40: 0.0}, -0.05, False, True, None, False),
    'BinHV27':        (s_binhv27, 5, {0: 1.0}, -0.50, False, True, None, False),
    'UniversalMACD':  (s_umacd, 5, {0: 0.213, 27: 0.099, 60: 0.03, 164: 0.0}, -0.318, False, True, None, False),
    'TrendFollowingStrategy': (s_trendfollow, 5, {0: 0.15, 30: 0.1, 60: 0.05}, -0.265, False, True, (0.05, 0.1, False), True),
    'VolatilitySystem': (s_volsys, 60, {0: 100.0}, -1.0, False, True, None, True),
}

@njit(cache=True)
def sim(o, h, l, c, el, xl, es, xs, tf, rk, rv, sl, epo, use_exit, tpos, toff, tonly, use_tr):
    """tek pozisyon, freqtrade backtest mantigi. donus: giris idx, cikis idx, yon, getiri (fiyat orani, masrafsiz)"""
    n = len(c); E = np.empty(n, np.int64); X = np.empty(n, np.int64); D = np.empty(n, np.int64); R = np.empty(n)
    k = 0; pos = 0; ep = 0.0; ei = 0; best = 0.0
    for i in range(1, n):
        # cikis sinyali (onceki kapanis) -> bu acilista
        if pos != 0 and use_exit:
            sig = xl[i - 1] and not el[i - 1] if pos == 1 else xs[i - 1] and not es[i - 1]
            if sig:
                pr = pos * (c[i - 1] / ep - 1)
                if (not epo) or pr > 0:
                    E[k] = ei; X[k] = i; D[k] = pos; R[k] = pos * (o[i] / ep - 1); k += 1; pos = 0
        if pos == 0:
            if el[i - 1]:
                pos = 1
            elif es[i - 1]:
                pos = -1
            if pos != 0:
                ep = o[i]; ei = i; best = ep
        if pos == 0:
            continue
        # stop (once), sonra ROI
        if pos == 1:
            sp = ep * (1 + sl)
            if use_tr:
                if (not tonly) or best >= ep * (1 + toff):
                    dist = tpos if best >= ep * (1 + toff) else -sl
                    sp = max(sp, best * (1 - dist))
            if l[i] <= sp:
                xp = min(o[i], sp)
                E[k] = ei; X[k] = i; D[k] = 1; R[k] = xp / ep - 1; k += 1; pos = 0; continue
        else:
            sp = ep * (1 - sl)
            if use_tr:
                if (not tonly) or best <= ep * (1 - toff):
                    dist = tpos if best <= ep * (1 - toff) else -sl
                    sp = min(sp, best * (1 + dist))
            if h[i] >= sp:
                xp = max(o[i], sp)
                E[k] = ei; X[k] = i; D[k] = -1; R[k] = 1 - xp / ep; k += 1; pos = 0; continue
        dur = (i - ei) * tf
        roi = -1.0
        for j in range(len(rk)):
            if rk[j] <= dur:
                roi = rv[j]
        if roi >= 0:
            if pos == 1:
                tp_ = ep * (1 + roi)
                if h[i] >= tp_:
                    xp = max(o[i], tp_) if i > ei else tp_
                    E[k] = ei; X[k] = i; D[k] = 1; R[k] = xp / ep - 1; k += 1; pos = 0; continue
            else:
                tp_ = ep * (1 - roi)
                if l[i] <= tp_:
                    xp = min(o[i], tp_) if i > ei else tp_
                    E[k] = ei; X[k] = i; D[k] = -1; R[k] = 1 - xp / ep; k += 1; pos = 0; continue
        if pos == 1:
            best = max(best, h[i])
        else:
            best = min(best, l[i])
    return E[:k], X[:k], D[:k], R[:k]

def signals(name, d1, mirror=False):
    f, tf, roi, sl, epo, ux, tr, ls = STRATS[name]
    d = rs(d1, tf)
    out = f(d)
    if ls:
        el, xl, es, xs = out
    else:
        el, xl = out
        if mirror:
            es, xs = f(inv(d))
        else:
            es = np.zeros(len(d), bool); xs = np.zeros(len(d), bool)
    cv = lambda a: np.nan_to_num(np.asarray(a, float)).astype(np.bool_)
    return d, cv(el), cv(xl), cv(es), cv(xs)

def run(name, d1, mirror=False):
    f, tf, roi, sl, epo, ux, tr, ls = STRATS[name]
    d, el, xl, es, xs = signals(name, d1, mirror)
    ks = sorted(roi); rk = np.array(ks, np.float64); rv = np.array([roi[k] for k in ks], np.float64)
    tpos, toff, tonly = (tr if tr else (0.0, 0.0, False))
    E, X, D, R = sim(d.o.values, d.h.values, d.l.values, d.c.values, el, xl, es, xs, float(tf), rk, rv, float(sl),
                     bool(epo), bool(ux), float(tpos), float(toff), bool(tonly), tr is not None)
    t0 = d.index[E]; t1 = d.index[X]
    days = (t1 - t0).total_seconds().values / 86400.0
    return pd.DataFrame({'t0': t0, 't1': t1, 'dir': D, 'ret': R, 'days': days})

def pnl(T, cost):
    return LOT * PX * (T.ret.values - cost - SWAPD * T.days.values)

def report(name, T, n_days):
    out = {'ad': name, 'islem': len(T), 'gun_islem': len(T) / n_days}
    for cost, tag in ((0.000136, ''), (0.0003, '_s')):
        p = pd.Series(pnl(T, cost), index=T.t1)
        for y in range(2022, 2027):
            out[f'{y}{tag}'] = p[p.index.year == y].sum()
        out['top' + tag] = p.sum()
    p = pd.Series(pnl(T, 0.000136), index=T.t1)
    out['kazan%'] = 100 * (p > 0).mean() if len(p) else 0
    m = p.resample('ME').sum(); out['+ay'] = f'{(m > 0).sum()}/{len(m)}'
    return out

if __name__ == '__main__':
    d1 = load()
    d1 = d1[d1.index < '2026-12-01']        # 1-10 Aralik 2026 son kontrol icin ayrildi
    nd = (d1.index[-1] - d1.index[0]).days
    rows = []
    names = sys.argv[1:] or list(STRATS)
    for nm in names:
        for mir in ((False, True) if not STRATS[nm][7] else (False,)):
            T = run(nm, d1, mir)
            rows.append(report(nm + (' +ayna' if mir else ''), T, nd))
            r = rows[-1]
            print(f"{r['ad']:28s} {r['gun_islem']:6.2f}/gun kaz%{r['kazan%']:5.1f} +ay {r['+ay']:>6s} | " +
                  ' '.join(f"{r[str(y)]:+7.0f}" for y in range(2022, 2027)) + f" | top {r['top']:+7.0f} | stres {r['top_s']:+7.0f}", flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'github_strat_sonuc.csv'), index=False)
