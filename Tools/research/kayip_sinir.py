"""Istek (12 Aralik 2026): "200 dolari gunluk kaybetmicez, bol islemli en cok kazanci alcaz".
Bol islem (gun basinda hemen H1 trend yonunde, her islem kapaninca hemen yenisi, en fazla 200), islem +T / -T $
(net, spread dahil), stop fiyatin %p'si. Gunluk zarar siniri L $ (30 / 50 / 100: o kadar gidince gun durur),
kar hedefi yok (gun sonuna kadar devam) ya da +200 $. 05:00-20:45 UTC, her sabah 200 $.
SEMBOL=BTC (hafta sonu dahil, spread %0.0136) ya da XAU (spread %0.01). Kontrol: secilen ayar rastgele yonle.
SECIM (onceden): gunde ortalama >= 20 islem acan ayarlardan 2022-2024 ortalama gunu en iyi olan."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10 as Z

SYM = os.environ.get('SEMBOL', 'XAU')
if SYM == 'BTC':
    import btc_10
    btc_10.set_days(True); Z.MINQ = 0.01; SP = 0.000136
else:
    SP = 0.0001

def run(T, p, L, target, mode, seed=1):
    rng = np.random.default_rng(seed)
    R = [(di, *x) for di in range(len(A.days)) if (x := Z.day(di, T, T, p, SP, mode, 200, target, L, rng=rng)) is not None]
    di = np.array([r[0] for r in R]); g = np.array([r[1] for r in R]); n = np.array([r[2] for r in R])
    sel = (A.yrs <= 2024)[di]; tst = ((A.yrs >= 2025) & ~A.dec)[di]; dc = A.dec[di]
    gg = g[~dc]; dd = np.maximum.accumulate(np.cumsum(gg)) - np.cumsum(gg)
    return dict(sembol=SYM, giris=mode, T=T, stop=p * 100, L=L, hedef=target if target < 1e6 else 0,
                islem=n[~dc].mean(), kayip_gun=100 * (g[sel] <= -L + 3).mean(), g200=100 * (g[sel] >= 199).mean(),
                ort_a=g[sel].mean(), ort_b=g[tst].mean(), en_iyi=g.max(), dec=g[dc].sum(), decp=int((g[dc] > 0).sum()),
                arti_gun=100 * (g[~dc] > 0).mean(), net=gg.sum(), max_dd=dd.max())

def show(r):
    print(f"{r['sembol']} {r['giris']:10s} T {r['T']:2.0f} stop %{r['stop']:.2f} L {r['L']:3.0f} hedef {r['hedef']:3.0f} | {r['islem']:5.1f} islem | "
          f"22-24: -L gun %{r['kayip_gun']:4.1f} +200 gun %{r['g200']:4.1f} ort {r['ort_a']:+6.1f} | 25-26 ort {r['ort_b']:+6.1f} | "
          f"arti gun %{r['arti_gun']:4.1f} en iyi gun {r['en_iyi']:+5.0f} | Ara {r['dec']:+5.0f} ({r['decp']}/8 arti) | net {r['net']:+8,.0f} dd {r['max_dd']:7,.0f}", flush=True)

if __name__ == '__main__':
    rows = []
    for T in (10.0, 20.0, 40.0):
        for p in (0.001, 0.002):
            for L in (30.0, 50.0, 100.0):
                for tg in (1e9, 200.0):
                    r = run(T, p, L, tg, 'hemen0'); rows.append(r); show(r)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'kayip_sinir_{SYM.lower()}.csv'), index=False)
    ok = df[df.islem >= 20]
    b = (ok if len(ok) else df).sort_values('ort_a', ascending=False).iloc[0]
    print('SECILEN:'); show(b)
    show(run(b['T'], b.stop / 100, b.L, b.hedef if b.hedef else 1e9, 'rastgele_0'))
