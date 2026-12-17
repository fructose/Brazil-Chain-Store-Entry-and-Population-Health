# scripts

Run everything from the **project root**. These scripts read `raw_data/` and write `results/`. The three-state
audit scripts are the exception: they read the workbook and write `results/three_state_audit/`.

| Folder | What it does | Main outputs |
| --- | --- | --- |
| `cnpj-food-retail-panel/` | The scraper and panel builder. It downloads Receita's monthly CNPJ releases, extracts the food-retail stores, builds the 17-column panel and writes the summary tables. It has its own [README](cnpj-food-retail-panel/README.md), [ASSUMPTIONS](cnpj-food-retail-panel/ASSUMPTIONS.md) (28 items) and tests. | `results/panel_monthly/`, `results/summary_tables/`, `raw_data/receita_extracts/` |
| `dashboard/prep.py` | Turns the summary tables into the national dashboard's data files, joining municipality changes to the map | `results/dashboard_data/` |
| `dashboard/entry_study.py` | Descriptive first look at the main question: proximity stores (minimarkets + produce) around each municipality's first chain entry, against never-entered municipalities | `results/entry_study/`, `results/dashboard_data/entry_study.csv` |
| `dashboard/index.html` | The national dashboard page (stored in the Claude artifact; kept here for the record) | — |
| `three_state_audit/` | The Dec 16 analysis of `CNPJ_Analysis.xlsx`: `load.py` reads the workbook, `analysis.py` computes stocks, flows, chains and the municipality panel, `cnae.py` builds the activity-code profiles, and `build_dash.py` builds the three-state dashboard's files. `dashboard_index.html` is that dashboard's page. | `results/three_state_audit/` |

## Rebuilding the results

The scraper expects its own folder layout (`raw/`, `extract/`, `state/`, `panel/`, `summary/` under one data
folder). To rebuild from what is in `raw_data/` without downloading anything:

```bash
mkdir -p _work/state
ln -s ../raw_data/receita_extracts _work/extract          # Windows: copy the folder instead
cp raw_data/receita_state/* _work/state/
cd scripts/cnpj-food-retail-panel
python run.py build     --data-dir ../../_work --csv      # panel: _work/panel/monthly/
python run.py aggregate --data-dir ../../_work            # summary tables: _work/summary/monthly/
cd ../..
python scripts/dashboard/prep.py _work/summary/monthly    # dashboard data
python scripts/dashboard/entry_study.py                   # reads results/panel_monthly
```

To add a new month when Receita publishes one:

```bash
cd scripts/cnpj-food-retail-panel
python run.py all --data-dir ../../_work --delete-raw --csv
```

This downloads only the months not yet extracted.

## The three-state audit

```bash
python scripts/three_state_audit/load.py        # about 2 minutes; caches the workbook as a pickle
python scripts/three_state_audit/analysis.py
python scripts/three_state_audit/cnae.py
python scripts/three_state_audit/build_dash.py
```

## Requirements

Python 3.10+. Install with `pip install -r cnpj-food-retail-panel/requirements.txt`, plus `shapely` for
`build_dash.py`.
