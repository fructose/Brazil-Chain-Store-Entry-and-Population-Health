# raw_data

These are the inputs to everything in `results/`. Nothing here is edited by hand.

| Path | What it is | Rows / size | In git? |
| --- | --- | --- | --- |
| `receita_extracts/YYYY-MM.parquet` | One file per monthly CNPJ release (44 files, 2023-05 to 2026-12). Each keeps two kinds of rows from that release's `Estabelecimentos` files. (1) **Panel rows:** active stores in the five food-retail formats, all of Brazil. (2) **Follow-up rows:** every row, whatever its status, activity or state, for a CNPJ that was a panel store in an earlier month. The column `in_panel` tells them apart. | 1.9 GB in all, about 1.3–2.2 million rows per month | No (too large) |
| `receita_state/ever_cnpjs.parquet`, `receita_state/manifest.json` | The scraper's state: every CNPJ ever in the panel (the follow-up set), and the per-month record of rows read. Needed to add new months without re-reading old ones. | 1,034,033 CNPJs | Manifest yes, parquet no |
| `cnpj_three_state_extract/CNPJ_Analysis.xlsx` | The original SP/MG/RJ September extract (2023–2026, 893,491 rows) that the panel was validated against | 63 MB | No (too large) |
| `reference/food_retail_cnaes.csv` | The five study CNAE codes and their formats | 5 rows | Yes |
| `reference/municipios_ibge_rfb.csv` | Crosswalk from Receita (SIAFI) municipality codes to IBGE codes and names | 5,571 rows | Yes |
| `reference/municipios_kelvins.csv` | The open municipality list the crosswalk was built from (kelvins/municipios-brasileiros) | 5,571 rows | Yes |
| `reference/defective_releases.csv` | Releases left out of the panel and why (2024-10) | 1 row | Yes |
| `reference/receita_dictionaries/2026-12/` | Receita's `Cnaes.zip` (activity names) and `Municipios.zip` (municipality names), from the December 2026 release | small | Yes |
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
