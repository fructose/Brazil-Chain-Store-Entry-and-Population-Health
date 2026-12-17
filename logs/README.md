# logs

How every result was made, and why anything changed. Logs are only added to, never edited after the fact.

| Path | What it records |
| --- | --- |
| [`CHANGELOG.md`](CHANGELOG.md) | Every decision that changed data, code or results: date, what, why, where it is documented |
| `runs/<run>.md` | **The run record** for `results/<run>/`: who, when, purpose, inputs, code version and library versions, every command in order, parameters, checks, changes and reasons, and a table of which file and script make each dashboard figure. Start one with `python scripts/new_run.py <label>`. |
| `runs/<run>/` | Machine logs and checksums for that run, where it has them |

## The national run's files (`runs/2026-12-17_national-monthly_v1/`)

| File | What it records |
| --- | --- |
| `pipeline_run.log` | The scraper's log: every download, every extracted file with its row count, every month built, every warning |
| `pipeline_stdout.log` | Console output of the full run, including the restarts |
| `aggregate.log` | The summary-table step |
| `extract_manifest.json` | Per month: rows read per source file, panel rows, follow-up rows, malformed lines. 2.86 billion rows read; 0 malformed. |
| `source_file_check.json` | A check of all 442 `Estabelecimentos` files on Receita's share for a valid zip start and end |
| `validation.md` | Checks of the panel against `CNPJ_Analysis.xlsx`, and the source defects found |
| `checksums_raw_data.sha256` | SHA-256 of every file in `raw_data/` at the time of the run |
| `checksums_results.sha256` | SHA-256 of every file in `results/2026-12-17_national-monthly_v1/` |

Check a copy with `sha256sum -c <file>` from the project root (on a Mac: `shasum -a 256 -c <file>`).
