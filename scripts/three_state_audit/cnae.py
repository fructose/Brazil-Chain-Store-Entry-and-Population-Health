# Three-state (SP, MG, RJ) audit of CNPJ_Analysis.xlsx. Run from the project root, in this order:
#   load.py -> analysis.py -> cnae.py -> build_dash.py, each as:  python scripts/three_state_audit/cnae.py results/<run folder>
# Reads raw_data/ (read-only); writes only inside the run folder.
import os, sys
if len(sys.argv) < 2:
    sys.exit("usage: python scripts/three_state_audit/cnae.py results/<run folder> [--overwrite]")
RUN = sys.argv[1].rstrip("/")
import pandas as pd, numpy as np, json
df=pd.read_pickle(f'{RUN}/work/est.pkl'); df['yr']=df['Snapshot month'].dt.year
codes=(df['Primary CNAE']+','+df['Secondary CNAEs'].fillna('')).str.replace(' ','')
FRESH={'4724500','4722901','4722902'}           # produce, butcher, fishmonger
STAPLE={'4721102','1091102','4721103'}          # bakery resale/own, dairy & cold cuts
UPF={'4723700','4721104','5611203','5611204','4729601'}  # beverages, sweets, snack bar, bar, tobacco
sets=codes.str.split(',').apply(lambda l:set(c for c in l if c))
prim=df['Primary CNAE']
df['nsec']=df['Secondary CNAEs'].fillna('').str.split(',').apply(lambda l:len([c for c in l if c.strip()]))
df['has_fresh']=[bool((s-{p})&FRESH) for s,p in zip(sets,prim)]
df['has_staple']=[bool((s-{p})&STAPLE) for s,p in zip(sets,prim)]
df['has_upf']=[bool((s-{p})&UPF) for s,p in zip(sets,prim)]
df['profile']=np.select([df.nsec==0, df.has_fresh&~df.has_upf, df.has_upf&~df.has_fresh, df.has_fresh&df.has_upf],
    ['No secondary codes','Fresh, no UPF-leaning','UPF-leaning, no fresh','Both fresh and UPF-leaning'],'Other secondary codes only')
P=['Fresh, no UPF-leaning','Both fresh and UPF-leaning','UPF-leaning, no fresh','Other secondary codes only','No secondary codes']
F=['Minimarkets','Produce retailers','Supermarkets','Hypermarkets','Convenience']
# 1 shares by format and year
sh=df.groupby(['Retail format','yr','profile']).size().rename('n').reset_index()
sh['share_pct']=(sh.n/sh.groupby(['Retail format','yr']).n.transform('sum')*100).round(2)
sh=sh.rename(columns={'Retail format':'format'}); sh.to_csv(f'{RUN}/dashboard_data/cnae_profile_share.csv',index=False)
print(sh[sh.yr.isin([2023,2026])&(sh.format=='Minimarkets')])
# 2 exit rates by profile (any exit, and baixada-only), pooled over 3 transitions
rows=[]
for y in [2023,2024,2025]:
    s=df[df.yr==y]; nxt=set(df.loc[df.yr==y+1,'Full CNPJ'])
    s=s.assign(exit=~s['Full CNPJ'].isin(nxt), baixa=s['Next September status'].str.startswith('08').fillna(False))
    rows.append(s[['Retail format','profile','exit','baixa']])
x=pd.concat(rows)
er=x.groupby(['Retail format','profile']).agg(n=('exit','size'),exit_rate_pct=('exit','mean'),baixada_rate_pct=('baixa','mean')).reset_index()
er['exit_rate_pct']=(er.exit_rate_pct*100).round(1); er['baixada_rate_pct']=(er.baixada_rate_pct*100).round(1)
er=er.rename(columns={'Retail format':'format'}); er.to_csv(f'{RUN}/dashboard_data/cnae_exit_rates.csv',index=False)
print(er[er.format.isin(['Minimarkets','Supermarkets','Produce retailers'])])
# 3 entrants vs exits profile (minimarkets): profile of new openings vs stock
# 4 top secondary codes per format (2026) with labels
lab=pd.read_excel('raw_data/cnpj_three_state_extract/CNPJ_Analysis.xlsx',sheet_name='Code dictionary',header=8,dtype=str)
lab=lab.set_index('CNAE code')
e=df[df.yr==2026].assign(sec=df['Secondary CNAEs'].fillna('').str.replace(' ','').str.split(',')).explode('sec')
e=e[e.sec.fillna('')!='']
top=[]
for f in F:
    n=(df[(df.yr==2026)&(df['Retail format']==f)]).shape[0]
    vc=e[e['Retail format']==f].sec.value_counts().head(10)
    for c,v in vc.items():
        g=lab['English gloss (selected)'].get(c); pt=lab['Official activity (Portuguese)'].get(c)
        grp='Fresh' if c in FRESH else 'Staple (bakery, dairy)' if c in STAPLE else 'UPF-leaning' if c in UPF else 'Non-food or other'
        top.append({'format':f,'cnae':c,'activity':g if isinstance(g,str) else pt,'group':grp,'share_pct':round(v/n*100,1)})
pd.DataFrame(top).to_csv(f'{RUN}/dashboard_data/cnae_top_secondary.csv',index=False)
# 5 stability & coverage
a=df[df.yr==2023].set_index('Full CNPJ')['Secondary CNAEs'].fillna('').apply(lambda s:tuple(sorted(c.strip() for c in s.split(',') if c.strip())))
b=df[df.yr==2026].set_index('Full CNPJ')['Secondary CNAEs'].fillna('').apply(lambda s:tuple(sorted(c.strip() for c in s.split(',') if c.strip())))
j=pd.concat([a,b],axis=1,join='inner')
print('changed',round((j.iloc[:,0]!=j.iloc[:,1]).mean()*100,1),'n',len(j))
print(df[df.yr==2026].groupby('Retail format').nsec.apply(lambda s:(s==0).mean()*100).round(1))
# 6 treated vs never: minimarket profile change 2023->2026 by treat group
pan=pd.read_csv(f'{RUN}/tables/municipality_year_panel.csv',dtype={'ibge_code':str})
tg=pan[pan.yr==2023].set_index('ibge_code').treat_group
m=df[df['Retail format']=='Minimarkets'].assign(tg=df['IBGE municipality code'].map(tg))
m['tgg']=np.where(m.tg.str.startswith('first entry'),'First chain entry 2024–26',m.tg.map({'never (2023-26)':'No chain store','already in 2023':'Chain store already in 2023'}))
c=m.groupby(['tgg','yr','profile']).size().unstack(fill_value=0)
c=c.loc[(slice(None),[2023,2026]),:]
c.to_csv(f'{RUN}/tables/minimarket_profile_by_treat.csv'); print(c)
