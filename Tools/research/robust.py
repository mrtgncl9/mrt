import sys, itertools, numpy as np, pandas as pd
sys.path.insert(0,'.')
from engine import load, atr, run, stats
df=load('1h'); o,h,l,c=(df[k].values for k in 'ohlc'); A=atr(h,l,c,14); idx=df.index
P=[('TRAIN','2022-01-01','2024-07-01'),('VAL','2024-07-01','2025-09-01'),('TEST','2025-09-01','2026-12-01')]
def bb(n,kb,ksl,spread=0.0002,hold=0.0003,side='both',tpr=0.0):
    m=pd.Series(c).rolling(n).mean().values; sd=pd.Series(c).rolling(n).std().values
    sig=np.where(c>m+kb*sd,1,np.where((c<m-kb*sd)&(side=='both'),-1,0))
    ex=np.where(c<m,1,0)+np.where(c>m,-1,0)
    return run(o,h,l,c,sig.astype(np.int64),ex.astype(np.int64),ksl*A,0.0,A,tpr,0,spread,hold/24)
# 1) rastgele kontrol
rng=np.random.default_rng(1); pfs=[]
for k in range(200):
    sig=np.zeros(len(c),np.int64); pick=rng.random(len(c))<0.01; sig[pick]=rng.choice([-1,1],pick.sum())
    ex=np.zeros(len(c),np.int64); tr=run(o,h,l,c,sig,ex,1.5*A,0.0,A,0.0,24,0.0002,0.0003/24)
    s=stats(tr,idx,'2022-01-01','2027-01-01'); pfs.append(s['pf'])
print('RASTGELE sinyal PF: ort %.3f, %%95 ust %.3f, >1 olan %d/200'%(np.mean(pfs),np.percentile(pfs,95),sum(p>1 for p in pfs)))
# 2) komsu ayarlar
print('\nKOMSU AYARLAR (PF train/val/test), ksl=1.5')
for n in [30,40,50,60,80]:
    row=[]
    for kb in [2.0,2.25,2.5,2.75,3.0]:
        tr=bb(n,kb,1.5); row.append('/'.join('%.2f'%stats(tr,idx,a,b)['pf'] for _,a,b in P))
    print('n=%d '%n+'  '.join(f'kb{kb}:{r}' for kb,r in zip([2.0,2.25,2.5,2.75,3.0],row)))
print('\nSTOP CARPANI (n=50,kb=2.5)')
for ksl in [1.0,1.25,1.5,2.0,2.5,3.0]:
    tr=bb(50,2.5,ksl); print(ksl,[ (nm,stats(tr,idx,a,b)) for nm,a,b in P])
print('\nMALIYET STRES (n=50,kb=2.5,ksl=1.5)')
for sp,hd in [(0.0002,0.0003),(0.0004,0.0003),(0.0006,0.0005),(0.0004,0.001),(0.0008,0.001)]:
    tr=bb(50,2.5,1.5,sp,hd); print('spread %.2f%% swap/gun %.2f%%'%(sp*100,hd*100),[(nm,stats(tr,idx,a,b)['pf'],stats(tr,idx,a,b)['totR']) for nm,a,b in P])
print('\nYILLIK (n=50,kb=2.5,ksl=1.5)')
tr=bb(50,2.5,1.5)
for y in range(2022,2027): print(y, stats(tr,idx,f'{y}-01-01',f'{y+1}-01-01'))
print('\nSADECE LONG / SADECE SHORT')
tr=bb(50,2.5,1.5,side='long'); print('long ',stats(tr,idx,'2022-01-01','2027-01-01'))
m=pd.Series(c).rolling(50).mean().values; sd=pd.Series(c).rolling(50).std().values
sig=np.where(c<m-2.5*sd,-1,0).astype(np.int64); ex=(np.where(c>m,-1,0)).astype(np.int64)
tr=run(o,h,l,c,sig,ex,1.5*A,0.0,A,0.0,0,0.0002,0.0003/24); print('short',stats(tr,idx,'2022-01-01','2027-01-01'))
