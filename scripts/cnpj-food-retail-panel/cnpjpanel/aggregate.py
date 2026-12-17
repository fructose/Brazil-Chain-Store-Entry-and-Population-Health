"""Summarise the built panel into small tables for the dashboard (a few MB in all).

  python run.py aggregate [--frequency monthly]

Writes data/summary/<frequency>/:
  stocks_uf.csv              snapshot x state x format: stores
  flows_uf.csv               transition x state x format x component: entries and exits by cause
  profiles_uf.csv            snapshot x state x format x activity profile: stores
  profile_exit_rates.csv     format x profile: exit and deregistration rates, all transitions pooled
  top_secondary.csv          latest snapshot x format: ten most declared secondary CNAEs
  chains.csv                 snapshot: chain roots, chain share of super/hypermarkets, single-store share
  municipality.csv           municipality x selected snapshots: stores by format and profile, chain stores
  first_chain_entry.csv      municipality: first snapshot with a chain store, and treatment group
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from .build import column_names

log = logging.getLogger(__name__)

FRESH = {"4724500", "4722901", "4722902"}                       # produce, butcher, fishmonger
UPF = {"4723700", "4721104", "5611203", "5611204", "4729601"}   # beverages, sweets, snack bar, bar, tobacco
PROFILES = ["Fresh, no UPF-leaning", "Both fresh and UPF-leaning", "UPF-leaning, no fresh",
            "Other secondary codes only", "No secondary codes"]
SUPER = {"Supermarkets", "Hypermarkets"}


def profile(secondary: pd.Series, primary: pd.Series) -> pd.Series:
    sets = secondary.fillna("").str.replace(" ", "").str.split(",").map(lambda l: {c for c in l if c})
    sets = [s - {p} for s, p in zip(sets, primary)]
    fresh = np.array([bool(s & FRESH) for s in sets])
    upf = np.array([bool(s & UPF) for s in sets])
    none = np.array([not s for s in sets])
    choice = np.select([none, fresh & ~upf, upf & ~fresh, fresh & upf],
                       ["No secondary codes", "Fresh, no UPF-leaning", "UPF-leaning, no fresh", "Both fresh and UPF-leaning"],
                       "Other secondary codes only")
    return pd.Series(choice, index=secondary.index)


def aggregate(panel_dir: Path, out_dir: Path, frequency: str = "monthly", muni_snapshots: list[str] | None = None) -> None:
    C = column_names(frequency)
    (CNPJ, SNAP, PRIM, FMT, UF, MUN, IBGE, RFB, START, SEC, NST, ACT, NDATE, DEREG, NPRIM, NFMT, COUNTED) = C
    parts = sorted((panel_dir / frequency).glob("snapshot=*/panel.parquet"))
    if not parts:
        raise RuntimeError(f"no built panel in {panel_dir / frequency}")
    snaps = [p.parent.name.split("=")[1] for p in parts]
    out = out_dir / frequency
    out.mkdir(parents=True, exist_ok=True)
    muni_snaps = set(muni_snapshots or [snaps[0], snaps[-1]] + [s for s in snaps if s.endswith("-09")])

    # pass 1: chain roots = 10+ super/hypermarkets nationally in any snapshot
    roots = None
    for p in parts:
        d = pd.read_parquet(p, columns=[CNPJ, FMT])
        n = d[d[FMT].isin(SUPER)][CNPJ].str[:8].value_counts()
        roots = n if roots is None else roots.combine(n, max, fill_value=0)
    chain_roots = set(roots[roots >= 10].index)
    log.info("%s chain roots (10+ super/hypermarkets in some snapshot)", len(chain_roots))

    stocks, flows, profs, exits, chains, munis, presence = [], [], [], [], [], [], []
    prev = None
    for snap, p in zip(snaps, parts):
        d = pd.read_parquet(p)
        d["profile"] = profile(d[SEC], d[PRIM])
        d["root"] = d[CNPJ].str[:8]
        d["chain"] = d["root"].isin(chain_roots) & d[FMT].isin(SUPER)
        stocks.append(d.groupby([UF, FMT]).size().rename("stores").reset_index().assign(snapshot=snap))
        profs.append(d.groupby([UF, FMT, "profile"]).size().rename("stores").reset_index().assign(snapshot=snap))
        sh = d[d[FMT].isin(SUPER)]
        size = sh.groupby("root")[CNPJ].transform("size")
        chains.append({"snapshot": snap, "super_hyper": len(sh), "chain_stores": int(sh["chain"].sum()),
                       "chain_share_pct": round(sh["chain"].mean() * 100, 2),
                       "single_store_share_pct": round((size == 1).mean() * 100, 2),
                       "chain_roots_present": sh.loc[sh["chain"], "root"].nunique()})
        presence.append(d[d["chain"]].groupby(IBGE).size().rename(snap))
        if snap in muni_snaps:
            m = d.pivot_table(index=[IBGE, MUN, UF], columns=FMT, values=CNPJ, aggfunc="size", fill_value=0)
            mm = d[d[FMT] == "Minimarkets"].pivot_table(index=IBGE, columns="profile", values=CNPJ, aggfunc="size", fill_value=0)
            m = m.join(mm.add_prefix("Minimarkets: "), on=IBGE).fillna(0)
            m["chain_stores"] = d[d["chain"]].groupby(IBGE).size().reindex(m.index.get_level_values(0)).fillna(0).values
            munis.append(m.reset_index().assign(snapshot=snap))
        if prev is not None:
            psnap, pd_ = prev
            have_next = pd_[NST].notna()
            if have_next.any():
                x = pd_[have_next]
                gone = ~x[CNPJ].isin(set(d[CNPJ]))
                st = x[NST].str[:2]
                cause = np.select(
                    [st.eq("08"), st.eq("04"), st.isin(["01", "03"]), x[NFMT].eq("Outside five formats"),
                     x[NST].eq("Not in next release")],
                    ["Exit: deregistered (baixada)", "Exit: declared inapta (unfit)", "Exit: suspended or void",
                     "Exit: switched to non-food activity", "Exit: not in next release"], "Exit: other")
                e = x[gone].assign(component=cause[gone.values])
                ex = e.groupby([UF, FMT, "component"]).size().rename("stores").reset_index()
                new = d[~d[CNPJ].isin(set(pd_[CNPJ]))]
                cutoff = pd.Timestamp(f"{psnap}-01")
                opened = new[START] >= (cutoff if frequency == "monthly" else cutoff - pd.Timedelta(days=14))
                en = new.assign(component=np.where(opened, "Entry: opened since last release", "Entry: older CNPJ reappearing")) \
                        .groupby([UF, FMT, "component"]).size().rename("stores").reset_index()
                base = pd_.groupby([UF, FMT]).size().rename("stock_start").reset_index()
                f = pd.concat([ex, en]).merge(base, on=[UF, FMT], how="left")
                flows.append(f.assign(transition=f"{psnap} to {snap}"))
                xr = x.assign(exit=gone.values, dereg=st.eq("08").values)
                exits.append(xr.groupby([FMT, "profile"]).agg(store_periods=("exit", "size"), exits=("exit", "sum"),
                                                              deregistrations=("dereg", "sum")).reset_index())
        prev = (snap, d)
        log.info("%s summarised", snap)

    pd.concat(stocks).to_csv(out / "stocks_uf.csv", index=False)
    pd.concat(profs).to_csv(out / "profiles_uf.csv", index=False)
    if flows:
        pd.concat(flows).to_csv(out / "flows_uf.csv", index=False)
        er = pd.concat(exits).groupby([FMT, "profile"]).sum().reset_index()
        er["exit_rate_pct"] = (er.exits / er.store_periods * 100).round(2)
        er["deregistration_rate_pct"] = (er.deregistrations / er.store_periods * 100).round(2)
        er.to_csv(out / "profile_exit_rates.csv", index=False)
    pd.DataFrame(chains).to_csv(out / "chains.csv", index=False)
    pd.concat(munis).to_csv(out / "municipality.csv", index=False)

    last = prev[1]
    sec = last.assign(code=last[SEC].fillna("").str.replace(" ", "").str.split(",")).explode("code")
    sec = sec[sec["code"].fillna("") != ""]
    n = last.groupby(FMT).size()
    top = (sec.groupby([FMT, "code"]).size().rename("stores").reset_index()
           .sort_values([FMT, "stores"], ascending=[True, False]).groupby(FMT).head(10))
    top["share_pct"] = (top["stores"] / top[FMT].map(n) * 100).round(2)
    top["group"] = np.where(top.code.isin(FRESH), "Fresh", np.where(top.code.isin(UPF), "UPF-leaning", "Other"))
    top.assign(snapshot=snaps[-1]).to_csv(out / "top_secondary.csv", index=False)

    pres = pd.concat(presence, axis=1).reindex(columns=snaps).fillna(0)
    allm = pd.concat(munis)[[IBGE, MUN, UF]].drop_duplicates(IBGE).set_index(IBGE)
    first = pres.gt(0).idxmax(axis=1).where(pres.gt(0).any(axis=1))
    fe = allm.join(first.rename("first_chain_snapshot"))
    fe["group"] = np.select([fe.first_chain_snapshot.isna(), fe.first_chain_snapshot.eq(snaps[0])],
                            ["No chain store", f"Chain store already in {snaps[0]}"], "First chain entry")
    fe.reset_index().to_csv(out / "first_chain_entry.csv", index=False)
    log.info("summary tables written to %s", out)
