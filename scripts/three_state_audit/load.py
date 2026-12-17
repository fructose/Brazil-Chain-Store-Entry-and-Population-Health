# Three-state (SP, MG, RJ) audit of CNPJ_Analysis.xlsx. Run from the project root, in this order:
#   load.py -> analysis.py -> cnae.py -> build_dash.py, each as:  python scripts/three_state_audit/load.py results/<run folder>
# Reads raw_data/ (read-only); writes only inside the run folder.
import os, sys
if len(sys.argv) < 2:
    sys.exit("usage: python scripts/three_state_audit/load.py results/<run folder> [--overwrite]")
RUN = sys.argv[1].rstrip("/")
if os.path.exists(f"{RUN}/tables") and "--overwrite" not in sys.argv:
    sys.exit(f"{RUN} already has results. Start a new run folder with scripts/new_run.py, or pass --overwrite.")
os.makedirs(f"{RUN}/work", exist_ok=True); os.makedirs(f"{RUN}/tables", exist_ok=True); os.makedirs(f"{RUN}/dashboard_data", exist_ok=True)
import openpyxl, pandas as pd, time, os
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
df.to_pickle(f'{RUN}/work/est.pkl')
print(df.dtypes)
