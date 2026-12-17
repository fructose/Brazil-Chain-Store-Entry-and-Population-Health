# results

Everything here is produced by `scripts/` from `raw_data/`. The headline findings are in [findings.md](findings.md).

| Path | What it is | In git? |
| --- | --- | --- |
| `panel_monthly/snapshot=YYYY-MM/panel.parquet` | **The national panel.** One row per active food-retail store per monthly release, 43 snapshots (2023-05 to 2026-12, without 2024-10), about 605,000–679,000 stores each. Same 17 columns as `CNPJ_Analysis.xlsx`; in monthly mode two names read "month" instead of "September": `Next month status`, `Active next month?`. | No (2.8 GB) |
| `panel_monthly/snapshot=YYYY-MM/extended.parquet` | Same stores with trading name, head-office flag, status date and reason, and full address. Use it to match stores that change legal entity at the same address. | No |
| `panel_monthly/snapshot=YYYY-MM/panel_YYYY-MM.csv.gz` | CSV copy of `panel.parquet`, for Stata or Excel | No |
| `panel_monthly/summary_counts.csv` | Stores per snapshot, state and format | Yes |
| `summary_tables/` | Summaries of the panel: stocks by state and format; monthly entries and exits by cause; activity profiles; exit rates by profile; top secondary codes; chain shares; municipality counts; each municipality's first chain entry | Yes |
| `dashboard_data/` | The exact files the national dashboard reads, including `map_munis.json` (municipal boundaries joined to changes) | Yes |
| `entry_study/` | Proximity stores around first chain entries: `entry_study_all.csv`, `entry_study_new_openings.csv`, and `first_entries_detail.csv` (122 municipalities, entry month, and whether the chain store was a new opening) | Yes |
| `three_state_audit/tables/`, `three_state_audit/dashboard_data/` | Outputs of the Dec 16 SP/MG/RJ audit of the workbook: stocks, flows, chain shares, the municipality-year panel for the power analysis, activity profiles, and the audit findings (`audit.json`) | Yes |

## Reading the panel

```python
import pandas as pd
from pathlib import Path
parts = sorted(Path("results/panel_monthly").glob("snapshot=*/panel.parquet"))
panel = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)    # all 43 snapshots
sp_2026 = pd.read_parquet("results/panel_monthly/snapshot=2026-12/panel.parquet").query("`State (UF)` == 'SP'")
```

In R: `arrow::open_dataset(Sys.glob("results/panel_monthly/snapshot=*/panel.parquet"))`.
