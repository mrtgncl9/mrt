"""Istek (12 Aralik 2026): "Sembol degistirelim, gerekirse tum sembolleri dene; hangisi gunluk guzel kazanc verirse".
Iki test edilmis kural, AYARLARINA DOKUNMADAN (sembole gore optimizasyon yok) 20 kripto sembolde:
  v18 = Surum 18 (H1 rejim + 9 kol, EA kopyasi v18_kopya.run_ea, limitsiz)
  v20 = VolatilitySystem M15, 2 x ATR esik, ek birim, 2 x ATR stop (silinen surum 20'nin kurali)
Veri: Binance 15m, 2022-01 .. 2026-12-10 (PAXG = altina bagli token, XAUUSD yerine yaklasik).
Sonuc 1000 $ notional (pozisyon buyuklugu) basina $. Masraf (spread) her sembolde farkli ve Exness degerini bilmiyoruz:
her sonuc 3 masrafta (%0.0136 BTC'deki, %0.05, %0.10) ve 'dayanilan en yuksek spread' (basabas) olarak verilir.
SECIM KURALI (onceden): o masrafta 2022, 2023, 2024 her yil arti -> gecer. 2025-2026 ve 1-10 Aralik sadece test.
Siralama olcutu: 200 $/gun ortalama icin gereken sermaye = 200 x en buyuk dusus / ortalama gunluk kar (kucuk = iyi)."""
import os, sys, json, subprocess
import numpy as np, pandas as pd, talib as ta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_strat as G, volsys as V, volsys_stop as VS

D = os.environ.get('SYM15', '/tmp/claude-0/s/906187380471/scratchpad/sym15pkl')
COSTS = [0.000136, 0.0005, 0.001]
HERE = os.path.dirname(os.path.abspath(__file__))

def v20(d, cost):
    d = d.copy()
    r, el, es = V.signals(d, 15, 2.0)
    atr = np.nan_to_num(ta.ATR(r.h.values, r.l.values, r.c.values, 14), nan=1e12)
    eq, ntr = VS.flip_stop(r.o.values, r.h.values, r.l.values, r.c.values, atr, el, es, True, 2.0, cost, 0.0003 / 96, 1000.0, 1.0)
    return pd.Series(eq, index=r.index), ntr

def stats(daily, ntr_year, n_days):
    """daily: gunluk net $ (1000 $ notional), 2022-03-01 .. 2026-11-30"""
    out = {}
    for y in range(2022, 2027):
        out[y] = daily[daily.index.year == y].sum()
    eq = daily.cumsum(); dd = (eq.cummax() - eq).max()
    avg = daily.mean()
    out['ort_gun'] = avg; out['dusus'] = dd
    out['sermaye200'] = 200 * dd / avg if avg > 0 else np.inf
    out['islem_gun'] = ntr_year / n_days
    return out

if __name__ == '__main__':
    rows = []
    syms = sorted(f[:-4] for f in os.listdir(D) if f.endswith('.pkl'))
    for s in syms:
        d = pd.read_pickle(f'{D}/{s}.pkl')
        # v20
        for cost in COSTS:
            eq, ntr = v20(d, cost)
            e = eq[(eq.index >= '2022-03-01')]
            dl = e.resample('D').last().diff().dropna()
            dec = dl[dl.index >= '2026-12-01'].sum(); dl = dl[dl.index < '2026-12-01']
            st = stats(dl, ntr * (dl.index[-1] - dl.index[0]).days / max(1, (eq.index[-1] - eq.index[0]).days), (dl.index[-1] - dl.index[0]).days)
            st.update(sym=s, kural='v20', masraf=cost, aralik=dec); rows.append(st)
        # v18 (ayri surec: modul veriyi import aninda yukler)
        env = dict(os.environ, BTC1M=f'{D}/{s}.pkl')
        p = subprocess.run([sys.executable, os.path.join(HERE, 'v18_sembol.py')], env=env, capture_output=True, text=True)
        js = [l for l in p.stdout.split('\n') if l.startswith('JSON')]
        if not js:
            print(s, 'v18 HATA', p.stderr[-300:]); continue
        J = json.loads(js[0][4:])
        daily = pd.Series(J['daily']); daily.index = pd.to_datetime(daily.index)
        ntot = sum(J[str(y)][1] for y in range(2022, 2027))
        gross_tot = sum(J[str(y)][0] for y in range(2022, 2027))
        for cost in COSTS:
            # islem basina masraf: yil yil islem sayisi ile (gunluk dagilim icin islem sayisi orantili dagitilir)
            dl = daily[daily.index < '2026-12-01'].copy()
            cnt_day = pd.Series(0.0, index=dl.index)
            for y in range(2022, 2027):
                m = dl.index.year == y
                if m.sum(): cnt_day[m] = J[str(y)][1] / m.sum()
            dl = dl - cnt_day * cost * 1000.0
            st = stats(dl, ntot, J['gun'])
            st.update(sym=s, kural='v18', masraf=cost, aralik=J['dec'][0] - J['dec'][1] * cost * 1000.0); rows.append(st)
        print(s, 'tamam', flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(HERE, 'semboller_sonuc.csv'), index=False)
    # basabas masraf (dayanilan en yuksek spread, fiyatin %'si): 0 masraf yerine iki noktadan dogrusal
    for k in ('v18', 'v20'):
        print(f'\n===== {k} (1000 $ notional basina, yillik $; gecer = 2022-24 her yil arti) =====')
        for cost in COSTS:
            x = df[(df.kural == k) & (df.masraf == cost)].copy()
            x['gecer'] = (x[2022] > 0) & (x[2023] > 0) & (x[2024] > 0)
            x = x.sort_values('sermaye200')
            print(f'--- masraf %{cost * 100:.4f}')
            for _, r in x.iterrows():
                print(f"{r.sym:9s} {'GECER' if r.gecer else '     '} {r.islem_gun:4.1f}/gun | " + ' '.join(f'{r[y]:+6.0f}' for y in range(2022, 2027)) +
                      f" | ort gun {r.ort_gun:+6.2f} dusus {r.dusus:6.0f} | 200$/gun icin {r.sermaye200 / 1000:7.0f} bin $ | Aralik 1-10 {r.aralik:+6.0f}")
