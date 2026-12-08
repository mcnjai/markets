import pandas as pd, numpy as np, sys
c=pd.read_pickle(sys.argv[1]); lr=np.log(c).diff()
rng=np.random.default_rng(3)
out=[]
for W in (20,60):
    cr=lr['NVDA'].rolling(W).corr(lr['KO'])
    s=cr.loc['2015':]
    print(f'--- {W}d NVDA~KO corr: now {s.iloc[-1]:.2f}, median {s.median():.2f}, pctile {100*(s<s.iloc[-1]).mean():.1f}, min {s.min():.2f} on {s.idxmin().date()}')
    print('   last 6 months monthly:', s.loc['2026-06':].resample('ME').last().round(2).tolist())
    for thr in (-0.2,-0.3):
        below=s<thr
        # regime entry: crosses below thr after >=W days above
        ent=[]; last=None
        idx=list(s.index)
        for i in range(1,len(idx)):
            if below.iloc[i] and not below.iloc[i-1]:
                if last is None or i-last>W: ent.append(idx[i])
                last=i
            elif below.iloc[i]: last=i
        print(f'  thr {thr}: days below {int(below.sum())} ({100*below.mean():.1f}%), distinct entries {len(ent)}: {[d.date().isoformat() for d in ent]}')
        for nm,(a,b) in {'XLP/QQQ':('XLP','QQQ'),'RSP/QQQ':('RSP','QQQ')}.items():
            r=np.log(c[a]/c[b]); 
            for h in (20,60):
                f=(r.shift(-h-1)-r.shift(-1)).loc['2015':]; fa=f.dropna(); fe=f.reindex(ent).dropna()
                if len(fe)<2: continue
                null=np.array([fa.sample(len(fe),random_state=int(rng.integers(1e9))).mean() for _ in range(3000)])
                p=(np.abs(null-fa.mean())>=abs(fe.mean()-fa.mean())).mean()
                print(f'    {nm} {h}d: n={len(fe)} mean {100*fe.mean():.2f}% hit {100*(fe>0).mean():.0f}% | all days {100*fa.mean():.2f}% hit {100*(fa>0).mean():.0f}% | p={p:.2f} | each: {[round(100*x,1) for x in fe]}')
