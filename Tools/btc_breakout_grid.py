"""Saf avantaj olcumu: buyuk bakiye (marjin/bakiye sinirsiz), 0.10 lot.
Ilk 15 gun = egitim, son 15 gun = dogrulama."""
import sys, itertools, json
from multiprocessing import Pool
sys.path.insert(0, sys.argv[2])
import btc_breakout_sim as sim

DATA = sim.load(sys.argv[1])
half = len(DATA[0]) // 2
A = tuple(x[:half] for x in DATA)
B = tuple(x[half:] for x in DATA)

def job(args):
    tp, sl, lb, d, spread = args
    p = dict(sim.BASE); p.update(balance=1e6, basket_pct=0, tp=tp, sl=sl, lookback=lb,
                                dir=d, trend=(d == "auto"), spread=spread, min_ml=0)
    ra = sim.run(A, p); rb = sim.run(B, p)
    return dict(tp=tp, sl=sl, lb=lb, dir=d, spread=spread,
                trainPL=round(ra["final"] - 1e6, 1), trainN=ra["trades"],
                testPL=round(rb["final"] - 1e6, 1), testN=rb["trades"])

if __name__ == "__main__":
    grid = list(itertools.product([20, 35, 80], [60, 150], [20, 120], ["auto", "buy"], [15.0, 5.0]))
    with Pool(4) as pool:
        res = pool.map(job, grid)
    for r in sorted(res, key=lambda r: -r["trainPL"]):
        print(json.dumps(r))
