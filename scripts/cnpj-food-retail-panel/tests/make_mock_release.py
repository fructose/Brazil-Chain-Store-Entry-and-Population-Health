"""Write a mock set of Receita Federal releases (same file layout) from the CNPJ_Analysis.xlsx extract.

The mock lets the pipeline be tested end to end without the 5 GB monthly downloads:
  python tests/make_mock_release.py --xlsx CNPJ_Analysis.xlsx --out mock_raw --sample 5000
  python run.py extract --data-dir mock --months 2023-09:2026-09     (after copying mock_raw to mock/raw)
  python run.py build   --data-dir mock --frequency september
  python run.py validate --data-dir mock --xlsx CNPJ_Analysis.xlsx
For each September release it writes, for a random sample of CNPJs:
  * the stores active in the five formats (the panel rows);
  * a follow-up row for every store that left the panel since the previous September, built from the
    workbook's "Next ..." columns (status, status date, new primary activity);
  * decoy rows that must be dropped (other activities, inactive food stores, a malformed line).
"""
from __future__ import annotations

import argparse
import csv
import io
import random
import sys
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cnpjpanel.layout import ESTABELECIMENTOS_COLUMNS  # noqa: E402


def load(path: Path) -> pd.DataFrame:
    if path.suffix == ".pkl":
        return pd.read_pickle(path)
    from cnpjpanel.validate import read_workbook
    return read_workbook(path)


def ymd(x) -> str:
    return "" if pd.isna(x) else pd.Timestamp(x).strftime("%Y%m%d")


def rf_row(cnpj, status, status_date, start, cnae, sec, uf, muni) -> list[str]:
    r = dict.fromkeys(ESTABELECIMENTOS_COLUMNS, "")
    r.update(cnpj_basico=cnpj[:8], cnpj_ordem=cnpj[8:12], cnpj_dv=cnpj[12:], matriz_filial="1" if cnpj[8:12] == "0001" else "2",
             nome_fantasia="MERCADO TESTE", situacao_cadastral=status, data_situacao=status_date, motivo_situacao="00",
             data_inicio_atividade=start, cnae_principal=cnae,
             cnae_secundaria=("" if pd.isna(sec) else str(sec).replace(" ", "")),
             tipo_logradouro="RUA", logradouro="DAS FLORES", numero="10", bairro="CENTRO", cep="01001000", uf=uf,
             municipio_rfb=muni, situacao_especial="", data_situacao_especial="")
    return [r[c] for c in ESTABELECIMENTOS_COLUMNS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", type=Path, required=True, help="CNPJ_Analysis.xlsx (or a pickle of its Retail establishments sheet)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sample", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    df = load(a.xlsx)
    df["yr"] = pd.to_datetime(df["Snapshot month"]).dt.year
    random.seed(a.seed)
    ids = sorted(df["Full CNPJ"].unique())
    keep = set(random.sample(ids, min(a.sample, len(ids))))
    d = df[df["Full CNPJ"].isin(keep)]
    years = sorted(d.yr.unique())
    prev = None
    for y in years:
        cur = d[d.yr == y]
        rows = []
        prev_next_date = {} if prev is None else dict(zip(prev["Full CNPJ"], prev["Next status effective date"]))
        for r in cur.itertuples(index=False):
            cnpj = r[0]
            sd = prev_next_date.get(cnpj, r[8])  # status date: last year's "next status date", else activity start
            rows.append(rf_row(cnpj, "02", ymd(sd), ymd(r[8]), r[2], r[9], r[4], r[7]))
        if prev is not None:
            left = prev[~prev["Full CNPJ"].isin(set(cur["Full CNPJ"]))]
            for r in left.itertuples(index=False):
                status = str(r[10])[:2]
                rows.append(rf_row(r[0], status, ymd(r[12]), ymd(r[8]), r[14], r[9], r[4], r[7]))
        # decoys: other activity, inactive food store, both with CNPJs never in the panel
        for i in range(200):
            fake = f"{99000000 + i:08d}0001{y % 100:02d}"
            rows.append(rf_row(fake, "02", "20200101", "20200101", "4930201", None, "SP", "7107"))
            rows.append(rf_row(fake[:-2] + "99", "08", "20200101", "20100101", "4712100", None, "MG", "4123"))
        random.shuffle(rows)
        month = f"{y}-09"
        out = a.out / month
        out.mkdir(parents=True, exist_ok=True)
        chunks = [rows[i::10] for i in range(10)]
        for i, chunk in enumerate(chunks):
            buf = io.StringIO()
            w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\n")
            w.writerows(chunk)
            text = buf.getvalue()
            if i == 3:
                text += '"12345678";"0001";"broken line with too few columns"\n'
            with zipfile.ZipFile(out / f"Estabelecimentos{i}.zip", "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(f"K3241.K03200Y{i}.D{y % 100:02d}0913.ESTABELE", text.encode("latin1", errors="replace"))
        with zipfile.ZipFile(out / "Municipios.zip", "w") as z:
            z.writestr("F.K03200$Z.D60913.MUNICCSV", '"7107";"SAO PAULO"\n"4123";"BELO HORIZONTE"\n'.encode("latin1"))
        with zipfile.ZipFile(out / "Cnaes.zip", "w") as z:
            z.writestr("F.K03200$Z.D60913.CNAECSV", '"4712100";"Minimercados"\n'.encode("latin1"))
        print(f"{month}: {len(cur):,} panel rows, {len(rows) - len(cur):,} other rows")
        prev = cur


if __name__ == "__main__":
    main()
