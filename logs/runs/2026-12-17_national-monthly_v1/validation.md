# Validation of the national panel

## Against CNPJ_Analysis.xlsx (SP, MG, RJ)

Each September release was rebuilt from Receita's raw files and compared with the workbook's stores. The
check counted the stores and compared the sets of CNPJs.

| Snapshot | Workbook | Rebuilt | In both | Only in one |
| --- | --- | --- | --- | --- |
| 2023-09 | 231,999 | 231,999 | 231,999 | 0 |
| 2024-09 | 210,431 | 210,431 | 210,431 | 0 |
| 2025-09 | 226,789 | 226,789 | 226,789 | 0 |
| 2026-09 | 224,272 | 224,272 | 224,272 | 0 |

The store counts by primary CNAE also match.

**Mock round trip.** Mock releases were written in Receita's file layout from 20,000 sampled CNPJs (53,540
store-years), and the pipeline was run on them. All 15 non-key columns matched the workbook 100%, including the
"Next September" columns. This used `scripts/cnpj-food-retail-panel/tests/`.

**Deregistration flag.** The workbook's `Counted dated deregistration?` rule was worked out from the data: a
deregistration dated in a month strictly between the two releases. It reproduces all 46,488 deregistrations in
the workbook.

## Other checks

- **File layout:** 2.86 billion rows were read across 44 releases with 0 malformed lines, confirming Receita's
  30-column layout.
- **Earlier figures:** the national single-store share of super- and hypermarkets is 63.3% in September 2023,
  as in the Nov 2026 proposal.
- **Source files:** all 442 `Estabelecimentos` files on the share were checked for a valid zip start and end.
  2023-08 files 6 and 7 are truncated, and corrected copies are used. 2024-10 file 3 holds the wrong chunk
  (6,298,367 rows instead of 4,753,435), so that release is left out.
