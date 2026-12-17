"""Turn the scraper's summary tables into the national dashboard's datasets."""
import json, sys, zipfile, io
from pathlib import Path
import pandas as pd
import numpy as np


def _guard(path, overwrite):
    """Results are never overwritten silently: a new run goes in a new dated folder (scripts/new_run.py)."""
    p = Path(path)
    if p.exists() and any(p.iterdir()) and not overwrite:
        sys.exit(f"{p} already has files. Start a new run folder with scripts/new_run.py, or pass --overwrite.")

# Run from the project root:
#   python scripts/dashboard/prep.py results/<run folder> [--overwrite]
# Reads <run>/summary_tables and raw_data/reference (read-only); writes <run>/dashboard_data.
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("run", help="run folder, e.g. results/2026-12-17_national-monthly_v1")
ap.add_argument("--overwrite", action="store_true")
args = ap.parse_args()
RUN = Path(args.run)
S = RUN / "summary_tables"
RAW = Path("raw_data/reference/receita_dictionaries")
GEO = Path("raw_data/reference/geo")
OUT = RUN / "dashboard_data"
_guard(OUT, args.overwrite)
OUT.mkdir(parents=True, exist_ok=True)
F = ["Minimarkets", "Produce retailers", "Supermarkets", "Hypermarkets", "Convenience"]

st = pd.read_csv(S / "stocks_uf.csv")
snaps = sorted(st.snapshot.unique()); first, last = snaps[0], snaps[-1]
nat = st.groupby(["snapshot", "Retail format"]).stores.sum().reset_index().rename(columns={"Retail format": "format"})
base = nat[nat.snapshot == first].set_index("format").stores
nat["index"] = (nat.stores / nat.format.map(base) * 100).round(2)
nat.to_csv(OUT / "nat_stocks.csv", index=False)

fl = pd.read_csv(S / "flows_uf.csv").rename(columns={"Retail format": "format"})
g = fl.groupby(["transition", "format", "component"]).stores.sum().reset_index()
ss = fl.drop_duplicates(["transition", "State (UF)", "format"]).groupby(["transition", "format"]).stock_start.sum()
g["stock_start"] = g.set_index(["transition", "format"]).index.map(ss)
g["month"] = g.transition.str[-7:]
g.to_csv(OUT / "nat_flows.csv", index=False)

u = st.rename(columns={"Retail format": "format", "State (UF)": "uf"})
a = u[u.snapshot == first].groupby("uf").stores.sum(); b = u[u.snapshot == last].groupby("uf").stores.sum()
fa = u[(u.snapshot == first) & u.format.isin(F[:2])].groupby("uf").stores.sum()
fb = u[(u.snapshot == last) & u.format.isin(F[:2])].groupby("uf").stores.sum()
ufc = pd.DataFrame({"stores_first": a, "stores_last": b, "proximity_first": fa, "proximity_last": fb}).fillna(0).astype(int)
ufc["chg_pct"] = ((ufc.stores_last / ufc.stores_first - 1) * 100).round(2)
ufc["proximity_chg_pct"] = ((ufc.proximity_last / ufc.proximity_first - 1) * 100).round(2)
ufc = ufc.reset_index().sort_values("chg_pct")
ufc = ufc[ufc.uf != "EX"]                      # establishments registered abroad
ufc.to_csv(OUT / "uf_change.csv", index=False)

pr = pd.read_csv(S / "profiles_uf.csv").rename(columns={"Retail format": "format"})
p = pr.groupby(["snapshot", "format", "profile"]).stores.sum().reset_index()
p["share_pct"] = (p.stores / p.groupby(["snapshot", "format"]).stores.transform("sum") * 100).round(2)
p.to_csv(OUT / "nat_profiles.csv", index=False)

er = pd.read_csv(S / "profile_exit_rates.csv").rename(columns={"Retail format": "format"})
er.insert(0, "key", er.format + " | " + er.profile); er.to_csv(OUT / "profile_exit_rates.csv", index=False)

labels = {}
for z in sorted(RAW.glob("*/Cnaes.zip")):
    with zipfile.ZipFile(z) as zz:
        txt = zz.read(zz.infolist()[0]).decode("latin1")
    for line in txt.splitlines():
        c, _, d = line.partition(";"); labels[c.strip('"')] = d.strip('"')
top = pd.read_csv(S / "top_secondary.csv", dtype={"code": str}).rename(columns={"Retail format": "format"})
top["activity"] = top.code.map(labels).fillna("")
top.insert(0, "key", top.format + " | " + top.code); top.to_csv(OUT / "top_secondary.csv", index=False)

ch = pd.read_csv(S / "chains.csv"); ch.to_csv(OUT / "chains.csv", index=False)

fe = pd.read_csv(S / "first_chain_entry.csv", dtype={"IBGE municipality code": str})
ent = fe[fe.group == "First chain entry"].groupby("first_chain_snapshot").size().reindex(snaps[1:], fill_value=0)
ent = ent.rename("first_entries").reset_index().rename(columns={"first_chain_snapshot": "snapshot", "index": "snapshot"})
ent["cumulative"] = ent.first_entries.cumsum(); ent.to_csv(OUT / "first_entries.csv", index=False)

mu = pd.read_csv(S / "municipality.csv", dtype={"IBGE municipality code": str})
fmt_cols = [c for c in F if c in mu.columns]
mu["total"] = mu[fmt_cols].sum(1); mu["proximity"] = mu[[c for c in F[:2] if c in mu]].sum(1)
A = mu[mu.snapshot == first].set_index("IBGE municipality code"); B = mu[mu.snapshot == last].set_index("IBGE municipality code")
grp_size = []
tg = fe.set_index("IBGE municipality code")
tgsum = tg.join(A[["total"]]).groupby("group").agg(municipalities=("group", "size"), median_stores_first=("total", "median"), stores_first=("total", "sum")).reset_index()
tgsum.to_csv(OUT / "treat_groups.csv", index=False)

geo = json.load(open(GEO / "br_municipalities.json"))
rows = []
for r in geo["rows"]:
    c = r["ibge_code"]
    if c not in A.index and c not in B.index:
        continue
    a_ = A.loc[c] if c in A.index else None; b_ = B.loc[c] if c in B.index else None
    tf = int(a_["total"]) if a_ is not None else 0; tl = int(b_["total"]) if b_ is not None else 0
    pf = int(a_["proximity"]) if a_ is not None else 0; pl = int(b_["proximity"]) if b_ is not None else 0
    src = b_ if b_ is not None else a_
    rows.append({"ibge_code": c, "municipality": src["Municipality"], "uf": src["State (UF)"],
                 "group": tg.group.get(c, "No chain store"), "first_chain": tg.first_chain_snapshot.get(c) if pd.notna(tg.first_chain_snapshot.get(c)) else None,
                 "total_first": tf, "total_last": tl, "chg_pct": round((tl / tf - 1) * 100, 1) if tf else None,
                 "proximity_first": pf, "proximity_last": pl, "proximity_chg_pct": round((pl / pf - 1) * 100, 1) if pf else None,
                 "chain_stores_last": int(b_["chain_stores"]) if b_ is not None else 0, "d": r["d"]})
json.dump({"rows": rows, "meta": geo["meta"]}, open(OUT / "map_munis.json", "w"), ensure_ascii=False)
import shutil; shutil.copy(GEO / "br_states.json", OUT / "map_states.json")
pd.DataFrame([{"first": first, "last": last, "snapshots": len(snaps)}]).to_csv(OUT / "span.csv", index=False)
print("first", first, "last", last, "snapshots", len(snaps), "map rows", len(rows))
