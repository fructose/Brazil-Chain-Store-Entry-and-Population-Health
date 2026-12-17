#!/usr/bin/env python3
"""Build the monthly CNPJ food-retail panel from Receita Federal's open data.

  python run.py list                                   # releases on the share and their sizes
  python run.py all --months 2026-08:2026-09           # download, extract, build for a range
  python run.py all                                    # every release, all of Brazil
  python run.py download|extract|build ...             # one stage at a time
  python run.py validate --xlsx CNPJ_Analysis.xlsx     # compare with the original extract
  python run.py crosswalk                              # refresh municipality names from IBGE
  python run.py aggregate                              # small summary tables for the dashboard

Months are YYYY-MM, a range A:B, or a comma list. Default: every release on the share.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from cnpjpanel import rfb
from cnpjpanel.build import build
from cnpjpanel.extract import extract_month

log = logging.getLogger("cnpjpanel")


def parse_months(spec: str | None, available: list[str]) -> list[str]:
    if not spec:
        return available
    out = []
    for part in spec.split(","):
        part = part.strip()
        if ":" in part:
            a, b = part.split(":")
            out += [m for m in available if a <= m <= b]
        elif part in available:
            out.append(part)
        else:
            raise SystemExit(f"month {part} is not on the share (or not downloaded)")
    return sorted(set(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["list", "download", "extract", "build", "all", "validate", "crosswalk", "aggregate"])
    ap.add_argument("--months", help="YYYY-MM, A:B range, or comma list (default: all releases)")
    ap.add_argument("--data-dir", type=Path, default=Path("data"), help="root folder for everything (default ./data)")
    ap.add_argument("--ufs", help="comma list of states to keep, e.g. SP,MG,RJ (default: all of Brazil)")
    ap.add_argument("--frequency", choices=["monthly", "september"], default="monthly")
    ap.add_argument("--csv", action="store_true", help="also write a gzipped CSV per snapshot")
    ap.add_argument("--delete-raw", action="store_true", help="delete each month's zips after it is extracted")
    ap.add_argument("--force", action="store_true", help="re-extract months already extracted")
    ap.add_argument("--workers", type=int, default=12, help="parallel download connections (default 12)")
    ap.add_argument("--xlsx", type=Path, help="CNPJ_Analysis.xlsx, for validate")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(a.data_dir.mkdir(parents=True, exist_ok=True) or a.data_dir / "run.log")])
    raw, ext, state, panel = (a.data_dir / d for d in ("raw", "extract", "state", "panel"))
    ufs = [u.strip().upper() for u in a.ufs.split(",")] if a.ufs else None

    if a.stage == "aggregate":
        from cnpjpanel.aggregate import aggregate
        aggregate(panel, a.data_dir / "summary", a.frequency)
        return

    if a.stage == "crosswalk":
        from cnpjpanel.ibge import refresh_names
        refresh_names()
        return

    if a.stage == "validate":
        from cnpjpanel.validate import compare
        if not a.xlsx:
            raise SystemExit("--xlsx is required for validate")
        print(compare(a.xlsx, panel, a.data_dir / "validation_report.md").to_string(index=False))
        return

    if a.stage == "build":
        months = parse_months(a.months, sorted(p.stem for p in ext.glob("????-??.parquet"))) if a.months else None
        build(ext, state, panel, raw, a.frequency, months, a.csv)
        return

    if a.stage == "extract":
        local = sorted(p.name for p in raw.glob("????-??") if p.is_dir())
        for m in parse_months(a.months, local):
            extract_month(m, raw, ext, state, ufs, a.force)
        return

    months_on_share = rfb.list_months()
    months = parse_months(a.months, months_on_share)
    if a.stage == "list":
        total = 0
        for m in months:
            sizes = rfb.list_files(m)
            est = sum(v for k, v in sizes.items() if k.startswith("Estabelecimentos"))
            total += est
            print(f"{m}  {len(sizes):>2} files  Estabelecimentos {est / 1e9:5.2f} GB")
        print(f"{len(months)} releases; Estabelecimentos total {total / 1e9:.1f} GB to download")
        return

    from concurrent.futures import ThreadPoolExecutor
    from cnpjpanel.extract import load_manifest
    done = load_manifest(state)
    todo = [m for m in months if not (a.stage == "all" and m in done and (ext / f"{m}.parquet").exists() and not a.force)]
    for m in sorted(set(months) - set(todo)):
        log.info("%s already extracted; skipping download", m)
    if a.stage == "download":
        for m in todo:
            rfb.download_month(m, raw, workers=a.workers)
        return
    # "all": download the next month while the current one is extracted
    with ThreadPoolExecutor(max_workers=1) as pre:
        nxt = pre.submit(rfb.download_month, todo[0], raw, None, a.workers) if todo else None
        for i, m in enumerate(todo):
            nxt.result()
            nxt = pre.submit(rfb.download_month, todo[i + 1], raw, None, a.workers) if i + 1 < len(todo) else None
            extract_month(m, raw, ext, state, ufs, a.force)
            if a.delete_raw:
                for z in (raw / m).glob("Estabelecimentos*.zip"):
                    z.unlink()
    if a.stage == "all":
        build(ext, state, panel, raw, a.frequency, None, a.csv)
        from cnpjpanel.aggregate import aggregate
        aggregate(panel, a.data_dir / "summary", a.frequency)


if __name__ == "__main__":
    main()
