import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import plotly.graph_objects as go
from pathlib import Path
import json,time

def load(path):
    d=pd.read_csv(path)
    if not {'x','y','group','subset'}.issubset(d.columns): raise ValueError('CSV requires x, y, group, subset columns.')
    return d

def standardize(d):
    failures=0
    for c in ['x','y']:
        old=d[c].notna(); d[c]=pd.to_numeric(d[c],errors='coerce'); failures+=int((old & d[c].isna()).sum())
    return d,failures

def filter_data(d,subset):
    return d[d['subset'].astype(str)==subset].copy()

def clean(d):
    n=len(d); d=d.replace([np.inf,-np.inf],np.nan).dropna(subset=['x','y','group']); missing=n-len(d); n=len(d); d=d.drop_duplicates(); return d,missing,n-len(d)

def stats(d):
    result={}
    for c in ['x','y']:
        a=d[c].to_numpy(); q1,q3=np.percentile(a,[25,75]); iqr=q3-q1
        result[c]={'count':len(a),'mean':float(np.mean(a)),'median':float(np.median(a)),'std':float(np.std(a,ddof=1)),'variance':float(np.var(a,ddof=1)),'IQR':float(iqr),'skewness':float(d[c].skew()) if len(a)>2 and np.std(a)>0 else None,'outliers':int(((a<q1-1.5*iqr)|(a>q3+1.5*iqr)).sum())}
    return result

def visualize(d,out):
    for name in ['histogram','boxplot','scatter']:
        fig,ax=plt.subplots(figsize=(7,4));
        if name=='histogram': ax.hist(d.x,bins=20,color='#167d9a'); ax.set(xlabel='X (configured units)',ylabel='Count')
        elif name=='boxplot':
            groups=list(d.groupby('group')); ax.boxplot([g.y for _,g in groups]); ax.set_xticks(range(1,len(groups)+1),[str(k) for k,_ in groups]); ax.set_ylabel('Y (configured units)')
        else:
            for k,g in d.groupby('group'): ax.scatter(g.x,g.y,label=str(k),alpha=.65)
            ax.legend(); ax.set(xlabel='X (configured units)',ylabel='Y (configured units)')
        ax.set_title(name.title()); fig.tight_layout(); fig.savefig(out/(name+'.png')); plt.close(fig)
    steps=sorted(set(np.linspace(1,len(d),min(30,len(d)),dtype=int)))
    for name,c in [('progression','x'),('running_mean','y')]:
        values=d[c].to_numpy() if name=='progression' else d[c].expanding().mean().to_numpy()
        frames=[go.Frame(data=[go.Scatter(x=list(range(1,n+1)),y=values[:n])],name=str(n)) for n in steps]
        lo,hi=float(min(values)),float(max(values)); pad=max((hi-lo)*.05,1e-9)
        fig=go.Figure(data=frames[0].data,frames=frames); fig.update_layout(title=name.replace('_',' ').title(),xaxis=dict(title='Cumulative observation index (not time)',range=[1,max(2,len(d))]),yaxis=dict(title=c.upper()+' (configured units)',range=[lo-pad,hi+pad]),updatemenus=[dict(type='buttons',buttons=[dict(label='Play',method='animate',args=[None,{'frame':{'duration':250},'fromcurrent':True}]),dict(label='Pause',method='animate',args=[[None],{'mode':'immediate','frame':{'duration':0}}])])]); fig.write_html(out/(name+'.html'),include_plotlyjs=True,auto_play=False)

def run(path,out,subset):
    start=time.perf_counter(); d=load(path); total=len(d); d,fail=standardize(d); d=filter_data(d,subset); retained=len(d); d,missing,duplicates=clean(d)
    if len(d)<3 or d.group.nunique()<2 or min(d.groupby('group').size())<2: raise ValueError('Need at least two groups with two valid observations each.')
    out.mkdir(parents=True,exist_ok=True); s=stats(d); corr=float(d.x.corr(d.y)) if d.x.nunique()>1 and d.y.nunique()>1 else None
    groups={str(k):stats(g) for k,g in d.groupby('group')}; visualize(d,out); d.to_csv(out/'cleaned.csv',index=False)
    result=dict(total=total,retained=retained,missing=missing,duplicates=duplicates,failures=fail,count=len(d),subset=subset,stats=s,correlation=corr,groups=groups,seconds=round(time.perf_counter()-start,3),preview=d.head(15).to_dict('records'))
    (out/'results.json').write_text(json.dumps(result,indent=2)); return result
