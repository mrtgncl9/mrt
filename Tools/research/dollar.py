import sys, numpy as np, pandas as pd
sys.path.insert(0,'.')
from engine import load, run, stats
df=load('1h'); o,h,l,c=(df[k].values for k in 'ohlc'); idx=df.index
pc=np.roll(c,1); pc[0]=c[0]; trr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))
A=pd.Series(trr).rolling(14).mean().values   # MT5 iATR = SMA(TR)
A=np.nan_to_num(A)
def go(n=50,kb=2.5,ksl=1.5,sp=0.0002,hd=0.0003):
    m=pd.Series(c).rolling(n).mean().values; sd=pd.Series(c).rolling(n).std(ddof=0).values  # MT5 iBands
    sig=np.where(c>m+kb*sd,1,np.where(c<m-kb*sd,-1,0)); ex=np.where(c<m,1,0)+np.where(c>m,-1,0)
    return run(o,h,l,c,sig.astype(np.int64),ex.astype(np.int64),ksl*A,0.0,A,0.0,0,sp,hd/24)
tr=go()
P=[('TRAIN','2022-01-01','2024-07-01'),('VAL','2024-07-01','2025-09-01'),('TEST','2025-09-01','2026-12-01')]
for nm,a,b in P: print(nm, stats(tr,idx,a,b))
ent=tr[:,0].astype(int)
stop_usd=1.5*A[ent-1]  # stop mesafesi $ (1 BTC icin)
print('stop mesafesi $ (son 12 ay) medyan %.0f, %%90 %.0f'%(np.median(stop_usd[idx[ent]>='2025-12-01']),np.percentile(stop_usd[idx[ent]>='2025-12-01'],90)))
# dolar simulasyonu: lot = bakiye*risk/stop, min 0.01, adim 0.01; risk min lotta MaxRisk'i asarsa islem atlanir
def sim(start, bal0, risk, maxrisk):
    bal=bal0; peak=bal0; mdd=0; n=0; skip=0
    for k in range(len(tr)):
        if idx[ent[k]]<pd.Timestamp(start): continue
        sd=stop_usd[k]; lot=np.floor(bal*risk/sd/0.01)*0.01
        if lot<0.01:
            if 0.01*sd/bal>maxrisk: skip+=1; continue
            lot=0.01
        pnl=tr[k,3]*sd*lot  # R * risk$
        bal+=pnl; n+=1; peak=max(peak,bal); mdd=max(mdd,(peak-bal)/peak)
        if bal<=0: return dict(start=start,final=0,mdd=100,n=n,skip=skip)
    return dict(start=start,final=round(bal,0),mdd=round(100*mdd,1),n=n,skip=skip)
for bal0 in [156,500,1000]:
  for risk,maxr in [(0.01,0.05),(0.02,0.06)]:
    print(f'\nBAKIYE {bal0}$  risk %{risk*100:.0f} (min lotta max %{maxr*100:.0f})')
    for st in ['2022-01-01','2023-01-01','2024-01-01','2025-01-01','2025-09-01','2026-01-01']:
        print('  ',sim(st,bal0,risk,maxr))
