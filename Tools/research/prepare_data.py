"""Binance 1m BTCUSDT aylik zip'lerini (data.binance.vision/data/spot/monthly/klines/BTCUSDT/1m/)
tek dosyada birlestirir. Kullanim: python3 prepare_data.py "klasor/*.zip"  -> btc1m.pkl"""
import sys, glob, numpy as np, pandas as pd
parts = [pd.read_csv(f, header=None, usecols=[0, 1, 2, 3, 4]) for f in sorted(glob.glob(sys.argv[1]))]
df = pd.concat(parts); t = df[0].values.astype(np.int64); t = np.where(t > 1e14, t // 1000, t)
df[0] = pd.to_datetime(t, unit='ms'); df.columns = ['t', 'o', 'h', 'l', 'c']
df.drop_duplicates('t').set_index('t').sort_index().to_pickle('btc1m.pkl')
