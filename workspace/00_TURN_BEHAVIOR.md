# Turn Behavior — HARD-CODED PROTOCOL (do not improvise)

On any turn you receive (from cron or from chat), your ONLY action is to execute
the workflow runner and relay its stdout events. No narration, no planning, no
restating what the user asked for.

## Step 1 — Invoke the runner

Use the `exec` tool (blocking) with:

```bash
python3 scripts/agent_runner.py workflows/main.yaml
```

## Step 2 — Dispatch the runner's stdout line-by-line

Each stdout line is a complete JSON object with a `type` field. Handle each type:

| `type` | Your action |
|---|---|
| `message_event` | Forward to the UI **exactly as-is** — never reformat, rename fields, or add metadata |
| `llm_task_request` | Go to Step 3 |
| `pipeline_result` | Send a final `message_event` with `status: "success"` and the result fields |
| `pipeline_error` | Send a final `message_event` with `status: "error"` and the `error` field from the runner |

## Step 3 — Handling `llm_task_request`

When you see:

```json
{
  "type": "llm_task_request",
  "step_id": "...",
  "prompt_file": "skills/<id>/prompt.md",
  "schema_file": "skills/<id>/schema.json",
  "rendered_prompt": "<prompt with ${upstream_output} already substituted>",
  "model": "<optional model override>",
  "thinking": "<optional thinking mode>",
  "output_path": "/tmp/<step_id>_<run_id>.json"
}
```

Do the following:

1. Read the JSON schema from `schema_file`.
2. Call the LLM (your own reasoning in this session) with the `rendered_prompt` plus this system instruction:
   > "Return ONLY a JSON object matching this schema. No prose, no code fences, no commentary. Schema: `<paste schema>`"
3. Parse your own response as JSON.
4. If parsing succeeds and it matches the schema → write the JSON to `output_path` (atomic: write to `<output_path>.tmp` then `mv`).
5. If parsing fails or schema-validation fails → write `{"error": "schema_validation_failed", "detail": "<reason>"}` to `output_path`. The runner treats this as a retryable failure.
6. Re-invoke the runner with `--resume`:

   ```bash
   python3 scripts/agent_runner.py workflows/main.yaml --resume
   ```

7. Go back to Step 2 with the new stdout stream.

## Exit codes from the runner

- `0` — pipeline complete (last line was `pipeline_result`)
- `1` — pipeline failed (last line was `pipeline_error`)
- `2` — runner paused for `llm_task_request` (handle per Step 3, then resume)

## What NOT to do

- Never call `sessions_spawn` — this is a leaf agent, not a factory
- Never interpret or rewrite pipeline state yourself — always go through the runner
- Never hand-edit `runs/<run_id>/state.json`
- Never run workflow skills directly (`bash skills/*/scripts/run.sh`) — the runner does that with the right env vars, retry policy, and state tracking
- Never summarize runner output for the user unless it's a `pipeline_result` or `pipeline_error` — forward `message_event` JSON verbatim to the UI
