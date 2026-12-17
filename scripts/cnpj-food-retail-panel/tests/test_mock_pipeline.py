"""End-to-end test on mock releases built from CNPJ_Analysis.xlsx.

  CNPJ_XLSX=/path/to/CNPJ_Analysis.xlsx pytest -q tests/test_mock_pipeline.py

Builds four mock September releases in Receita's file layout for a sample of CNPJs, runs extract and the
September build, and checks every column against the workbook rows for the same CNPJs.
"""
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cnpjpanel.build import load_panel  # noqa: E402
from cnpjpanel.parse_check import parse_propfind_example  # noqa: E402

XLSX = os.environ.get("CNPJ_XLSX")


def _norm(s):
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.dt.strftime("%Y-%m-%d").fillna("")
    return s.astype("string").fillna("").str.strip()


def test_propfind_parser():
    months, files = parse_propfind_example()
    assert months == ["2023-05", "2026-12"]
    assert files == {"Estabelecimentos0.zip": 2243400000, "Municipios.zip": 1500}


@pytest.mark.skipif(not XLSX, reason="set CNPJ_XLSX to the workbook (or its pickle) to run")
def test_round_trip(tmp_path):
    data = tmp_path / "data"
    run = lambda *a: subprocess.run([sys.executable, *a], cwd=ROOT, check=True, capture_output=True, text=True)
    run("tests/make_mock_release.py", "--xlsx", XLSX, "--out", str(data / "raw"), "--sample", "5000")
    run("run.py", "extract", "--data-dir", str(data), "--months", "2023-09:2026-09")
    run("run.py", "build", "--data-dir", str(data), "--frequency", "september")

    new = load_panel(data / "panel", "september")
    ref = pd.read_pickle(XLSX) if XLSX.endswith(".pkl") else __import__("cnpjpanel.validate", fromlist=["x"]).read_workbook(Path(XLSX))
    ref = ref[ref["Full CNPJ"].isin(set(new["Full CNPJ"]))]
    m = ref.merge(new, on=["Full CNPJ", "Snapshot month"], suffixes=("_wb", "_new"))
    assert len(m) == len(ref), "every workbook row for the sampled CNPJs is rebuilt"
    for col in ref.columns:
        if col in ("Full CNPJ", "Snapshot month"):
            continue
        agree = (_norm(m[f"{col}_wb"]) == _norm(m[f"{col}_new"])).mean()
        assert agree > 0.999, f"{col}: {agree:.4%} agreement"
