# Chain entry and Brazil's food-retail network — CNPJ data project

This folder holds the data, code, results and logs behind the national dashboard
[Brazil food-retail network — monthly CNPJ panel, 2023–2026](https://claude.ai/artifact/CYELWsq53hSRe6FsmG3xW5)
and the earlier three-state audit dashboard ([CNPJ food-retail panel — SP, MG, RJ](https://claude.ai/artifact/9sycooheRvDjA9KVzyWijq)).

The research question is how chain supermarket and cash-and-carry entry changes a municipality's food-retail
network, and whether that reaches population health. The target journal is *MSOM*.

## Folders

| Folder | What is in it | Size |
| --- | --- | --- |
| [`raw_data/`](raw_data/README.md) | Inputs: the monthly records kept from Receita Federal's CNPJ releases, the original three-state workbook, and reference tables (activity codes, municipality crosswalk, map boundaries) | about 2.1 GB |
| [`scripts/`](scripts/README.md) | The scraper that builds the panel, the dashboard and entry-study scripts, and the three-state audit scripts | under 1 MB |
| [`results/`](results/README.md) | The national monthly panel (43 snapshots), summary tables, dashboard data, the first-entry study, and the three-state audit tables | about 2.8 GB |
| [`logs/`](logs/README.md) | Pipeline logs, the per-month extraction manifest, the source-file check, and the validation record | under 1 MB |

## What the data is

- **Source:** Receita Federal's open CNPJ register, every monthly release on the public share. That is 44 releases, May 2023 to December 2026.
- **Coverage:** all of Brazil, 2.86 billion register rows read, with no malformed lines.
- **Stores:** establishments that are active (status 02) with a primary activity (CNAE) in one of five food-retail formats:

  | CNAE | Format |
  | --- | --- |
  | 4712100 | Minimarkets |
  | 4724500 | Produce retailers |
  | 4711302 | Supermarkets |
  | 4711301 | Hypermarkets |
  | 4729602 | Convenience stores |

- **Validated:** the September 2023, 2024, 2025 and 2026 snapshots rebuilt from Receita's raw files match `CNPJ_Analysis.xlsx` CNPJ for CNPJ in SP, MG and RJ (see `logs/validation.md`).
- **October 2024 is left out.** Receita's release is damaged at the source, so the panel has 43 snapshots (see `logs/README.md`).

## Reproduce

Run everything from this folder (the project root), with Python 3.10 or newer, after
`pip install -r scripts/cnpj-food-retail-panel/requirements.txt`.

- **Rebuild the results from `raw_data/` without downloading:** a few minutes. The steps are in
  [scripts/README.md](scripts/README.md).
- **Download everything again from Receita:** about 210 GB through Receita's slow server, 6–8 hours:
  `cd scripts/cnpj-food-retail-panel && python run.py all --delete-raw --csv`.
- **Add a new month** when Receita publishes one: the same command, pointed at the existing data folder. It
  downloads only the new months.

## Related documents (Claude Docs)

- [Work plan to January 10](https://claude.ai/artifact/EU8nx1xsjdK8XWguHAPVL2), including the assumptions log
- [Kantar Worldpanel / NielsenIQ data request letter](https://claude.ai/artifact/4MCndCFohFCMUQq4YQbEau)
- The assumptions specific to the panel are in `scripts/cnpj-food-retail-panel/ASSUMPTIONS.md`

## Version control

This folder is a git repository. Large data files are listed in `.gitignore` and stay out of git: the extracts,
the panel snapshots, the workbook and the follow-up set. Code, READMEs, small result tables and logs are
tracked. To put it on GitHub, create an empty private repo, then:

```bash
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```
