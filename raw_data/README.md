# raw_data

These are the inputs to everything in `results/`. **This folder is read-only.** Its files are
write-protected, no script writes here, and no person or AI agent should change them. Scripts read from here
and write only to a run folder in `results/`.

**Adding raw data** (for example, a new monthly release):

1. Download or extract it in a scratch folder (`_work/`, which git ignores).
2. Unlock the folder with `chmod -R u+w raw_data`.
3. Copy the new files in, without changing existing ones.
4. Lock it again with `chmod -R a-w raw_data`.
5. Add a line to `logs/CHANGELOG.md` and the new files' checksums to the run record.

**Copies:** the extracts here exist only on this computer (Claude's cloud copy expires in about 30 days).
Keep a second copy elsewhere, and give collaborators and agents a copy rather than this folder. To check a copy
is identical, run `sha256sum -c logs/runs/2026-12-17_national-monthly_v1/checksums_raw_data.sha256` from the
project root. Receita's original zips stay available on its public share, and the original workbook is
yours.

| Path | What it is | Rows / size | In git? |
| --- | --- | --- | --- |
| `receita_extracts/YYYY-MM.parquet` | One file per monthly CNPJ release (44 files, 2023-05 to 2026-12). Each keeps two kinds of rows from that release's `Estabelecimentos` files. (1) **Panel rows:** active stores in the five food-retail formats, all of Brazil. (2) **Follow-up rows:** every row, whatever its status, activity or state, for a CNPJ that was a panel store in an earlier month. The column `in_panel` tells them apart. | 1.9 GB in all, about 1.3–2.2 million rows per month | No (too large) |
| `receita_state/ever_cnpjs.parquet`, `receita_state/manifest.json` | The scraper's state: every CNPJ ever in the panel (the follow-up set), and the per-month record of rows read. Needed to add new months without re-reading old ones. | 1,034,033 CNPJs | Manifest yes, parquet no |
| `cnpj_three_state_extract/CNPJ_Analysis.xlsx` | The original SP/MG/RJ September extract (2023–2026, 893,491 rows) that the panel was validated against | 63 MB | No (too large) |
| `reference/food_retail_cnaes.csv` | The five study CNAE codes and their formats | 5 rows | Yes |
| `reference/municipios_ibge_rfb.csv` | Crosswalk from Receita (SIAFI) municipality codes to IBGE codes and names | 5,571 rows | Yes |
| `reference/municipios_kelvins.csv` | The open municipality list the crosswalk was built from (kelvins/municipios-brasileiros) | 5,571 rows | Yes |
| `reference/defective_releases.csv` | Releases left out of the panel and why (2024-10) | 1 row | Yes |
| `reference/receita_dictionaries/YYYY-MM/` | Receita's `Cnaes.zip` (activity names) and `Municipios.zip` (municipality names) from each of the 44 releases. The panel build uses each month's municipality list to name stores registered abroad (`UF = EX`); the dashboard uses the 2026-12 activity names. | 3 MB | Yes |
| `reference/geo/` | Map boundaries: `br_municipalities.json` and `br_states.json` (all of Brazil, simplified and projected for the dashboard); `mun31/33/35.json` (MG, RJ, SP GeoJSON used by the three-state map). From IBGE meshes via tbrugz/geodata-br. | 23 MB | Yes |

## Not stored here

**Receita's raw monthly zips** are not stored: 44 releases × about 5 GB, or about 210 GB. The scraper deleted
each month's zips after extracting it. To download them again, see `scripts/cnpj-food-retail-panel/README.md`.
The source is <https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9>.

## Known problems in the source files

- **2023-08:** `Estabelecimentos6.zip` and `Estabelecimentos7.zip` are truncated on Receita's share. Corrected
  copies (`…-RF0819000032530.zip`) are posted beside them, and the extract here was built from those.
- **2024-10:** `Estabelecimentos3.zip` holds a chunk that repeats another one. About 37,000 food stores are missing
  from that release, and 51,574 appear twice. The extract is kept here as it came, but the panel leaves
  this month out.
