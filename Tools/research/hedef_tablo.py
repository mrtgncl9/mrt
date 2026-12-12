"""Istek (12 Aralik 2026): "Gunluk cok kazansin da". Surum 23 (altin, gunde tek islem, risk 197 $, stop %0.15)
gunluk hedef +50 .. +1000 $: hedefe ulasan gun, 200 $ giden gun, ortalama gun. Spread %0.01, her sabah 200 $.
Teori (adil oyun): hedef sansi ~ 197 / (197 + hedef)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import altin_400 as A
from altin_kisa import one

if __name__ == '__main__':
    for tg in (50, 100, 200, 400, 600, 1000):
        R = [x for di in range(len(A.days)) if (x := one(di, 0.0015, 0.0001, float(tg))) is not None]
        g = np.array([r[0] if isinstance(r, tuple) else r for r in R])
        print(f"hedef +{tg:4d} $ | ulasan gun %{100 * (g >= tg - 1).mean():4.1f} (teori %{100 * 197 / (197 + tg):4.1f}) | "
              f"200 $ giden %{100 * (g <= -190).mean():4.1f} | ortalama gun {g.mean():+6.1f} $ | {len(g)} gun", flush=True)
