"""Compare a built September panel with the original CNPJ_Analysis.xlsx extract (SP, MG, RJ)."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .build import load_panel

log = logging.getLogger(__name__)
SHEET = "Retail establishments"


def read_workbook(xlsx: Path) -> pd.DataFrame:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True)
    rows = wb[SHEET].iter_rows(values_only=True)
    header = next(rows)
    df = pd.DataFrame(list(rows), columns=header)
    for c in df.columns:
        if df[c].dtype == object and not c.endswith(("date", "start", "month")):
            df[c] = df[c].astype("string")
    return df


def _norm(s: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.dt.strftime("%Y-%m-%d").fillna("")
    return s.astype("string").fillna("").str.strip()


def compare(xlsx: Path, out_dir: Path, report: Path) -> pd.DataFrame:
    ref = read_workbook(xlsx)
    ref["snap"] = pd.to_datetime(ref["Snapshot month"]).dt.strftime("%Y-%m")
    months = sorted(ref["snap"].unique())
    new = load_panel(out_dir, "september", months)
    new["snap"] = pd.to_datetime(new["Snapshot month"]).dt.strftime("%Y-%m")
    new = new[new["State (UF)"].isin(ref["State (UF)"].unique())]

    lines = ["# Validation against CNPJ_Analysis.xlsx", ""]
    # 1. counts by snapshot, state and format
    key = ["snap", "State (UF)", "Retail format"]
    c = (ref.groupby(key).size().rename("workbook").to_frame()
         .join(new.groupby(key).size().rename("rebuilt"), how="outer").fillna(0).astype(int))
    c["difference"] = c["rebuilt"] - c["workbook"]
    lines += ["## Establishment counts", "", c.reset_index().to_markdown(index=False), ""]
    # 2. CNPJ overlap per snapshot
    ov = []
    for m in months:
        a = set(ref.loc[ref.snap == m, "Full CNPJ"]); b = set(new.loc[new.snap == m, "Full CNPJ"])
        ov.append({"snapshot": m, "workbook": len(a), "rebuilt": len(b), "both": len(a & b),
                   "only_workbook": len(a - b), "only_rebuilt": len(b - a)})
    lines += ["## CNPJ overlap", "", pd.DataFrame(ov).to_markdown(index=False), ""]
    # 3. cell agreement on matched rows
    m = ref.merge(new, on=["Full CNPJ", "snap"], suffixes=("_wb", "_new"))
    agree = []
    for col in ref.columns:
        if col in ("Full CNPJ", "snap", "Snapshot month") or f"{col}_new" not in m:
            continue
        eq = _norm(m[f"{col}_wb"]) == _norm(m[f"{col}_new"])
        agree.append({"column": col, "rows_compared": len(m), "agree_pct": round(eq.mean() * 100, 3),
                      "example_mismatch": "" if eq.all() else
                      f"{m.loc[~eq, 'Full CNPJ'].iloc[0]}: {m.loc[~eq, f'{col}_wb'].iloc[0]!r} vs {m.loc[~eq, f'{col}_new'].iloc[0]!r}"})
    lines += ["## Cell agreement on matched rows", "", pd.DataFrame(agree).to_markdown(index=False), ""]
    report.write_text("\n".join(lines), encoding="utf-8")
    log.info("validation report written to %s", report)
    return pd.DataFrame(agree)
