import sys, numpy as np, pandas as pd
sys.path.insert(0,'.')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from engine import load, run
df=load('1h'); o,h,l,c=(df[k].values for k in 'ohlc'); idx=df.index
pc=np.roll(c,1); pc[0]=c[0]; trr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))
A=np.nan_to_num(pd.Series(trr).rolling(14).mean().values)
m=pd.Series(c).rolling(50).mean().values; sd=pd.Series(c).rolling(50).std(ddof=0).values
sig=np.where(c>m+2.5*sd,1,np.where(c<m-2.5*sd,-1,0)); ex=np.where(c<m,1,0)+np.where(c>m,-1,0)
tr=run(o,h,l,c,sig.astype(np.int64),ex.astype(np.int64),1.5*A,0.0,A,0.0,0,0.0002,0.0003/24)
ent=tr[:,0].astype(int); xt=idx[tr[:,1].astype(int)]
bal=1000.0; eq=[bal]; ts=[idx[ent[0]]]; peak=bal; mdd=0
for k in range(len(tr)):
    sd_=1.5*A[ent[k]-1]; lot=max(0.01,np.floor(bal*0.01/sd_/0.01)*0.01); bal+=tr[k,3]*sd_*lot; eq.append(bal); ts.append(xt[k])
    peak=max(peak,bal); mdd=max(mdd,1-bal/peak)
fig,ax=plt.subplots(2,1,figsize=(11,6.5),dpi=110,sharex=True,gridspec_kw={'height_ratios':[2,1]})
fig.patch.set_facecolor('#0d1018')
spans=[('2022-01-01','2024-07-01','Eğitim (ayar seçimi)','#1e2a44'),('2024-07-01','2025-09-01','Doğrulama','#2a2440'),('2025-09-01','2026-12-01','Son sınav','#1f3a2e')]
for a in ax:
    a.set_facecolor('#11151f')
    for s,e,lb,col in spans: a.axvspan(pd.Timestamp(s),pd.Timestamp(e),color=col,lw=0)
ax[0].plot(ts,eq,color='#26c88c',lw=1.6); ax[0].set_yscale('log')
ax[0].set_title('BTC Trend Breakout (H1) — 1000 $ başlangıç, işlem başı %1 risk, spread + swap dahil',color='w',fontsize=11)
ax[0].set_ylabel('Bakiye $ (log)',color='#9aa')
top=ax[0].get_ylim()[1]
for s,e,lb,col in spans: ax[0].text(pd.Timestamp(s)+pd.Timedelta(days=15),top*0.85,lb,color='#ccd',fontsize=9,va='top')
ax[1].plot(df.index,c,color='#5a96ff',lw=0.8); ax[1].set_ylabel('BTC $',color='#9aa')
for a in ax:
    a.tick_params(colors='#9aa'); [sp.set_color('#334') for sp in a.spines.values()]; a.grid(color='#222a38',lw=0.5)
plt.tight_layout(); plt.savefig('trend_equity.png',facecolor=fig.get_facecolor())
print('son bakiye',round(bal),'islem',len(tr),'max DD %',round(100*mdd,1))
