"""Istek (12 Aralik 2026): "islem sayisi olabildince arttir ... gunluk en az 60 islem acmali".
Surum 26 kurallari, ama ilk islem de hemen (gun basinda H1 trend yonunde), her islem kapaninca hemen yenisi;
islem +T / -T $ (net, spread dahil), stop = TP mesafesi fiyatin %p'si kadar kisa; gunde en fazla N islem;
gun +200 $ olunca ya da -200 $ gidince durur (05:00-20:45 UTC). Kontrol: ayni ama rastgele yon.
SEMBOL=XAU (altin 1 dk, hafta ici, spread %0.01) ya da BTC (BTCUSDT 1 dk, hafta sonu dahil, spread %0.0136).
SECIM (onceden): gunde ortalama >= 60 islem acan ayarlar icinde 2022-2024 ortalama gunu en iyi olan."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
import altin_10 as Z

SYM = os.environ.get('SEMBOL', 'XAU')
if SYM == 'BTC':
    import btc_10
    btc_10.set_days(True); Z.MINQ = 0.01; SPS = (0.000136,)
else:
    SPS = (0.0001, 0.0002)

if __name__ == '__main__':
    rows = []
    for sp in SPS:
        for T in (10.0, 20.0, 40.0):
            for p in (0.0003, 0.0005, 0.001):
                for cap in (60, 200):
                    for mode in ('hemen0', 'rastgele_0'):
                        r = Z.run(T, 1, p, sp, mode, cap); r['sembol'] = SYM; rows.append(r); Z.show(r)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'cok_islem_{SYM.lower()}.csv'), index=False)
    ok = df[(df.spread == SPS[0]) & (df.giris == 'hemen0') & (df.islem >= 60)]
    if len(ok):
        b = ok.sort_values('ort_a', ascending=False).iloc[0]
        print('SECILEN (>= 60 islem/gun):'); Z.show(b)
    print('en cok islem:', df.islem.max().round(1))
