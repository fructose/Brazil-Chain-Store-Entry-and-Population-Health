# logs

A record of how the national panel was built (16–17 Dec 2026), and of every check on the source files.

| File | What it records |
| --- | --- |
| `pipeline_run.log` | The scraper's own log: every download, every extracted file with its row count, every month built, and every warning |
| `pipeline_stdout.log` | The console output of the full run, including two restarts (a corrupt source file in 2023-08, and a worker restart) |
| `aggregate.log` | The summary-table step |
| `extract_manifest.json` | Per month: rows read per source file, panel rows, follow-up rows, malformed lines, and which earlier months were followed. 2.86 billion rows read; 0 malformed. |
| `source_file_check.json` | A check of every `Estabelecimentos` file on Receita's share (442 files) for a valid zip start and end |
| `validation.md` | The checks of the rebuilt panel against `CNPJ_Analysis.xlsx` and the source defects found |

## Events during the run

| When (PT) | What happened | What was done |
| --- | --- | --- |
| 16 Dec, 18:02 | Receita's server limits each connection to about 0.85 MB/s | Switched to 128 MB segments over 12 parallel connections (about 10 MB/s) |
| 16 Dec, 19:15 | 2023-08 `Estabelecimentos6.zip` failed to open: truncated at the source (57 MB of 359 MB) | Found corrected copies on the share; the scraper now prefers a corrected copy |
| 16 Dec, 19:20 | Every file on the share checked | Only 2023-08 files 6 and 7 were damaged |
| 17 Dec, 01:07 | 2024-10 had 51,574 duplicated stores; file 3 repeats another chunk, and about 37,000 stores are missing | Release left out of the panel (`raw_data/reference/defective_releases.csv`) |
| 17 Dec, 01:28 | Panel and summary tables complete | Dashboard published |
