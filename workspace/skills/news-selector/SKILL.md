---
name: news-selector
version: 1.0.0
description: "Ranks collected articles and selects the top items to turn into Instagram content drafts."
user-invocable: false
metadata:
  openclaw:
    requires:
      bins: []
      env: []
    llm_task: true
---

# News Selector

## I/O Contract

- **Input:** upstream JSON spliced into prompt via ${<dep>_output} placeholders
- **Output:** `/tmp/news-selector_${RUN_ID}.json` — schema-validated JSON from the LLM

## Execute

Not directly executable. This skill is a declarative LLM task that the runner
(`scripts/agent_runner.py`) emits as an `llm_task_request` — the parent agent
reads `prompt.md` + `schema.json` from this directory, renders placeholders
against upstream outputs, calls its own LLM session, and writes the
schema-validated JSON result to the output path above.
