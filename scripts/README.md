# scripts

Run everything from the **project root**. Every script reads `raw_data/` without changing it, and writes only
into the run folder you give it, `results/<YYYY-MM-DD>_<label>_v<N>/`. Scripts refuse to write into a run
folder that already has their output; `--overwrite` exists only for deliberate repairs, and each one must be
recorded in the run record. To start a new run:

```bash
python scripts/new_run.py national-monthly      # makes results/<today>_national-monthly_v1/ and logs/runs/<same>.md
```

| Script | What it does | Writes to (inside the run folder) |
| --- | --- | --- |
| `new_run.py <label>` | Creates the next dated, versioned run folder and a run-record template in `logs/runs/`, with the current git commit | `results/<run>/`, `logs/runs/<run>.md` |
| `cnpj-food-retail-panel/run.py` | The scraper and panel builder: downloads Receita's monthly releases, extracts food-retail stores, builds the 17-column panel and the summary tables. It has its own [README](cnpj-food-retail-panel/README.md), [ASSUMPTIONS](cnpj-food-retail-panel/ASSUMPTIONS.md) and tests. | a scratch data folder; then copy `panel/monthly` → `panel_monthly/` and `summary/monthly` → `summary_tables/` |
| `dashboard/prep.py <run>` | Turns the summary tables into the national dashboard's data, joining municipality changes to the map | `dashboard_data/` |
| `dashboard/entry_study.py <run>` | Descriptive first look: proximity stores around each first chain entry against never-entered municipalities | `entry_study/`, `dashboard_data/entry_study.csv` |
| `dashboard/index.html` | The national dashboard page, as stored in the Claude artifact | — |
| `three_state_audit/*.py <run>` | The SP/MG/RJ audit of `CNPJ_Analysis.xlsx`, run in order: `load.py`, `analysis.py`, `cnae.py`, `build_dash.py`, `dashboard_extras.py`. `dashboard_index.html` is that dashboard's page. | `work/`, `tables/`, `dashboard_data/` |

## Rebuilding the national run from raw_data (no download)

```bash
R=$(python scripts/new_run.py national-monthly | head -1)        # e.g. results/2027-01-05_national-monthly_v1/
mkdir -p _work/state
cp -r raw_data/receita_extracts _work/extract                    # a copy: the scraper never touches raw_data
cp raw_data/receita_state/* _work/state/
cp -r raw_data/reference/receita_dictionaries _work/raw         # each release's name lists
cd scripts/cnpj-food-retail-panel
python run.py build --data-dir ../../_work --csv && python run.py aggregate --data-dir ../../_work
cd ../..
cp -r _work/panel/monthly $R/panel_monthly && cp -r _work/summary/monthly $R/summary_tables
python scripts/dashboard/prep.py $R && python scripts/dashboard/entry_study.py $R
```

## Adding a new Receita month

1. Run `python run.py all --data-dir ../../_work --delete-raw --csv` in `_work/` (a copy of the extracts and
   state, as above). It downloads only the new months.
2. Add the new extract to `raw_data/` (see `raw_data/README.md`).
3. Rebuild into a new run folder, as above.

## The three-state audit

```bash
R=$(python scripts/new_run.py three-state-audit | head -1)
for s in load analysis cnae build_dash dashboard_extras; do python scripts/three_state_audit/$s.py $R; done
```

## Requirements

Python 3.10+. Install with `pip install -r cnpj-food-retail-panel/requirements.txt`, plus `shapely` for
`build_dash.py`.
