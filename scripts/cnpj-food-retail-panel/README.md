# CNPJ food-retail panel — Brazil, monthly, May 2023 onward

This repo builds a store-level panel of every active food retailer in Brazil from Receita Federal's open CNPJ
register, one snapshot per monthly release. The output has the same 17 columns as the `Retail establishments`
sheet of `CNPJ_Analysis.xlsx`, extended to all 5,570 municipalities and all monthly releases.

- **Source:** Receita Federal, *Dados Abertos do CNPJ*, public share
  <https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9>. As of 16 Dec 2026 it holds 44 monthly
  releases, `2023-05` to `2026-12`. Field definitions are in the
  [CNPJ metadata dictionary](https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf).
- **Stores covered:** establishments whose registration status is *Ativa* (02) and whose primary activity
  (CNAE) is one of five food-retail codes:

  | CNAE | Retail format |
  | --- | --- |
  | 4712100 | Minimarkets (minimercados, mercearias, armazéns) |
  | 4724500 | Produce retailers (hortifrutigranjeiros) |
  | 4711302 | Supermarkets |
  | 4711301 | Hypermarkets |
  | 4729602 | Convenience stores |

- **Assumptions:** every choice made in building the panel is listed in [ASSUMPTIONS.md](ASSUMPTIONS.md).

## Requirements

- Python 3.10 or newer: `pip install -r requirements.txt` (pyarrow, pandas, requests; openpyxl and tabulate are
  only needed for `validate`).
- **Disk:** about 6 GB of free space with `--delete-raw`, which deletes each month's zips once they are
  extracted. Without it, keeping every zip takes about 220 GB.
- **Time:** downloading is the slow step. Each release's establishment files are 4–5.5 GB, about 210 GB for all
  44. At 10–20 MB/s that is 3–6 hours, and Receita's server is often slower. Extracting a month takes a few
  minutes on a laptop.

## Quick start

```bash
git clone <this repo> && cd cnpj-food-retail-panel
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run.py list                                      # releases on the share and download sizes
python run.py all --delete-raw --csv                    # everything: all months, all of Brazil
```

`all` runs three stages, which can also be run one at a time:

| Stage | What it does | Writes to |
| --- | --- | --- |
| `download` | Downloads `Estabelecimentos0–9.zip`, `Municipios.zip` and `Cnaes.zip` for each month. Downloads resume after an interruption (HTTP Range), and each file's byte count is checked against the share's listing. | `data/raw/YYYY-MM/` |
| `extract` | Streams each month's CSVs without unzipping them to disk. It keeps (a) active stores in the five formats and (b) every row, in any state or activity, for a CNPJ that was in the panel in an earlier month. Malformed lines are counted. | `data/extract/YYYY-MM.parquet`, `data/state/manifest.json` |
| `build` | Joins each snapshot to the next release and writes the 17-column panel, an extended file with addresses, and a summary of counts. | `data/panel/<frequency>/snapshot=YYYY-MM/` |

Common options:

- `--months 2024-01:2024-12`, or `--months 2025-09,2026-09`: limit to some releases (default: every release).
- `--ufs SP,MG,RJ`: keep only these states' stores. Stores that move to another state are still followed.
- `--frequency monthly|september`: monthly (default) makes the "next" columns refer to the next release.
  `september` reproduces the original yearly extract, with next = the following September.
- `--csv`: also write `panel_YYYY-MM.csv.gz` per snapshot.
- `--data-dir PATH`: where everything goes (default `./data`).
- `--force`: re-extract months already extracted.

**Extract months oldest first.** `all` does this automatically. If you add an older month later, re-run
`extract --force` on the months after it. `build` checks this and leaves the "next" columns empty, with a
warning, where the order was broken.

## Output

`data/panel/monthly/snapshot=YYYY-MM/panel.parquet` has one row per store per snapshot. Its columns match
the workbook. In monthly mode, "September" becomes "month" in two names: `Next month status` and
`Active next month?`.

