# Assumptions

These are the choices made in building the panel. Each says how it was checked and what changes if it is wrong.
"Checked against the workbook" means compared with the `Retail establishments` sheet of `CNPJ_Analysis.xlsx`
(SP, MG and RJ, September 2023–2026, 893,491 rows).

## Source and download

| # | Assumption | Checked | If wrong |
| --- | --- | --- | --- |
| A1 | The public share `YggdBLfdninEJX9` on arquivos.receitafederal.gov.br, linked in the workbook's guide, holds every monthly release. On 16 Dec 2026 it listed 44 folders, `2023-05` to `2026-12`, plus a `cnpj.tar.gz`. No releases before May 2023 are on it. | Listed through the share's WebDAV interface on 16 Dec 2026 | Point `RFB_SHARE_HOST` / `RFB_SHARE_TOKEN` at the new share |
| A2 | Each release has `Estabelecimentos0–9.zip`, `Municipios.zip` and `Cnaes.zip`, each zip holding one CSV with no header. | File names and sizes read from 2023-05, 2026-09 and 2026-12 | `download` stops and names the missing file |
| A3 | Estabelecimentos files follow Receita's 30-column layout: `;`-separated, every field quoted, Latin-1, dates as `YYYYMMDD`, `0` or blank for no date. | From Receita's metadata dictionary; confirmed on the real files, with no malformed lines in the first 280 million rows read | `invalid_rows` in `manifest.json` jumps; fix `ESTABELECIMENTOS_COLUMNS` in `layout.py` |
| A4 | A download is complete when its byte count equals the size the share reports. Receita publishes no checksums. | — | A corrupt zip fails at `extract` (bad CRC); delete it and download again |
| A5 | The `cnpj.tar.gz` at the share's root is not needed. | — | — |
| A5a | Where Receita posts a corrected copy beside a file (`EstabelecimentosN-<suffix>.zip`), the corrected copy is used. In 2023-08, `Estabelecimentos6.zip` and `Estabelecimentos7.zip` are truncated at the source (16% and 70% of their stated length), and corrected copies are on the share. | Every establishment file in all 44 releases was checked for a complete zip ending on 16 Dec 2026; only those two were damaged | A warning names the file used |
| A5b | Receita's server limits each connection to about 0.85 MB/s and sometimes answers with a broken page. Files are fetched in 128 MB segments over 12 parallel connections, and every request is retried. | Full national run | Lower `--workers` if the server starts refusing connections |

## Who is in the panel

| # | Assumption | Checked | If wrong |
| --- | --- | --- | --- |
| A6 | A store is in a snapshot when its status is 02 (*Ativa*) and its **primary** CNAE is one of 4712100, 4724500, 4711302, 4711301 or 4729602. A secondary CNAE never qualifies a store. | Exact on real data: September 2023 rebuilt from Receita's files gives the workbook's 231,999 SP/MG/RJ stores, CNPJ for CNPJ | Counts per snapshot differ from the workbook's |
| A7 | National by default. `--ufs` limits panel rows to some states, but stores that move to another state are still followed for the "next" columns. | — | — |
| A8 | Within a release a CNPJ appears once. If it appears twice, the first row is kept and the duplicate is logged. | — | Logged, never silent |
| A9 | CNPJs are kept as text. Receita issues alphanumeric CNPJs from July 2026, so CNPJs are never converted to numbers, and check digits are not re-validated. | — | — |

## Columns

