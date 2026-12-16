"""ALTIN 1 DK VERI SAAT DUZELTMESI (16 Aralik 2026).
Sorun: xau1m.pkl'in Ara 2021 - Mar 2025 kismi UTC degil, broker saati (kis UTC+2, yaz UTC+3 = New York + 7 saat); Nis-Eyl 2025 iki
kaynak karisik; Eki 2025 sonrasi UTC. Bunu gunluk mola gosterir: altinda her gun NY 17:00-18:00 islem yok; UTC veride mola NY 17:00'da,
broker saatli veride NY 19:00 (kis) / 20:00 (yaz) gibi gorunur.
Duzeltme: her islem gununun sonundaki mola (ya da Cuma kapanisi) NY 17:00 kabul edilir, kayma +2 / +3 saat ise o gunun mumlari o kadar
geri alinir. 0 / -1 (Binance XAUUSDT sabit saat seansi) ve tatil erken kapanislari kaydirilmaz; belirsiz gunler bir onceki gunun kaymasini alir.
Kullanim: python3 -I altin_veri_utc.py <girdi.pkl> <cikti.pkl>"""
import sys, numpy as np, pandas as pd

src, dst = sys.argv[1], sys.argv[2]
M = pd.read_pickle(src).sort_index()
M = M[~M.index.duplicated()]
t = M.index
d = np.diff(t.values).astype('timedelta64[m]').astype(np.int64)
gi = np.flatnonzero(d >= 30)                                   # mola ya da hafta sonu: gi = molanin oncesindeki son mum
ends = np.r_[gi, len(t) - 1]
starts = np.r_[0, gi + 1]


def kayma(last_bar, weekend):
    ny = (last_bar + pd.Timedelta(minutes=1)).tz_localize('UTC').tz_convert('America/New_York')
    m = ny.hour * 60 + ny.minute
    o = int(round((m - 17 * 60) / 60))
    if o > 12: o -= 24
    if o < -12: o += 24
    return o


offs = []
prev = 0
for k, (a, b) in enumerate(zip(starts, ends)):
    if b == len(t) - 1:
        o = prev
    else:
        normal = (55 <= d[b] <= 130) or (2900 <= d[b] <= 3000)   # olagan gunluk mola (~1 saat) ya da olagan hafta sonu
        o = kayma(t[b], d[b] > 600) if normal else prev           # tatil erken kapanisi / eksik veri: onceki gunun kaymasi
        if o not in (0, 2, 3):
            o = 0 if o in (-1, -2) and prev == 0 else prev    # Binance sabit seans (-1): kaydirilmaz
    offs.append(o); prev = o
off = np.zeros(len(t), np.int64)
for (a, b), o in zip(zip(starts, ends), offs):
    off[a:b + 1] = o
nt = t - pd.to_timedelta(off, unit='h')
N = M.copy(); N.index = nt
N = N[~N.index.duplicated(keep='last')].sort_index()
N.to_pickle(dst)
s = pd.Series(off, index=t)
print('kaydirilan mum', int((off != 0).sum()), 'toplam', len(t))
print(s.groupby(t.to_period('Q')).agg(lambda x: f"{(x == 0).mean():.2f}/{(x == 2).mean():.2f}/{(x == 3).mean():.2f}").to_string())
