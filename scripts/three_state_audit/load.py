# Three-state (SP, MG, RJ) audit of CNPJ_Analysis.xlsx, Dec 16 2026. Run from the project root:
#   python scripts/three_state_audit/load.py
import openpyxl, pandas as pd, time, os
os.makedirs("results/three_state_audit/work", exist_ok=True)
t=time.time()
wb=openpyxl.load_workbook('raw_data/cnpj_three_state_extract/CNPJ_Analysis.xlsx',read_only=True)
ws=wb['Retail establishments']
rows=ws.iter_rows(values_only=True)
hdr=next(rows)
df=pd.DataFrame(list(rows),columns=hdr)
print(df.shape, time.time()-t)
for c in df.columns:
    if df[c].dtype==object and c not in ('Snapshot month','Activity start','Next status effective date','Deregistration date'):
        df[c]=df[c].astype('string')
df.to_pickle('results/three_state_audit/work/est.pkl')
print(df.dtypes)
