"""Surum 21: Surum 18 kurallari AYNI 200 $ hesapta BTC ve ETH grafiklerinde birlikte (her grafik kendi kollarini acar).
Her sembol icin EA kopyasi (v18_kopya, v18_sembol.py) grafik basina en fazla MAXOPEN pozisyonla, risk siniri olmadan calisir
(200 $'da %5 siniri 470 $ notional'i zaten aciyor), kapanan islemler tek bakiyede birlestirilir.
YAKLASIK ve IYIMSER: bakiye kapanan islemlerle yurur, acik pozisyonun mum ici zarari sayilmaz (gercekte daha erken sifirlanabilir).
Olcutler: 57 ay basi baslangic (para eklenmez), gunluk +200 $ ve -200 $ gun orani, ortalama 200 $/gun icin gereken sermaye."""
import os, sys, json, subprocess
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get('SYM15', '/tmp/claude-0/s/906187380471/scratchpad/sym15pkl')
END = pd.Timestamp('2026-12-01')

def trades(sym, maxopen):
    env = dict(os.environ, BTC1M=f'{D}/{sym}.pkl', MAXOPEN=str(maxopen))
    p = subprocess.run([sys.executable, os.path.join(HERE, 'v18_sembol.py')], env=env, capture_output=True, text=True)
    J = json.loads([l for l in p.stdout.split('\n') if l.startswith('JSON')][0][4:])
    t = pd.to_datetime([x[0] for x in J['trades']]); v = np.array([x[1] for x in J['trades']])
    return pd.Series(v, index=t)          # 1000 $ notional basina brut $

def combo(T, notional, cost):
    """T: {sym: trades}; notional: {sym: $}; cost: {sym: oran}. Birlesik islem serisi ($)."""
    parts = [(T[s] - cost[s] * 1000.0) * notional[s] / 1000.0 for s in notional if notional[s] > 0]
    return pd.concat(parts).sort_index()

def acct(x, bal0=200.0):
    months = pd.date_range('2022-03-01', '2026-11-01', freq='MS')
    fin, dead = [], 0
    for m in months:
        v = x[(x.index >= m) & (x.index < END)].values
        b = bal0 + np.cumsum(v)
        if len(b) and b.min() <= 0: fin.append(0.0); dead += 1
        else: fin.append(b[-1] if len(b) else bal0)
    return np.array(fin), dead

def report(name, x):
    tr = x[x.index < END]
    days = pd.date_range('2022-03-01', END - pd.Timedelta(days=1), freq='D')
    dl = tr.resample('D').sum().reindex(days, fill_value=0.0)
    eq = dl.cumsum(); dd = (eq.cummax() - eq).max(); avg = dl.mean()
    fin, dead = acct(x)
    dec = x[x.index >= END].sum()
    yrs = ' '.join(f'{dl[dl.index.year == y].sum():+5.0f}' for y in range(2022, 2027))
    print(f'{name:34s} | {yrs} | ort gun {avg:+5.2f} $ | +200 gun %{100 * (dl >= 200).mean():.1f} -200 gun %{100 * (dl <= -200).mean():.1f} '
          f'| dusus {dd:5.0f} $ | 200$/gun icin {200 * dd / avg / 1000 if avg > 0 else np.inf:5.0f} bin $ | 200$ hesap: biten {dead}/57, '
          f'son medyan {np.median(fin):5.0f} $, 200 alti {(fin < 200).sum()}/57 | 1-10 Ara {dec:+5.0f} $ | {len(tr) / len(days):.1f} islem/gun', flush=True)

if __name__ == '__main__':
    for mo in (2, 9):
        T = {s: trades(s, mo) for s in ('BTCUSDT', 'ETHUSDT')}
        print(f'\n=== grafik basina en fazla {mo} pozisyon (OTO 200 $ hesapta 2) ===')
        report('BTC 470 $ (0.01 lot), maliyet %0.0136', combo(T, {'BTCUSDT': 470}, {'BTCUSDT': 0.000136}))
        for ec in (0.000136, 0.0003, 0.0005):
            for en in (470, 235):
                report(f'BTC 470 + ETH {en} $, ETH %{ec * 100:.4f}', combo(T, {'BTCUSDT': 470, 'ETHUSDT': en}, {'BTCUSDT': 0.000136, 'ETHUSDT': ec}))
            report(f'sadece ETH 470 $, ETH %{ec * 100:.4f}', combo(T, {'ETHUSDT': 470}, {'ETHUSDT': ec}))
