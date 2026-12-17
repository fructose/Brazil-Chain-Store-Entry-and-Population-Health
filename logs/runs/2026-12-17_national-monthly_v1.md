# Run record: 2026-12-17_national-monthly_v1

- **Date:** 16 Dec 2026, 18:08 PT to 17 Dec 2026, 01:30 PT
- **Run by:** Claude, for Sanchita Das, in Claude's cloud workspace (Linux, 2 cores)
- **Purpose:** build the national monthly panel of active food-retail stores from every CNPJ release, plus the
  summary tables and data for the national dashboard.
- **Outputs:** `results/2026-12-17_national-monthly_v1/`
- **Dashboard built from it:** <https://claude.ai/artifact/CYELWsq53hSRe6FsmG3xW5>
- **Detailed logs:** `logs/runs/2026-12-17_national-monthly_v1/`

## Inputs

| Input | Where | Version / check |
| --- | --- | --- |
| Receita Federal CNPJ releases 2023-05 to 2026-12 (44) | <https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9> | Listed 16 Dec 2026; every file checked (`source_file_check.json`) |
| What was kept from them | `raw_data/receita_extracts/*.parquet`, `raw_data/receita_state/` | SHA-256 in `checksums_raw_data.sha256` |
| Reference tables | `raw_data/reference/` | Same checksum file |

## Code and environment

| Item | Value |
| --- | --- |
| Scraper | `scripts/cnpj-food-retail-panel/`, final code = scraper commit `9e6986d` (17 Dec 01:19), kept in this repo's first commit |
| Dashboard and entry-study scripts | `scripts/dashboard/prep.py`, `scripts/dashboard/entry_study.py` |
| Python and libraries | Python 3.13.18, pyarrow 26.0.1, pandas 3.0.5, requests 2.34.2 |

## Commands, in order

Run from `scripts/cnpj-food-retail-panel/`. In the cloud workspace the data folder was `/home/claude/natl`; it is
written `<work>` below.

```bash
# 1. 18:08: first start; stopped at 18:12 to switch to segmented parallel downloads (commit 362fc5a)
python -u run.py all --data-dir <work> --delete-raw --csv --workers 10
# 2. 18:12: restart; stopped at 2023-08 on a truncated source file (BadZipFile)
python -u run.py all --data-dir <work> --delete-raw --csv --workers 12
# 3. 19:06: restart after the scraper learned to use Receita's corrected files; ran to 2026-12, then was
#    stopped in the build step when 2024-10 turned out to be damaged at the source
python -u run.py all --data-dir <work> --delete-raw --csv --workers 12
# 4. 01:08: after adding config/defective_releases.csv (commit 9e6986d), build and summarise
python run.py build     --data-dir <work> --csv
python run.py aggregate --data-dir <work>
# 5. Dashboard data and first-entry study (from the project root; these are today's script names)
python scripts/dashboard/prep.py        results/2026-12-17_national-monthly_v1
python scripts/dashboard/entry_study.py results/2026-12-17_national-monthly_v1
```

`all` resumes where it stopped, so the restarts re-downloaded nothing that was already extracted.

## Parameters

| Parameter | Value | Why |
| --- | --- | --- |
| Releases | all on the share, 2023-05 to 2026-12 | The full available history |
| States | all (no `--ufs`) | National panel |
| Frequency | monthly | One snapshot per release |
| Food formats (primary CNAE) | 4712100, 4724500, 4711302, 4711301, 4729602 | Same as `CNPJ_Analysis.xlsx` |
| Active | registration status 02 | Same as the workbook |
| Chain | CNPJ root with 10+ super/hypermarkets nationally in some snapshot | Matches the proposal's definition |
| Left out | 2024-10 | Damaged at the source (see Changes) |
| Downloads | 128 MB segments, 12 connections | Receita limits each connection to about 0.85 MB/s |

## Checks

- **Source files:** all 442 `Estabelecimentos` files checked for a valid zip start and end. Only 2023-08 files
  6 and 7 failed; corrected copies were used.
- **File layout:** 2.86 billion rows read, with 0 malformed lines.
- **Against the workbook:** the September 2023–2026 snapshots match `CNPJ_Analysis.xlsx` CNPJ for CNPJ in SP, MG
  and RJ (`validation.md`).
- **Rebuild from `raw_data/` alone (17 Dec, 13:45–14:05):** `build` and `aggregate` were rerun in a scratch
  folder following `scripts/README.md`. All 86 panel files (`panel.parquet`, `extended.parquet` for 43 months)
  hold identical data and all 8 summary tables are byte-identical. The dashboard data (13 files) and entry
  study, regenerated into a scratch run folder, are byte-identical too. The first attempt differed for 20 stores
  registered abroad, whose municipality name comes from each release's `Municipios.zip`; those lists were then
  added to `raw_data/` (see CHANGELOG).
- **Checksums:** `checksums_raw_data.sha256` (inputs) and `checksums_results.sha256` (outputs), in
  `logs/runs/2026-12-17_national-monthly_v1/`.

## Changes and reasons

| When | Change | Reason |
| --- | --- | --- |
| 16 Dec 18:12 | Downloads split into 128 MB segments over 12 connections | A single connection ran at 0.85 MB/s; the largest file alone would have taken 45 minutes |
| 16 Dec 19:06 | Corrected files (`…-RF0819000032530.zip`) preferred when Receita posts them | 2023-08 files 6 and 7 are truncated on the share |
| 17 Dec 01:08 | 2024-10 left out of the panel (`raw_data/reference/defective_releases.csv`) | File 3 repeats another chunk, so about 37,000 food stores are missing from it. Receita has posted no fix. |
| 17 Dec 01:28 | Stores registered abroad (`UF = EX`, 23 stores) dropped from the state chart | Not a Brazilian state |

## How each dashboard figure is produced

| Dashboard element | Data file in `results/2026-12-17_national-monthly_v1/` | Made by |
| --- | --- | --- |
| Headline numbers, stores by format | `dashboard_data/nat_stocks.csv`, `span.csv` | `prep.py` from `summary_tables/stocks_uf.csv` (`run.py aggregate`) |
| Monthly entries and exits | `dashboard_data/nat_flows.csv` | `prep.py` from `summary_tables/flows_uf.csv` |
| Change by state | `dashboard_data/uf_change.csv` | `prep.py` from `summary_tables/stocks_uf.csv` |
| Municipality map | `dashboard_data/map_munis.json`, `map_states.json` | `prep.py` from `summary_tables/municipality.csv`, `first_chain_entry.csv` and `raw_data/reference/geo/` |
| Activity profiles, exit rates, top codes | `nat_profiles.csv`, `profile_exit_rates.csv`, `top_secondary.csv` | `prep.py` from `summary_tables/` and `raw_data/reference/receita_dictionaries/` |
| Chain shares, first entries, treatment groups | `chains.csv`, `first_entries.csv`, `treat_groups.csv` | `prep.py` from `summary_tables/` |
| Proximity stores around first entry | `entry_study.csv` | `entry_study.py` from `panel_monthly/` |
| Numbers in `findings.md` | the files above | Written from them on 17 Dec |
