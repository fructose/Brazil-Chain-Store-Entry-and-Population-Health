# Three-state (SP, MG, RJ) audit of CNPJ_Analysis.xlsx. Run from the project root, in this order:
#   load.py -> analysis.py -> cnae.py -> build_dash.py, each as:  python scripts/three_state_audit/build_dash.py results/<run folder>
# Reads raw_data/ (read-only); writes only inside the run folder.
import os, sys
if len(sys.argv) < 2:
    sys.exit("usage: python scripts/three_state_audit/build_dash.py results/<run folder> [--overwrite]")
RUN = sys.argv[1].rstrip("/")
import json, math, pandas as pd, numpy as np
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
P=pd.read_csv(f'{RUN}/tables/municipality_year_panel.csv',dtype={'ibge_code':str})
w=P.pivot_table(index='ibge_code',columns='yr',values=['total','minimarkets','produce','chain_stores'])
m=P[P.yr==2023].set_index('ibge_code')[['municipality','uf','treat_group']]
m['total_2023']=w['total'][2023]; m['total_2026']=w['total'][2026]
m['fresh_2023']=w['minimarkets'][2023]+w['produce'][2023]; m['fresh_2026']=w['minimarkets'][2026]+w['produce'][2026]
m['chg_total_pct']=((m.total_2026/m.total_2023-1)*100).round(1)
m['chg_fresh_pct']=((m.fresh_2026/m.fresh_2023.replace(0,np.nan)-1)*100).round(1)
m['chain_stores_2026']=w['chain_stores'][2026].astype(int)
# projection
lon0,lat0=-46.5,-19.8; k=math.cos(math.radians(lat0))
feats=[]
for u in ['31','33','35']: feats+=json.load(open(f'raw_data/reference/geo/mun{u}.json'))['features']
xs=[];geoms={}
for f in feats:
    g=shape(f['geometry']).buffer(0).simplify(0.012,preserve_topology=True).buffer(0)
    geoms[f['properties']['id']]=g
import shapely
b=np.array([g.bounds for g in geoms.values()]); allb=(b[:,0].min(),b[:,1].min(),b[:,2].max(),b[:,3].max())
minx,miny,maxx,maxy=allb
W=1000; S=W/((maxx-minx)*k); H=round((maxy-miny)*S)
def proj(x,y): return ((x-minx)*k*S, (maxy-y)*S)
def path(g):
    polys=[g] if g.geom_type=='Polygon' else list(g.geoms)
    out=[]
    for p in polys:
        for ring in [p.exterior]+list(p.interiors):
            pts=[proj(x,y) for x,y in ring.coords]
            out.append('M'+'L'.join(f'{a:.1f},{b:.1f}' for a,b in pts)+'Z')
    return ''.join(out)
rows=[]
for code,g in geoms.items():
    if code not in m.index: print('no data',code); continue
    r=m.loc[code]
    rows.append({'ibge_code':code,'municipality':r.municipality,'uf':r.uf,'treat_group':r.treat_group,
      'total_2023':int(r.total_2023),'total_2026':int(r.total_2026),'chg_total_pct':float(r.chg_total_pct),
      'fresh_2023':int(r.fresh_2023),'fresh_2026':int(r.fresh_2026),'chg_fresh_pct':None if pd.isna(r.chg_fresh_pct) else float(r.chg_fresh_pct),
      'chain_stores_2026':int(r.chain_stores_2026),'d':path(g)})
print(len(rows),'W',W,'H',H)
states=[]
for u,uf in [('31','MG'),('33','RJ'),('35','SP')]:
    gs=[geoms[f['properties']['id']] for f in json.load(open(f'raw_data/reference/geo/mun{u}.json'))['features']]
    states.append({'uf':uf,'d':path(unary_union([x.buffer(0.002) for x in gs]).buffer(-0.002).simplify(0.02))})
json.dump({'rows':rows,'meta':[{'label':'Projection','value':f'equirectangular, cos({lat0}) scaling, viewBox 0 0 {W} {H}'},{'label':'Boundaries','value':'tbrugz/geodata-br (IBGE municipal meshes), simplified 0.012 deg'}]},open(f'{RUN}/dashboard_data/map_municipalities.json','w'))
json.dump(states,open(f'{RUN}/dashboard_data/map_states.json','w'))
print('map size MB',round(len(open(f'{RUN}/dashboard_data/map_municipalities.json').read())/1e6,2))
# stocks long
st=pd.read_csv(f'{RUN}/tables/stocks_state_format_year.csv')
st=st.rename(columns={'State (UF)':'uf','Retail format':'format'})
st.to_csv(f'{RUN}/dashboard_data/stocks.csv',index=False)
# flows long
fl=pd.read_csv(f'{RUN}/tables/flows_format_period.csv')
comp={'exit_inapta':'Exit: declared inapta (unfit)','exit_baixada':'Exit: deregistered (baixada)','exit_reclassified_out':'Exit: switched to non-food activity','exit_suspensa_nula':'Exit: suspended or void','exit_other':'Exit: other',
      'entry_new_start':'Entry: opened within the year','entry_older_reappear':'Entry: older CNPJ reappearing'}
L=fl.melt(id_vars=['period','format','stock_start'],value_vars=list(comp),var_name='k',value_name='n')
L['component']=L.k.map(comp); L['kind']=np.where(L.k.str.startswith('exit'),'exit','entry')
L[['period','format','kind','component','n','stock_start']].to_csv(f'{RUN}/dashboard_data/flows.csv',index=False)
pd.read_csv(f'{RUN}/tables/chain_share_year.csv').to_csv(f'{RUN}/dashboard_data/chain_share.csv',index=False)
# treatment groups
tg=m.groupby('treat_group').agg(municipalities=('uf','size'),median_stores_2023=('total_2023','median'),stores_2023=('total_2023','sum')).reset_index()
order={'never (2023-26)':0,'already in 2023':1,'first entry 2024':2,'first entry 2025':3,'first entry 2026':4}
tg['o']=tg.treat_group.map(order); tg=tg.sort_values('o').drop(columns='o')
tg.to_csv(f'{RUN}/dashboard_data/treat_groups.csv',index=False); print(tg)
# outliers
o=m[m.total_2023>=30].copy()
o=pd.concat([o.nsmallest(8,'chg_total_pct'),o.nlargest(8,'chg_total_pct')]).reset_index()
o[['ibge_code','municipality','uf','total_2023','total_2026','chg_total_pct','treat_group']].to_csv(f'{RUN}/dashboard_data/outliers.csv',index=False)
P.to_csv(f'{RUN}/dashboard_data/municipality_year_panel.csv',index=False)
