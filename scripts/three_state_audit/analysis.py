# Three-state (SP, MG, RJ) audit of CNPJ_Analysis.xlsx. Run from the project root, in this order:
#   load.py -> analysis.py -> cnae.py -> build_dash.py, each as:  python scripts/three_state_audit/analysis.py results/<run folder>
# Reads raw_data/ (read-only); writes only inside the run folder.
import os, sys
if len(sys.argv) < 2:
    sys.exit("usage: python scripts/three_state_audit/analysis.py results/<run folder> [--overwrite]")
RUN = sys.argv[1].rstrip("/")
import pandas as pd, numpy as np, json
df=pd.read_pickle(f'{RUN}/work/est.pkl'); df['yr']=df['Snapshot month'].dt.year
df['root']=df['Full CNPJ'].str[:8]
F=['Minimarkets','Produce retailers','Supermarkets','Hypermarkets','Convenience']
YRS=[2023,2024,2025,2026]
out={}
# 1 stocks
st=df.groupby(['yr','State (UF)','Retail format']).size().rename('n').reset_index()
st.to_csv(f'{RUN}/tables/stocks_state_format_year.csv',index=False)
tot=df.groupby(['yr','Retail format']).size().unstack()
tot['All five formats']=tot.sum(1)
chg=(tot.loc[2026]/tot.loc[2023]-1)*100
out['stock_total']=tot.to_dict(); out['chg_2023_26']=chg.round(2).to_dict()
stu=df.groupby(['yr','State (UF)']).size().unstack()
out['state_chg']=((stu.loc[2026]/stu.loc[2023]-1)*100).round(2).to_dict()
# 2 flows
rows=[]
for y in YRS[:-1]:
    s=df[df.yr==y]; n=df[df.yr==y+1]
    nxt=set(n['Full CNPJ']); cur=set(s['Full CNPJ'])
    stay=s['Full CNPJ'].isin(nxt)
    st_=s['Next September status'].str[:2]
    ex=s[~stay]
    cat=np.select([ex['Next September status'].str.startswith('08'),ex['Next September status'].str.startswith('04'),
                   ex['Next September status'].str[:2].isin(['01','03']),ex['Next active retail format'].eq('Outside five formats')],
                  ['exit_baixada','exit_inapta','exit_suspensa_nula','exit_reclassified_out'],'exit_other')
    ex=ex.assign(c=cat)
    newr=n[~n['Full CNPJ'].isin(cur)]
    recent=newr['Activity start']>n['Snapshot month'].iloc[0]-pd.DateOffset(years=1)-pd.Timedelta(days=14)
    newr=newr.assign(c=np.where(recent,'entry_new_start','entry_older_reappear'))
    for f in F:
        r={'period':f'{y}-{y+1}','format':f,'stock_start':int((s['Retail format']==f).sum()),'stock_end':int((n['Retail format']==f).sum())}
        for k,v in ex[ex['Retail format']==f]['c'].value_counts().items(): r[k]=int(v)
        for k,v in newr[newr['Retail format']==f]['c'].value_counts().items(): r[k]=int(v)
        # format switches within five formats
        sw=s[stay&(s['Retail format']==f)].merge(n[['Full CNPJ','Retail format']],on='Full CNPJ',suffixes=('','_n'))
        r['switch_out_within5']=int((sw['Retail format_n']!=f).sum())
        sw2=n[n['Full CNPJ'].isin(cur)&(n['Retail format']==f)].merge(s[['Full CNPJ','Retail format']],on='Full CNPJ',suffixes=('','_p'))
        r['switch_in_within5']=int((sw2['Retail format_p']!=f).sum())
        rows.append(r)
fl=pd.DataFrame(rows).fillna(0)
for c in fl.columns[2:]: fl[c]=fl[c].astype(int)
fl['exits']=fl.filter(like='exit_').sum(1); fl['entries']=fl.filter(like='entry_').sum(1)
fl['exit_rate_%']=(fl.exits/fl.stock_start*100).round(1); fl['entry_rate_%']=(fl.entries/fl.stock_start*100).round(1)
fl.to_csv(f'{RUN}/tables/flows_format_period.csv',index=False)
print(fl.to_string())
# 3 chains: root with >=10 super/hyper establishments in the three states in any snapshot
sh=df[df['Retail format'].isin(['Supermarkets','Hypermarkets'])]
mx=sh.groupby(['root','yr']).size().groupby('root').max()
chain_roots=set(mx[mx>=10].index)
df['chain']=df.root.isin(chain_roots)&df['Retail format'].isin(['Supermarkets','Hypermarkets'])
out['n_chain_roots']=len(chain_roots)
cs=[]
for y in YRS:
    s=sh[sh.yr==y]; sz=s.groupby('root').size()
    single=s.root.map(sz).eq(1)
    cs.append({'yr':y,'super_hyper':len(s),'single_store_share_%':round(single.mean()*100,2),
               'chain_share_%':round(s.root.isin(chain_roots).mean()*100,2),'n_chain_stores':int(s.root.isin(chain_roots).sum())})
