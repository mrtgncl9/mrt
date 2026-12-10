"""BTC_Breakout_Scalper (v1.x.x) mantiginin 1 saniyelik veride birebir simulasyonu."""
import sys, glob, zipfile, io, json
import numpy as np

def load(path_glob):
    arrs = []
    for f in sorted(glob.glob(path_glob)):
        with zipfile.ZipFile(f) as z:
            raw = z.read(z.namelist()[0])
        a = np.loadtxt(io.BytesIO(raw), delimiter=",", usecols=(0, 1, 2, 3, 4))
        arrs.append(a)
    a = np.vstack(arrs)
    ts = a[:, 0]
    ts = np.where(ts > 1e14, ts / 1e6, ts / 1e3)  # us veya ms -> saniye
    return ts.astype(np.int64), a[:, 1], a[:, 2], a[:, 3], a[:, 4]

def run(data, p):
    ts, op, hi, lo, cl = data
    n = len(ts)
    bal = p["balance"]; lev = p["leverage"]; spread = p["spread"]
    lot = p["lot"]; tp_d = p["tp"]; sl_d = p["sl"]
    pos = []  # [dir, open, sl, tp]
    last_open = -10**9; pause_until = -10**9
    alpha = 2.0 / (p["ema"] + 1)
    ema_hist = []  # tamamlanmis M1 EMA degerleri
    ema_prev = None; cur_min = None; last_close_min = None
    win = p["lookback"]
    trades = wins = losses = sl_hits = basket_stops = stopouts = 0
    gross_w = gross_l = 0.0
    peak = bal; maxdd = 0.0; min_eq = bal
    daily = {}
    blown = False
    equity_curve = []

    def margin_of(price, k):
        return price * lot * k / lev

    for i in range(n):
        t = ts[i]; b_hi = hi[i]; b_lo = lo[i]; bid = cl[i]
        # --- M1 EMA guncelle
        m = t // 60
        if cur_min is None:
            cur_min = m
        if m != cur_min:
            c = last_close_min
            ema_prev = c if ema_prev is None else alpha * c + (1 - alpha) * ema_prev
            ema_hist.append(ema_prev)
            if len(ema_hist) > 5: ema_hist.pop(0)
            cur_min = m
        last_close_min = bid

        # --- Cikislar (once SL - kotumser)
        keep = []
        for d, o, sl, tp in pos:
            closed = None
            if d == 1:
                if sl and b_lo <= sl: closed = (sl, "sl")
                elif b_hi >= tp: closed = (tp, "tp")
            else:
                if sl and b_hi + spread >= sl: closed = (sl, "sl")
                elif b_lo + spread <= tp: closed = (tp, "tp")
            if closed:
                pr = (closed[0] - o) * d * lot
                bal += pr; trades += 1
                day = t // 86400
                daily[day] = daily.get(day, 0.0) + pr
                if pr > 0: wins += 1; gross_w += pr
                else: losses += 1; gross_l += pr
                if closed[1] == "sl":
                    sl_hits += 1; pause_until = t + p["pause"]
            else:
                keep.append([d, o, sl, tp])
        pos = keep

        # --- Floating, en kotu fiyatla stop-out / sepet stopu
        def floating(pb):
            return sum((pb - o) * lot if d == 1 else (o - (pb + spread)) * lot for d, o, _, _ in pos)
        if pos:
            worst = min(floating(b_lo), floating(b_hi))
            eq_w = bal + worst
            mg = margin_of(bid, len(pos))
            if eq_w <= 0 or eq_w / mg * 100 < p["stopout"]:
                bal += worst; stopouts += 1; trades += len(pos); losses += len(pos); gross_l += worst
                pos = []; pause_until = t + p["pause"]
            elif p["basket_pct"] > 0 and floating(bid) <= -bal * p["basket_pct"] / 100:
                fl = floating(bid); bal += fl; basket_stops += 1
                trades += len(pos); losses += len(pos); gross_l += fl
                pos = []; pause_until = t + p["pause"]
            min_eq = min(min_eq, eq_w)
        eq = bal + (floating(bid) if pos else 0.0)
        peak = max(peak, eq); maxdd = max(maxdd, (peak - eq) / peak if peak > 0 else 0)
        if i % 3600 == 0: equity_curve.append((int(t), round(eq, 2)))

        if bal < 1.0 and not pos:
            blown = True; break

        # --- Giris
        if i < win or t < pause_until: continue
        if spread > p["max_spread"]: continue
        w_hi = hi[i - win:i].max(); w_lo = lo[i - win:i].min()
        if w_hi - w_lo < p["min_range"]: continue
        up = bid > w_hi + p["brk"]; dn = bid < w_lo - p["brk"]
        if not (up or dn): continue
        allow_buy = p["dir"] in ("auto", "buy"); allow_sell = p["dir"] in ("auto", "sell")
        if p["trend"]:
            if len(ema_hist) < 3: continue
            e0 = alpha * bid + (1 - alpha) * ema_hist[-1]  # olusan mum
            e2 = ema_hist[-2]
            tr = 1 if (bid > e0 and e0 > e2) else (-1 if (bid < e0 and e0 < e2) else 0)
            if tr <= 0: allow_buy = False
            if tr >= 0: allow_sell = False
        if up and allow_buy: d = 1
        elif dn and allow_sell: d = -1
        else: continue
        price = bid + spread if d == 1 else bid
        if len(pos) >= p["max_pos"]: continue
        if any(abs(o - price) < p["gap"] for _, o, _, _ in pos): continue
        if t - last_open < p["cooldown"]: continue
        need = margin_of(price, len(pos) + 1)
        eq_now = bal + (floating(bid) if pos else 0.0)
        if need - margin_of(price, len(pos)) > eq_now - margin_of(price, len(pos)): continue
        if eq_now / need * 100 < p["min_ml"]: continue
        tp = price + d * tp_d
        sl = (price - d * sl_d) if sl_d > 0 else 0
        pos.append([d, price, sl, tp]); last_open = t

    days = sorted(daily.values())
    return dict(final=round(bal, 2), trades=trades, wins=wins, losses=losses,
                winrate=round(100 * wins / trades, 1) if trades else 0,
                gross_win=round(gross_w, 2), gross_loss=round(gross_l, 2),
                sl_hits=sl_hits, basket_stops=basket_stops, stopouts=stopouts,
                max_dd_pct=round(100 * maxdd, 1), min_equity=round(min_eq, 2),
                blown=blown, trades_per_day=round(trades / max(1, len(daily)), 1),
                worst_day=round(days[0], 2) if days else 0,
                best_day=round(days[-1], 2) if days else 0,
                curve=equity_curve)

BASE = dict(balance=50.0, leverage=2000, spread=15.0, lot=0.10, tp=35.0, sl=60.0,
            lookback=20, brk=1.0, min_range=5.0, max_pos=6, gap=2.0, cooldown=3,
            max_spread=25.0, trend=True, ema=50, dir="auto", min_ml=300.0,
            basket_pct=30.0, pause=60, stopout=50.0)

if __name__ == "__main__":
    data = load(sys.argv[1])
    print("saniye:", len(data[0]), "BTC:", data[4][0], "->", data[4][-1],
          "min", data[3].min(), "max", data[2].max())
    scen = json.loads(sys.argv[2])
    for name, over in scen.items():
        p = dict(BASE); p.update(over)
        r = run(data, p)
        curve = r.pop("curve")
        print(name, json.dumps(r))
        with open(sys.argv[3] + f"/curve_{name}.json", "w") as f:
            json.dump(curve, f)
