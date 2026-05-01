---
name: news-collector
version: 1.0.0
description: "Collects current AI and technology news from public web sources using native web search and fetch capabilities."
user-invocable: false
metadata:
  openclaw:
    requires:
      bins: [bash, python3]
      env: [PG_CONNECTION_STRING, ORG_ID, AGENT_ID, RUN_ID]
    primaryEnv: PG_CONNECTION_STRING
---

# News Collector

## I/O Contract

- **Input:** `/tmp/data-writer_${RUN_ID}.json`
- **Output:** `/tmp/news-collector_${RUN_ID}.json`
- **DB Write:** `result_news_candidates` via `scripts/data_writer.py` (conflict: source_url)

## Execute

```bash
bash {baseDir}/scripts/run.sh
```