cs=pd.DataFrame(cs); print(cs); cs.to_csv(f'{RUN}/tables/chain_share_year.csv',index=False)
top=sh.groupby(['root','yr']).size().unstack(fill_value=0).sort_values(2026,ascending=False).head(15)
top.to_csv(f'{RUN}/tables/top_roots.csv'); print(top)
# 4 municipality panel
g=df.groupby(['IBGE municipality code','yr','Retail format']).size().unstack(fill_value=0).reindex(columns=F,fill_value=0)
g['total']=g.sum(1)
g['chain_stores']=df[df.chain].groupby(['IBGE municipality code','yr']).size()
g['chain_stores']=g['chain_stores'].fillna(0).astype(int)
g=g.reset_index()
idx=pd.MultiIndex.from_product([df['IBGE municipality code'].unique(),YRS],names=['IBGE municipality code','yr'])
g=g.set_index(['IBGE municipality code','yr']).reindex(idx,fill_value=0).reset_index()
names=df.groupby('IBGE municipality code')[['Municipality','State (UF)']].first()
g=g.merge(names,left_on='IBGE municipality code',right_index=True)
# first chain presence year
pres=g[g.chain_stores>0].groupby('IBGE municipality code').yr.min()
g['first_chain_year']=g['IBGE municipality code'].map(pres)
g['treat_group']=np.select([g.first_chain_year.isna(),g.first_chain_year==2023],['never (2023-26)','already in 2023'],'first entry '+g.first_chain_year.fillna(0).astype(int).astype(str))
# entries/exits per muni-year (flows into year)
ent=[];exi=[]
for y in YRS[1:]:
    p=df[df.yr==y-1]; n=df[df.yr==y]
    ex=p[~p['Full CNPJ'].isin(set(n['Full CNPJ']))].groupby('IBGE municipality code').size().rename('exits_since_prev')
    en=n[~n['Full CNPJ'].isin(set(p['Full CNPJ']))].groupby('IBGE municipality code').size().rename('entries_since_prev')
    t=pd.concat([ex,en],axis=1).fillna(0).astype(int); t['yr']=y; ent.append(t.reset_index())
fl_m=pd.concat(ent)
g=g.merge(fl_m,on=['IBGE municipality code','yr'],how='left')
cent=pd.read_csv('raw_data/reference/municipios_kelvins.csv',dtype={'codigo_ibge':str})
g=g.merge(cent[['codigo_ibge','latitude','longitude','capital']],left_on='IBGE municipality code',right_on='codigo_ibge',how='left').drop(columns='codigo_ibge')
print('missing centroid',g.latitude.isna().sum())
g=g.rename(columns={'IBGE municipality code':'ibge_code','State (UF)':'uf','Municipality':'municipality','Minimarkets':'minimarkets','Produce retailers':'produce','Supermarkets':'supermarkets','Hypermarkets':'hypermarkets','Convenience':'convenience'})
g=g[['ibge_code','municipality','uf','yr','minimarkets','produce','supermarkets','hypermarkets','convenience','total','chain_stores','first_chain_year','treat_group','entries_since_prev','exits_since_prev','latitude','longitude','capital']]
g.to_csv(f'{RUN}/tables/municipality_year_panel.csv',index=False)
tg=g[g.yr==2023].treat_group.value_counts(); print(tg); out['treat_groups']=tg.to_dict()
# entries of chains: muni sizes
w=g.pivot_table(index='ibge_code',columns='yr',values='total')
c=g[g.yr==2023].set_index('ibge_code')
c['total26']=w[2026]; c['chg_pct']=(c['total26']/c['total']-1)*100
print(c.groupby('treat_group')[['total','minimarkets','produce','supermarkets']].median())
print('muni total 2023 quantiles',c.total.quantile([.1,.25,.5,.75,.9,.99]).to_dict())
big=c[c.total>=30].sort_values('chg_pct')
print(big[['municipality','uf','total','total26','chg_pct']].head(8)); print(big[['municipality','uf','total','total26','chg_pct']].tail(8))
print('zero-store munis', (w==0).sum().to_dict())
json.dump(out,open(f'{RUN}/tables/summary.json','w'),default=str,indent=1)
