# Chain entry and Brazil's food-retail network — CNPJ data project

This folder holds the data, code, results and logs behind the national dashboard
[Brazil food-retail network — monthly CNPJ panel, 2023–2026](https://claude.ai/artifact/CYELWsq53hSRe6FsmG3xW5)
and the earlier three-state audit dashboard ([CNPJ food-retail panel — SP, MG, RJ](https://claude.ai/artifact/9sycooheRvDjA9KVzyWijq)).

The research question is how chain supermarket and cash-and-carry entry changes a municipality's food-retail
network, and whether that reaches population health. The target journal is *MSOM*.

## Folders and the rules for each

| Folder | Rule | What is in it |
| --- | --- | --- |
| [`raw_data/`](raw_data/README.md) | **Read-only.** Nothing edits it, including scripts and AI agents. Files are write-protected. | Monthly records kept from Receita's CNPJ releases, the original three-state workbook, and reference tables (about 2.1 GB) |
| [`scripts/`](scripts/README.md) | Editable, version-controlled in git. | The scraper, dashboard and first-entry scripts, the three-state audit scripts, and `new_run.py` |
| [`results/`](results/README.md) | One dated, versioned folder per run (`YYYY-MM-DD_<label>_vN`). Never overwritten: a new run gets a new folder. | `2026-12-17_national-monthly_v1/` (the national panel and dashboard data); `2026-12-16_three-state-audit_v1/` |
| [`logs/`](logs/README.md) | Append only. | One run record per results folder (commands, parameters, code version, checks, changes and reasons, which file makes which figure), checksums, and `CHANGELOG.md` |

## How to answer "how did you make this figure?"

1. Find the figure's run folder: [results/README.md](results/README.md) lists each run and the dashboard built from it.
2. Open the matching run record in `logs/runs/`. Its last table maps each figure to its data file and the
   script that made it. Its command list rebuilds the whole run.
3. Check the inputs are unchanged: `sha256sum -c logs/runs/<run>/checksums_raw_data.sha256`.

## Starting a new run

```bash
python scripts/new_run.py <label>       # creates results/<today>_<label>_vN/ and logs/runs/<same>.md
# run the scripts with that folder as the argument, and fill in the run record as you go
```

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

- **Validated:** the September 2023, 2024, 2025 and 2026 snapshots rebuilt from Receita's raw files match `CNPJ_Analysis.xlsx` CNPJ for CNPJ in SP, MG and RJ (see `logs/runs/2026-12-17_national-monthly_v1/validation.md`).
- **October 2024 is left out.** Receita's release is damaged at the source, so the panel has 43 snapshots (see `logs/CHANGELOG.md`).

## Reproduce

Run everything from this folder (the project root), with Python 3.10 or newer, after
`pip install -r scripts/cnpj-food-retail-panel/requirements.txt`.

- **Rebuild a run from `raw_data/` without downloading:** a few minutes. Follow the run record's command list;
  [scripts/README.md](scripts/README.md) has the general steps.
- **Download everything again from Receita:** about 210 GB through Receita's slow server, 6–8 hours:
  `cd scripts/cnpj-food-retail-panel && python run.py all --delete-raw --csv`.
- **Add a new month** when Receita publishes one: see "Adding a new Receita month" in
  [scripts/README.md](scripts/README.md). It downloads only the new months and writes a new run folder.

## Related documents (Claude Docs)

- [Work plan to January 10](https://claude.ai/artifact/EU8nx1xsjdK8XWguHAPVL2), including the assumptions log
- [Kantar Worldpanel / NielsenIQ data request letter](https://claude.ai/artifact/4MCndCFohFCMUQq4YQbEau)
- The assumptions specific to the panel are in `scripts/cnpj-food-retail-panel/ASSUMPTIONS.md`

## Version control

This folder is a git repository. Large data files are listed in `.gitignore` and stay out of git: the extracts,
the panel snapshots, the workbook and the follow-up set. Code, READMEs, small result tables, run records and
checksums are tracked. Because the large files are not in git, keep a second copy of `raw_data/` and the
`panel_monthly/` folders somewhere else, such as a backup drive or shared cloud folder. The checksum files
let anyone confirm a copy is identical. To put it on GitHub, create an empty private repo, then:

```bash
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```
