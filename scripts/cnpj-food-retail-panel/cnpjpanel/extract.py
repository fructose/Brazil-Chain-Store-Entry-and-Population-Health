"""Stream one release's Estabelecimentos files and keep only the rows the panel needs.

Kept rows:
  * panel rows: establishments that are active (situacao 02) with a primary CNAE in the five study codes;
  * follow-up rows: any row, whatever its status, activity or state, for a CNPJ that was a panel row in an
    earlier extracted month. These give the "next" columns (status, dates, new activity) when a store leaves.

Months must be extracted oldest first so the follow-up set is complete; the manifest records this.
"""
from __future__ import annotations

import io
import json
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from .layout import ESTABELECIMENTOS_COLUMNS, KEEP_COLUMNS, food_cnaes

log = logging.getLogger(__name__)


def _reader(fh, bad_rows: list):
    def on_invalid(row):
        bad_rows.append(row.text[:300] if row.text else "")
        return "skip"
    return pacsv.open_csv(
        fh,
        read_options=pacsv.ReadOptions(column_names=ESTABELECIMENTOS_COLUMNS, encoding="latin1", block_size=64 << 20),
        parse_options=pacsv.ParseOptions(delimiter=";", quote_char='"', double_quote=True, invalid_row_handler=on_invalid),
        convert_options=pacsv.ConvertOptions(
            column_types={c: pa.string() for c in ESTABELECIMENTOS_COLUMNS},
            strings_can_be_null=False, quoted_strings_can_be_null=False),
    )


def _load_ever(state_dir: Path) -> pa.Array:
    p = state_dir / "ever_cnpjs.parquet"
    return pq.read_table(p).column("cnpj").combine_chunks() if p.exists() else pa.array([], pa.string())


def _manifest_path(state_dir: Path) -> Path:
    return state_dir / "manifest.json"


def load_manifest(state_dir: Path) -> dict:
    p = _manifest_path(state_dir)
    return json.loads(p.read_text()) if p.exists() else {}


def extract_month(month: str, raw_dir: Path, out_dir: Path, state_dir: Path, ufs: list[str] | None = None,
                  force: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{month}.parquet"
    manifest = load_manifest(state_dir)
    if out_path.exists() and month in manifest and not force:
        log.info("%s already extracted; skipping (use --force to redo)", month)
        return manifest[month]
    later = [m for m in manifest if m > month]
    if later and not force:
        log.warning("%s is older than months already extracted (%s): its follow-up rows will be complete, but "
                    "re-extract the later months afterwards so they follow this month's stores", month, later)

    food = pa.array(sorted(food_cnaes()), pa.string())
    uf_set = pa.array(ufs, pa.string()) if ufs else None
    ever = _load_ever(state_dir)
    # hash index built once per month; much faster than pc.is_in against millions of CNPJs on every batch.
    # CNPJs stay strings: alphanumeric CNPJs are issued from July 2026.
    ever_idx = pd.Index(ever.to_pylist()) if len(ever) else None
    zips = sorted((raw_dir / month).glob("Estabelecimentos*.zip"))
    if len(zips) != 10:
        raise RuntimeError(f"{month}: expected 10 Estabelecimentos zips in {raw_dir / month}, found {len(zips)}")

    tmp = out_path.with_suffix(".parquet.tmp")
    writer, schema = None, None
    stats = {"rows_read": 0, "rows_active_all_activities": 0, "panel_rows": 0, "follow_up_rows": 0,
             "invalid_rows": 0, "invalid_examples": [], "files": {}}
    new_panel = []
    for zp in zips:
        with zipfile.ZipFile(zp) as z:
            for member in z.infolist():
                bad: list = []
                read = 0
                with z.open(member) as fh:
                    for batch in _reader(io.BufferedReader(fh, 1 << 24), bad):
                        read += batch.num_rows
                        cnpj = pc.binary_join_element_wise(batch["cnpj_basico"], batch["cnpj_ordem"], batch["cnpj_dv"], "")
                        active = pc.equal(batch["situacao_cadastral"], "02")
                        stats["rows_active_all_activities"] += pc.sum(active).as_py() or 0
                        panel = pc.and_(active, pc.is_in(batch["cnae_principal"], value_set=food))
                        if uf_set is not None:
                            panel = pc.and_(panel, pc.is_in(batch["uf"], value_set=uf_set))
                        if ever_idx is not None:
                            follow = pa.array(ever_idx.get_indexer(cnpj.to_numpy(zero_copy_only=False)) >= 0)
                        else:
                            follow = pa.array([False] * batch.num_rows)
                        keep = pc.or_(panel, follow)
                        if not pc.any(keep).as_py():
                            continue
                        cols = {"cnpj": cnpj}
                        cols.update({c: batch[c] for c in KEEP_COLUMNS if c != "cnpj"})
                        cols["in_panel"] = panel
                        t = pa.table(cols).filter(keep)
                        stats["panel_rows"] += pc.sum(t["in_panel"]).as_py() or 0
                        stats["follow_up_rows"] += t.num_rows - (pc.sum(t["in_panel"]).as_py() or 0)
                        new_panel.append(t.filter(t["in_panel"]).column("cnpj"))
                        if writer is None:
                            schema = t.schema
                            writer = pq.ParquetWriter(tmp, schema, compression="zstd")
                        writer.write_table(t.cast(schema))
                stats["rows_read"] += read
                stats["invalid_rows"] += len(bad)
                stats["invalid_examples"] += bad[:3]
                stats["files"][f"{zp.name}/{member.filename}"] = {"rows": read, "invalid": len(bad)}
                log.info("%s %s: %s rows, %s invalid", month, zp.name, f"{read:,}", len(bad))
    if writer is None:
        raise RuntimeError(f"{month}: no rows kept; check the files")
    writer.close()
    tmp.replace(out_path)

    # grow the follow-up set with this month's panel CNPJs
    if new_panel:
        allc = pa.chunked_array(new_panel + [ever]).combine_chunks()
        ever = pc.unique(allc)
    pq.write_table(pa.table({"cnpj": ever}), state_dir / "ever_cnpjs.parquet", compression="zstd")

    stats.update({
        "month": month,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ufs": ufs or "all",
        # months whose panel CNPJs were in the follow-up set when this month was read
        "followed_months": sorted(m for m in manifest if m != month),
        "ever_cnpjs_after": len(ever),
    })
    manifest[month] = stats
    _manifest_path(state_dir).write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    log.info("%s: %s panel rows, %s follow-up rows, %s invalid rows", month,
             f"{stats['panel_rows']:,}", f"{stats['follow_up_rows']:,}", stats["invalid_rows"])
    return stats


def read_rfb_municipios(raw_dir: Path, month: str) -> dict[str, str]:
    """{rfb_code: NAME} from a release's Municipios.zip (fallback names)."""
    p = raw_dir / month / "Municipios.zip"
    if not p.exists():
        return {}
    with zipfile.ZipFile(p) as z, z.open(z.infolist()[0]) as fh:
        t = pacsv.read_csv(fh, read_options=pacsv.ReadOptions(column_names=["code", "name"], encoding="latin1"),
                           parse_options=pacsv.ParseOptions(delimiter=";"),
                           convert_options=pacsv.ConvertOptions(column_types={"code": pa.string(), "name": pa.string()}))
    return dict(zip(t["code"].to_pylist(), t["name"].to_pylist()))
