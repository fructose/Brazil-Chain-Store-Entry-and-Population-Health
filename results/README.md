# results

Everything here is produced by `scripts/` from `raw_data/`. **Each run has its own folder, named
`YYYY-MM-DD_<label>_vN`, and a run folder is never changed after the run.** A rerun, a fix or a new month goes
into a new folder (`python scripts/new_run.py <label>`); the old one stays so earlier figures can still be
traced. Every folder has a run record of the same name in [`logs/runs/`](../logs/runs/) giving the commands,
parameters, code version, checks, and which file makes which figure.

| Run | What it is | Dashboard |
| --- | --- | --- |
| [`2026-12-17_national-monthly_v1/`](2026-12-17_national-monthly_v1/) | **The national panel**, all states, 43 monthly releases, with summary tables, dashboard data, the first-entry study and [findings](2026-12-17_national-monthly_v1/findings.md) | [national](https://claude.ai/artifact/CYELWsq53hSRe6FsmG3xW5) |
| [`2026-12-16_three-state-audit_v1/`](2026-12-16_three-state-audit_v1/) | Audit and analysis of the SP/MG/RJ workbook `CNPJ_Analysis.xlsx` | [three states](https://claude.ai/artifact/9sycooheRvDjA9KVzyWijq) |

## Inside the national run

| Path | What it is | In git? |
| --- | --- | --- |
| `panel_monthly/snapshot=YYYY-MM/panel.parquet` | One row per active food-retail store per monthly release, 43 snapshots (2023-05 to 2026-12, without 2024-10), about 605,000–679,000 stores each. Same 17 columns as `CNPJ_Analysis.xlsx`; in monthly mode two names read "month" instead of "September": `Next month status`, `Active next month?`. | No (2.8 GB) |
| `panel_monthly/snapshot=YYYY-MM/extended.parquet` | Same stores with trading name, head-office flag, status date and reason, and full address | No |
| `panel_monthly/snapshot=YYYY-MM/panel_YYYY-MM.csv.gz` | CSV copy of `panel.parquet`, for Stata or Excel | No |
| `panel_monthly/summary_counts.csv` | Stores per snapshot, state and format | Yes |
| `summary_tables/` | Stocks by state and format; monthly entries and exits by cause; activity profiles; exit rates by profile; top secondary codes; chain shares; municipality counts; each municipality's first chain entry | Yes |
| `dashboard_data/` | The exact files the national dashboard reads | Yes |
| `entry_study/` | Proximity stores around first chain entries (122 municipalities) | Yes |
| `findings.md` | Headline findings, written from the files above | Yes |

## Inside the three-state audit

`tables/` (stocks, flows, chain shares, the municipality-year panel for the power analysis, activity profiles)
and `dashboard_data/` (the files that dashboard reads, including the audit findings `audit.json`). Its `work/`
folder is a scratch copy of the workbook and is not kept in git.

## Reading the panel

```python
import pandas as pd
from pathlib import Path
RUN = Path("results/2026-12-17_national-monthly_v1")
parts = sorted((RUN / "panel_monthly").glob("snapshot=*/panel.parquet"))
panel = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)    # all 43 snapshots
sp_2026 = pd.read_parquet(RUN / "panel_monthly/snapshot=2026-12/panel.parquet").query("`State (UF)` == 'SP'")
```

In R: `arrow::open_dataset(Sys.glob("results/2026-12-17_national-monthly_v1/panel_monthly/snapshot=*/panel.parquet"))`.

The panel snapshots are not in git. Check a copy with
`sha256sum -c logs/runs/2026-12-17_national-monthly_v1/checksums_results.sha256` from the project root.
