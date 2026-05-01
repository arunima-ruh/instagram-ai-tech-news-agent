---
name: run-summary-formatter
version: 1.0.0
description: "Builds a readable review summary for scheduled delivery and chat responses, including draft references and status details."
user-invocable: false
metadata:
  openclaw:
    requires:
      bins: [bash, python3]
      env: [PG_CONNECTION_STRING, ORG_ID, AGENT_ID, RUN_ID]
    primaryEnv: PG_CONNECTION_STRING
---

# Run Summary Formatter

## I/O Contract

- **Input:** `/tmp/instagram-draft-generator_${RUN_ID}.json`
- **Output:** `/tmp/run-summary-formatter_${RUN_ID}.json`
- **DB Write:** `result_content_runs` via `scripts/data_writer.py` (conflict: run_date,scheduled_time_label)

## Execute

```bash
bash {baseDir}/scripts/run.sh
```
