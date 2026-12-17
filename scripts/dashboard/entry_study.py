"""Descriptive look at first chain entries: proximity stores around the entry month, against municipalities
that never had a chain store. Raw means only; no controls, no inference. Writes entry_study.csv and prints."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd


def _guard(path, overwrite):
    """Results are never overwritten silently: a new run goes in a new dated folder (scripts/new_run.py)."""
    p = Path(path)
    if p.exists() and any(p.iterdir()) and not overwrite:
        sys.exit(f"{p} already has files. Start a new run folder with scripts/new_run.py, or pass --overwrite.")

# Run from the project root:
#   python scripts/dashboard/entry_study.py results/<run folder> [--overwrite]
# Reads <run>/panel_monthly; writes <run>/entry_study and <run>/dashboard_data/entry_study.csv.
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("run")
ap.add_argument("--overwrite", action="store_true")
args = ap.parse_args()
RUN = Path(args.run)
PANEL = RUN / "panel_monthly"
OUT = RUN / "entry_study"
_guard(OUT, args.overwrite)
OUT.mkdir(parents=True, exist_ok=True)
SUPER = {"Supermarkets", "Hypermarkets"}

parts = sorted(PANEL.glob("snapshot=*/panel.parquet"))
snaps = [p.parent.name.split("=")[1] for p in parts]
counts, chain_new = [], []
roots = None
for p in parts:
    d = pd.read_parquet(p, columns=["Full CNPJ", "Retail format", "IBGE municipality code"])
    n = d[d["Retail format"].isin(SUPER)]["Full CNPJ"].str[:8].value_counts()
    roots = n if roots is None else roots.combine(n, max, fill_value=0)
chain_roots = set(roots[roots >= 10].index)
for s, p in zip(snaps, parts):
    d = pd.read_parquet(p, columns=["Full CNPJ", "Retail format", "IBGE municipality code", "Activity start"])
    d["prox"] = d["Retail format"].isin(["Minimarkets", "Produce retailers"])
    d["chain"] = d["Full CNPJ"].str[:8].isin(chain_roots) & d["Retail format"].isin(SUPER)
    g = d.groupby("IBGE municipality code").agg(prox=("prox", "sum"), stores=("prox", "size"), chain=("chain", "sum"))
    g["snapshot"] = s
    counts.append(g.reset_index())
    c = d[d.chain][["Full CNPJ", "IBGE municipality code", "Activity start"]].assign(snapshot=s)
    chain_new.append(c)
M = pd.concat(counts)
M["t"] = M.snapshot.map({s: i for i, s in enumerate(snaps)})
pres = M[M.chain > 0].groupby("IBGE municipality code").t.min()
first_t = pres[pres > 0]                       # entered during the period
never = set(M["IBGE municipality code"]) - set(pres.index)

# Was the first chain store a new opening or an existing store that changed owner/registration?
C = pd.concat(chain_new)
rows = []
for code, t in first_t.items():
    s = snaps[t]
    st = C[(C["IBGE municipality code"] == code) & (C.snapshot == s)]
    start = pd.to_datetime(st["Activity start"]).min()
    rows.append({"ibge": code, "entry_snapshot": s, "t": t, "store_start": start,
                 "new_opening": bool(start >= pd.Timestamp(snaps[t - 1] + "-01") - pd.DateOffset(months=2))})
E = pd.DataFrame(rows)

# Event-time means of proximity stores, indexed to the month before entry, minus never-treated means
W = M.pivot_table(index="IBGE municipality code", columns="t", values="prox", fill_value=0)
ctrl = W.loc[W.index.isin(never)].mean()
ev = []
for r in E.itertuples():
    base_t = r.t - 1
    for k in range(-12, 13):
        tt = r.t + k
        if tt < 0 or tt >= len(snaps) or tt not in W.columns:
            continue
        y = W.at[r.ibge, tt] / max(W.at[r.ibge, base_t], 1) * 100
        c = ctrl[tt] / ctrl[base_t] * 100
        ev.append({"ibge": r.ibge, "k": k, "treated_index": y, "never_index": c, "new_opening": r.new_opening})
EV = pd.DataFrame(ev)
summ = EV.groupby("k").agg(municipalities=("ibge", "nunique"), treated_index=("treated_index", "mean"),
                          never_index=("never_index", "mean")).reset_index()
summ["difference"] = summ.treated_index - summ.never_index
summ_new = EV[EV.new_opening].groupby("k").agg(municipalities=("ibge", "nunique"), treated_index=("treated_index", "mean"),
                                               never_index=("never_index", "mean")).reset_index()
summ_new["difference"] = summ_new.treated_index - summ_new.never_index
summ.round(2).to_csv(OUT / "entry_study_all.csv", index=False)
summ_new.round(2).to_csv(OUT / "entry_study_new_openings.csv", index=False)
E.to_csv(OUT / "first_entries_detail.csv", index=False)
print("first entries:", len(E), "| new openings:", int(E.new_opening.sum()), "| never-treated municipalities:", len(never))
print("baseline proximity stores (median) treated:", float(np.median([W.at[r.ibge, r.t - 1] for r in E.itertuples()])),
      "never:", float(W.loc[W.index.isin(never)].iloc[:, 0].median()))
print(summ.round(2).to_string(index=False))
print("\nnew openings only"); print(summ_new.round(2).to_string(index=False))

# Combined file the dashboard reads
both = pd.concat([summ.round(2).assign(sample="All first entries"), summ_new.round(2).assign(sample="New openings only")])
both.insert(0, "key", both["sample"] + " | " + both.k.astype(str))
(RUN / "dashboard_data").mkdir(parents=True, exist_ok=True)
both.to_csv(RUN / "dashboard_data" / "entry_study.csv", index=False)