| Column | Meaning |
| --- | --- |
| Full CNPJ | 14-digit establishment ID (8-digit firm root + 4-digit branch + 2 check digits) |
| Snapshot month | Release month (first day of the month; the data cut is around mid-month) |
| Primary CNAE, Retail format | Primary activity and its study format |
| State (UF), Municipality, IBGE municipality code, RFB municipality code | Location; IBGE code via the SIAFI crosswalk in `config/` |
| Activity start | Date the establishment started its activity |
| Secondary CNAEs | Declared secondary activities, comma-separated |
| Next month status | Registration status in the next release: `02 - Ativa`, `03 - Suspensa`, `04 - Inapta`, `08 - Baixada`, `01 - Nula` |
| Active next month? | Yes if that status is 02 |
| Next status effective date | Date of that status |
| Deregistration date | That date, when the next status is 08 (baixada) |
| Next primary CNAE | Primary activity in the next release |
| Next active retail format | Its study format if still active, or `Outside five formats` |
| Counted dated deregistration? | Yes when the deregistration is dated inside the counting window (ASSUMPTIONS.md, A8) |

The other outputs:

- **`extended.parquet`:** the same stores with trading name, head-office flag, status date and reason, special
  situation, and full address (street, number, neighbourhood, CEP). Use it to match stores that change legal
  entity at the same address.
- **`summary_counts.csv`:** stores per snapshot, state and format. This is the quickest check against
  published totals.
- **`data/state/manifest.json`:** for each month, rows read, panel and follow-up rows, malformed lines with
  examples, and which earlier months were followed.

To read the panel:

```python
from pathlib import Path
from cnpjpanel.build import load_panel
df = load_panel(Path("data/panel"), "monthly")                 # all snapshots
sp = df[df["State (UF)"] == "SP"]
```

In R: `arrow::open_dataset("data/panel/monthly")`. In Stata: run `build --csv` and use the `.csv.gz` files.

## Verifying a download (suggested checks)

1. **Listing.** `python run.py list` should show 44 or more releases. Each should show 10 establishment files
   of about 4–5.5 GB.
2. **One month, three states:**
   ```bash
   python run.py all --months 2026-09 --ufs SP,MG,RJ --data-dir data_check --delete-raw
   ```
   - In `data_check/state/manifest.json`, `invalid_rows` should be 0 or close to it. A large number means the
     file layout has changed.
   - `data_check/panel/monthly/summary_counts.csv` should total **224,272** stores for SP, MG and RJ. That is
     the September 2026 count in `CNPJ_Analysis.xlsx`.
3. **Exact replication of the workbook** (four September releases, about 20 GB to download):
   ```bash
   python run.py all --months 2023-09,2024-09,2025-09,2026-09 --ufs SP,MG,RJ \
         --frequency september --data-dir data_sept --delete-raw
   python run.py validate --data-dir data_sept --xlsx CNPJ_Analysis.xlsx
   ```
   This writes `data_sept/validation_report.md`, with counts by snapshot, state and format, CNPJ overlap, and
   agreement per column.

   Two differences are expected. Stores that moved out of SP, MG or RJ are followed here but were not in the
   workbook (about 55–70 a year). Municipality names follow IBGE's current spelling.

## Tests

```bash
pytest -q tests                                                  # WebDAV listing parser
CNPJ_XLSX=CNPJ_Analysis.xlsx pytest -q tests                     # + full round trip on mock releases
```

The round-trip test writes mock releases in Receita's exact file layout from a sample of the workbook's
stores, adding decoy rows and a malformed line. It then runs `extract` and `build` and checks every column
against the workbook. On a 20,000-CNPJ sample (53,540 store-years), all 15 non-key columns agree 100%.

## Summary tables for the dashboard

`python run.py aggregate` (run automatically at the end of `all`) writes a few MB of small tables to
`data/summary/<frequency>/`:

- stores by state and format;
- entries and exits by cause;
- activity profiles (fresh or ultra-processed-leaning secondary CNAEs);
- exit rates by profile;
- top secondary codes;
- chain shares;
- municipality counts;
- each municipality's first chain entry.

Upload that folder to build or refresh the dashboard without moving the full panel.

## Other commands

- `python run.py crosswalk`: refreshes municipality names from IBGE's API
  (`servicodados.ibge.gov.br`) and lists any IBGE municipality missing from the crosswalk.
- If Receita moves the share, set `RFB_SHARE_HOST` and `RFB_SHARE_TOKEN` to point at the new one.

## Not yet included

- **Releases before May 2023.** They are not on the share. A 2014–2023 history has to be reconstructed from
  opening and closure dates in a single release. That is planned as a separate module.
- **Firm-level fields.** The firm's legal name, size class and MEI/Simples status come from the `Empresas` and
  `Simples` files, which are joined by CNPJ root. These are also planned.