| # | Assumption | Checked | If wrong |
| --- | --- | --- | --- |
| A10 | `Snapshot month` is the release folder's month, dated the 1st. The data cut is around the middle of the month: activity starts in the workbook run up to the 9th–14th of September. | Workbook | Timing is off by up to two weeks |
| A11 | "Next" means the next release in the panel: the next month (monthly mode) or the next September (September mode). Where a month is missing, the next columns span the gap, with a warning. | — | — |
| A12 | The "next" columns come from the CNPJ's row in the next release, whatever its status, activity or state. | 100% agreement in the mock test | — |
| A13 | `Deregistration date` = the next release's status date, when the next status is 08 (*Baixada*). | Workbook: present exactly when the status is 08 (46,488 rows) | — |
| A14 | `Counted dated deregistration?` in September mode: Yes when the next status is 08 and the deregistration is dated in a month strictly between the two releases (October of t to August of t+1). The rule was worked out from the workbook. | Matches all 46,488 deregistrations in the workbook | — |
| A15 | `Counted dated deregistration?` in **monthly** mode: no whole month lies between adjacent releases, so the window runs from the month after the snapshot up to and including the next release's month. This is my generalization. | Not checkable against the workbook | Change `in_window` in `build.py` |
| A16 | `Next active retail format` is filled only when the next status is 02. It is `Outside five formats` when the next primary CNAE is not a study code. | Workbook | — |
| A17 | `Secondary CNAEs` are rejoined as `"a, b, c"`, as in the workbook, whatever separator the raw file uses. Blank when none. | Workbook | — |
| A18 | A panel CNPJ missing from the next release is marked `Not in next release`. This should not happen, because closed CNPJs stay in the register. | — | Logged with a count per month |
| A19 | In monthly mode two column names change from "September" to "month": `Next month status` and `Active next month?`. | — | — |

## Municipalities

| # | Assumption | Checked | If wrong |
| --- | --- | --- | --- |
| A20 | Receita's municipality code is the SIAFI (TOM) code. The bundled crosswalk (`config/municipios_ibge_rfb.csv`, from the open `kelvins/municipios-brasileiros` list, 5,571 entries) maps it to the IBGE code. | Matches all 1,590 SP, MG and RJ codes in the workbook | Rows get a blank IBGE code; extend the crosswalk |
| A21 | Names use IBGE's current spelling. Eight names in SP and MG were corrected to match the workbook. `run.py crosswalk` refreshes all names from IBGE's API. | Workbook (all 1,590 now match) | Cosmetic only; codes are what to join on |
| A22 | Codes not in the crosswalk (e.g. establishments abroad) keep Receita's name and get a blank IBGE code. | — | — |

## Process

| # | Assumption | Checked | If wrong |
| --- | --- | --- | --- |
| A23 | Months are extracted oldest first. The follow-up set (every CNPJ ever in the panel) grows month by month, and `manifest.json` records which months each extract followed. `build` refuses to fill the "next" columns where this was broken. | Mock test | Re-extract later months with `--force` |
| A24 | Malformed CSV lines are skipped and counted, with up to three examples per file in the manifest. | Mock test (a planted bad line is caught) | — |
| A25 | Phone and email columns are dropped. Address fields are kept only in `extended.parquet`, for matching stores that change legal entity. | — | — |
| A26 | Only the establishment files are used. Firm name, size class and MEI/Simples status (in `Empresas` and `Simples`) are not yet joined. | — | Planned next |
| A27 | Releases before May 2023 are not covered. A 2014–2023 history needs reconstruction from opening and closure dates in a single release. | — | Planned as a separate module |

## Releases left out

| # | Release | Why | Effect |
| --- | --- | --- | --- |
| A28 | 2024-10 | `Estabelecimentos3.zip` holds a file named `F.K03200Y3.D41012.ESTABELE` with 6,298,367 rows that repeat another chunk instead of the usual 4,753,435-row Y3 chunk. About 37,000 food stores present in both September and November 2024 are missing from it, and 51,574 appear twice. Receita posted no corrected copy. | Listed in `config/defective_releases.csv`. `build` skips it, so the "next" columns for September 2024 point to November 2024. The extract is kept, so it can be used if Receita fixes the file. |

All 44 releases were checked file by file for this kind of problem (unexpected file names, or row counts other than 4,753,435 in files 1–9). Only 2024-10 failed. 2023-08 passed once its corrected copies were used (A5a).
