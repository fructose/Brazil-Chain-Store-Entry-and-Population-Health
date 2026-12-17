"""Turn the extracted months into the study panel, in the same 17-column format as CNPJ_Analysis.xlsx.

frequency="monthly":   one snapshot per release; "next" = the next release on the share.
frequency="september": September releases only; "next" = the following September (the original extract).
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from .extract import load_manifest, read_rfb_municipios
from .layout import CONFIG, STATUS_LABELS, food_cnaes, municipality_crosswalk


def defective_releases() -> dict[str, str]:
    """{month: reason} for releases known to be damaged at the source (config/defective_releases.csv)."""
    import csv
    p = CONFIG / "defective_releases.csv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return {r["month"]: r["reason"] for r in csv.DictReader(f)}

log = logging.getLogger(__name__)
OUTSIDE = "Outside five formats"


def _dates(s: pd.Series) -> pd.Series:
    s = s.where(~s.isin(["", "0", "00000000"]))
    return pd.to_datetime(s, format="%Y%m%d", errors="coerce")


def _status(code: pd.Series) -> pd.Series:
    code = code.str.zfill(2)
    return code + " - " + code.map(STATUS_LABELS).fillna("Desconhecida")


def column_names(frequency: str) -> list[str]:
    nxt = "month" if frequency == "monthly" else "September"
    return ["Full CNPJ", "Snapshot month", "Primary CNAE", "Retail format", "State (UF)", "Municipality",
            "IBGE municipality code", "RFB municipality code", "Activity start", "Secondary CNAEs",
            f"Next {nxt} status", f"Active next {nxt}?", "Next status effective date", "Deregistration date",
            "Next primary CNAE", "Next active retail format", "Counted dated deregistration?"]


EXTENDED = ["Full CNPJ", "Snapshot month", "Head office (matriz)", "Trading name", "Status date",
            "Status reason code", "Street type", "Street", "Number", "Complement", "Neighbourhood", "CEP",
            "Special situation", "Special situation date"]


def build(extract_dir: Path, state_dir: Path, out_dir: Path, raw_dir: Path | None = None,
          frequency: str = "monthly", months: list[str] | None = None, csv: bool = False) -> pd.DataFrame:
    food = food_cnaes()
    xw = municipality_crosswalk()
    manifest = load_manifest(state_dir)
    have = sorted(p.stem for p in extract_dir.glob("????-??.parquet"))
    bad = defective_releases()
    for m in sorted(set(have) & set(bad)):
        log.warning("%s left out of the panel: %s", m, bad[m])
    have = [m for m in have if m not in bad]
    seq = [m for m in have if m.endswith("-09")] if frequency == "september" else have
    if not seq:
        raise RuntimeError(f"no extracted months in {extract_dir}")
    if frequency == "monthly":
        gaps = [(a, b) for a, b in zip(seq, seq[1:]) if (pd.Period(b, "M") - pd.Period(a, "M")).n != 1]
        if gaps:
            log.warning("gaps between extracted months: %s ('next' columns span the gap)", gaps)
    targets = [m for m in seq if months is None or m in months]
    rf_names = {}
    if raw_dir is not None:
        for m in reversed(have):
            rf_names = read_rfb_municipios(raw_dir, m)
            if rf_names:
                break

    cols = column_names(frequency)
    sub = out_dir / frequency
    if sub.exists():
        import shutil
        for d in sub.glob("snapshot=*"):
            if d.name.split("=")[1] not in seq:
                log.warning("removing %s: no longer in the panel", d)
                shutil.rmtree(d)
    summary = []
    for t in targets:
        i = seq.index(t)
        nxt = seq[i + 1] if i + 1 < len(seq) else None
        P = pq.read_table(extract_dir / f"{t}.parquet", filters=[("in_panel", "=", True)]).to_pandas()
        dup = P.duplicated("cnpj").sum()
        if dup:
            log.warning("%s: %s duplicated CNPJs in panel rows; keeping the first", t, dup)
            P = P.drop_duplicates("cnpj")
        snap = pd.Timestamp(f"{t}-01")
        out = pd.DataFrame({
            cols[0]: P["cnpj"],
            cols[1]: snap,
            cols[2]: P["cnae_principal"],
            cols[3]: P["cnae_principal"].map(food),
            cols[4]: P["uf"],
        })
        code = P["municipio_rfb"].str.zfill(4)
        out[cols[5]] = code.map(lambda c: xw[c][1] if c in xw else (rf_names.get(c, c) or c).title())
        out[cols[6]] = code.map(lambda c: xw[c][0] if c in xw else None)
        out[cols[7]] = code
        out[cols[8]] = _dates(P["data_inicio_atividade"])
        sec = P["cnae_secundaria"].str.split(",").map(lambda l: ", ".join(c.strip() for c in l if c.strip()))
        out[cols[9]] = sec.where(sec != "")

        followed = nxt is not None and t in manifest.get(nxt, {}).get("followed_months", [])
        if nxt is not None and not followed:
            log.warning("%s: %s was extracted without following %s's stores; 'next' columns left empty. "
                        "Re-extract %s with --force.", t, nxt, t, nxt)
        if followed:
            N = pq.read_table(extract_dir / f"{nxt}.parquet",
                              columns=["cnpj", "situacao_cadastral", "data_situacao", "cnae_principal"]).to_pandas()
            N = N.drop_duplicates("cnpj").set_index("cnpj")
            n = N.reindex(P["cnpj"]).reset_index(drop=True)
            found = n["situacao_cadastral"].notna()
            st = n["situacao_cadastral"].fillna("").str.zfill(2)
            out[cols[10]] = _status(st).where(found, "Not in next release")
            out[cols[11]] = (st == "02").map({True: "Yes", False: "No"})
            out[cols[12]] = _dates(n["data_situacao"].fillna(""))
            out[cols[13]] = out[cols[12]].where(st == "08")
            out[cols[14]] = n["cnae_principal"]
            out[cols[15]] = n["cnae_principal"].map(food).fillna(OUTSIDE).where(st == "02")
            nsnap = pd.Timestamp(f"{nxt}-01")
            # Deregistration dated in a full month after the snapshot month. September mode reproduces the
            # workbook's rule exactly: months strictly between the two releases (Oct of t to Aug of t+1).
            # Monthly mode has no month in between, so it counts the next release's month too.
            dm = out[cols[13]].dt.to_period("M")
            t_p, n_p = snap.to_period("M"), nsnap.to_period("M")
            in_window = (dm > t_p) & ((dm < n_p) if frequency == "september" else (dm <= n_p))
            out[cols[16]] = in_window.fillna(False).map({True: "Yes", False: "No"}).where(st == "08", "No")
            lost = int((~found).sum())
            if lost:
                log.warning("%s: %s panel CNPJs not found in %s", t, lost, nxt)
        else:
            for c in cols[10:]:
                out[c] = pd.Series(pd.NaT, index=out.index) if c in (cols[12], cols[13]) else None

        ext = pd.DataFrame({
            EXTENDED[0]: P["cnpj"], EXTENDED[1]: snap, EXTENDED[2]: P["matriz_filial"].eq("1"),
            EXTENDED[3]: P["nome_fantasia"], EXTENDED[4]: _dates(P["data_situacao"]),
            EXTENDED[5]: P["motivo_situacao"], EXTENDED[6]: P["tipo_logradouro"], EXTENDED[7]: P["logradouro"],
            EXTENDED[8]: P["numero"], EXTENDED[9]: P["complemento"], EXTENDED[10]: P["bairro"],
            EXTENDED[11]: P["cep"], EXTENDED[12]: P["situacao_especial"],
            EXTENDED[13]: _dates(P["data_situacao_especial"]),
        })
        d = sub / f"snapshot={t}"
        d.mkdir(parents=True, exist_ok=True)
        out.to_parquet(d / "panel.parquet", index=False)
        ext.to_parquet(d / "extended.parquet", index=False)
        if csv:
            out.to_csv(d / f"panel_{t}.csv.gz", index=False, date_format="%Y-%m-%d")
        g = out.groupby([cols[4], cols[3]]).size().rename("establishments").reset_index()
        g.insert(0, "snapshot", t)
        summary.append(g)
        log.info("%s: %s panel rows%s", t, f"{len(out):,}", f" (next = {nxt})" if followed else "")
    s = pd.concat(summary, ignore_index=True)
    s.to_csv(sub / "summary_counts.csv", index=False)
    return s


def load_panel(out_dir: Path, frequency: str = "monthly", months: list[str] | None = None) -> pd.DataFrame:
    """Read the built panel back as one DataFrame."""
    parts = sorted((out_dir / frequency).glob("snapshot=*/panel.parquet"))
    if months:
        parts = [p for p in parts if p.parent.name.split("=")[1] in months]
    return pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
