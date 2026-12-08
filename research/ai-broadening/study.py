import pandas as pd, numpy as np, json, sys
rng=np.random.default_rng(7)
c=pd.read_pickle(sys.argv[1]); lr=np.log(c).diff()
out={}
# sigma known at t-1: 20d stdev of log returns, shifted
sig=lr.rolling(20).std().shift(1); z=lr/sig
# ---------- Test 1: broadening now
ratios={'RSP/SPY':('RSP','SPY'),'DIA/QQQ':('DIA','QQQ'),'IWM/QQQ':('IWM','QQQ'),'XLP/QQQ':('XLP','QQQ'),'XLU/QQQ':('XLU','QQQ')}
t1={}
for k,(a,b) in ratios.items():
    lratio=np.log(c[a]/c[b]).loc['2015':]
    row={}
    for h in (20,60):
        ch=lratio.diff(h); row[f'chg{h}d_%']=round(100*ch.iloc[-1],2); row[f'pctile{h}d']=round(100*(ch.dropna()<ch.iloc[-1]).mean(),1)
    t1[k]=row
for s in ('XLP','XLU','RSP'):
    cr=lr['QQQ'].rolling(60).corr(lr[s]).loc['2015':]
    t1[f'corr60 QQQ~{s}']={'now':round(cr.iloc[-1],2),'pctile':round(100*(cr.dropna()<cr.iloc[-1]).mean(),1),'median_2015+':round(cr.median(),2),'3m_ago':round(cr.iloc[-64],2)}
out['test1']=t1
# ---------- Test 2: QQQ drops and recovery
q=c['QQQ']; zq=z['QQQ']
now_start=q.index[-63]; prior=(q.index[-63-504],q.index[-64])
def recov(window):
    days=zq[(zq<=-2)].loc[window[0]:window[1]].index
    res=[]
    for d in days:
        i=q.index.get_loc(d); pre=q.iloc[i-1]
        r={}
        for h in (5,10):
            fut=q.iloc[i+1:i+1+h]
            r[h]= None if len(fut)<h and not (fut>=pre).any() else bool((fut>=pre).any())
        res.append(r)
    n=len(res); f=lambda h:[x[h] for x in res if x[h] is not None]
    return {'n_2sig_down_days':n,'recov5_%':round(100*np.mean(f(5)),0) if f(5) else None,'n5':len(f(5)),'recov10_%':round(100*np.mean(f(10)),0) if f(10) else None,'n10':len(f(10))}
t2={'now (last 63d)':recov((now_start,q.index[-1])),'prior 2y':recov(prior)}
for lab,(a,b) in {'now (last 63d)':(now_start,q.index[-1]),'prior 2y':prior}.items():
    s=lr['QQQ'].loc[a:b]; t2[lab].update({'share_down_days_%':round(100*(s<0).mean(),0),'mean_daily_%':round(100*s.mean(),3),'ann_vol_%':round(100*s.std()*np.sqrt(252),1)})
t2['QQQ_drawdown_from_high_%']=round(100*(q.iloc[-1]/q.loc['2026'].max()-1),1)
# news days: FOMC decision days + NVDA earnings reaction days (next session)
fomc=['2024-01-31','2024-03-20','2024-05-01','2024-06-12','2024-07-31','2024-09-18','2024-11-07','2024-12-18','2025-01-29','2025-03-19','2025-05-07','2025-06-18','2025-07-30','2025-09-17','2025-10-29','2025-12-10','2026-01-28','2026-03-18','2026-04-29','2026-06-17','2026-07-29','2026-09-16','2026-10-28']
nvda=['2024-02-22','2024-05-23','2024-08-29','2024-11-21','2025-02-27','2025-05-29','2025-08-28','2025-11-20','2026-02-26','2026-05-21','2026-08-27','2026-11-20']
nd=[]
for d in fomc+nvda:
    d=pd.Timestamp(d)
    if d in zq.index: nd.append({'date':str(d.date()),'type':'FOMC' if str(d.date()) in fomc else 'NVDA earn','qqq_%':round(100*lr['QQQ'][d],2),'z':round(zq[d],2),'recent':d>=now_start})
nd=pd.DataFrame(nd); t2['news_days']=nd.sort_values('date').to_dict('records')
t2['news_summary']={k:{'n':len(g),'mean_z':round(g.z.mean(),2),'share_down_%':round(100*(g.z<0).mean(),0)} for k,g in nd.groupby('recent')}
out['test2']=t2
# ---------- Test 3: event study
L=lr.loc['2015':]; Z=z.loc['2015':]
cond=(Z['NVDA']<=-2)&(L['KO']>0)
ctrl=(Z['NVDA']<=-2)&(L['KO']<=0)
def merge(mask,gap=10):
    idx=list(mask[mask].index); keep=[]; last=None
    pos={d:i for i,d in enumerate(L.index)}
    for d in idx:
        if last is None or pos[d]-pos[last]>gap: keep.append(d)
        last=d  # cluster continues while events keep arriving
    return keep
ev=merge(cond); cv=merge(ctrl)
lrat={k:np.log(c[a]/c[b]) for k,(a,b) in {'RSP/QQQ':('RSP','QQQ'),'XLP/QQQ':('XLP','QQQ'),'QQQ':('QQQ','QQQ')}.items()}
lrat['QQQ']=np.log(c['QQQ'])
def fwd(series,h,lag=0):
    return (series.shift(-h-lag)-series.shift(-lag))
t3={'raw_event_days':int(cond.sum()),'distinct_events':len(ev),'control_raw':int(ctrl.sum()),'control_distinct':len(cv),'last_event':str(ev[-1].date()),'events':[str(d.date()) for d in ev]}
res={}
allidx=L.index
for k,s in lrat.items():
    for h in (5,20,60):
      for lag in (0,1):
        f=fwd(s,h,lag).loc['2015':]
        fe=f.reindex(ev).dropna(); fc=f.reindex(cv).dropna(); fa=f.dropna()
        # bootstrap: random dates, same count -> null distribution of mean
        null=np.array([fa.sample(len(fe),random_state=int(rng.integers(1e9))).mean() for _ in range(4000)])
        p=(np.abs(null-fa.mean())>=abs(fe.mean()-fa.mean())).mean()
        bs=np.array([fe.sample(len(fe),replace=True,random_state=int(rng.integers(1e9))).mean() for _ in range(4000)])
        sub={}
        for lab,(a,b) in {'2015-19':('2015','2019'),'2020-22':('2020','2022'),'2023-26':('2023','2026')}.items():
            x=fe.loc[a:b]; y=fa.loc[a:b]; sub[lab]={'n':len(x),'ev_%':round(100*x.mean(),2) if len(x) else None,'all_%':round(100*y.mean(),2)}
        res[f'{k} {h}d lag{lag}']={'n':len(fe),'event_mean_%':round(100*fe.mean(),2),'ci95_%':[round(100*np.percentile(bs,2.5),2),round(100*np.percentile(bs,97.5),2)],'event_hit_%':round(100*(fe>0).mean(),0),'all_days_mean_%':round(100*fa.mean(),2),'all_hit_%':round(100*(fa>0).mean(),0),'control_mean_%':round(100*fc.mean(),2),'control_n':len(fc),'control_hit_%':round(100*(fc>0).mean(),0),'p_vs_random':round(p,3),'subperiods':sub}
t3['results']=res
out['test3']=t3
print(json.dumps(out,indent=1,default=str))
