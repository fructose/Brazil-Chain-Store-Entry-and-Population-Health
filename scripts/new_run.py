"""Start a new run: a dated, versioned results folder and its run record in logs/runs/.

  python scripts/new_run.py national-monthly        -> results/2027-01-05_national-monthly_v1/
                                                      logs/runs/2027-01-05_national-monthly_v1.md
Versions count up when the same label is run again on the same day (v2, v3, ...).
Results are never written into an existing run folder; every run gets its own.
"""
import datetime
import re
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 2 or not re.fullmatch(r"[a-z0-9-]+", sys.argv[1]):
    sys.exit("usage: python scripts/new_run.py <label in lowercase-with-dashes>")
label = sys.argv[1]
today = datetime.date.today().isoformat()
v = 1
while Path(f"results/{today}_{label}_v{v}").exists():
    v += 1
run = f"{today}_{label}_v{v}"
Path(f"results/{run}").mkdir(parents=True)
try:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "scripts"], capture_output=True, text=True).stdout.strip()
except Exception:
    commit, dirty = "unknown", ""
Path("logs/runs").mkdir(parents=True, exist_ok=True)
Path(f"logs/runs/{run}.md").write_text(f"""# Run record: {run}

- **Date:** {today}
- **Who:** <name>
- **Purpose:** <why this run, and what changed since the previous one>
- **Code version:** git commit `{commit}`{" (with uncommitted changes to scripts/ — commit them first)" if dirty else ""}
- **Inputs (read-only):** <files or folders in raw_data/ used>
- **Outputs:** `results/{run}/`

## Commands, in order

```bash
<paste every command exactly as run>
```

## Parameters

| Parameter | Value |
| --- | --- |
| | |

## Checks

- <what was verified, and the result>

## Changes and reasons

- <anything done differently from the previous run, and why; also add a line to logs/CHANGELOG.md>
""", encoding="utf-8")
print(f"results/{run}/")
print(f"logs/runs/{run}.md  <- fill this in as you go")
