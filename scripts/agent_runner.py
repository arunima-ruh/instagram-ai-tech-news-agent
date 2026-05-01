#!/usr/bin/env python3
"""
agent_runner.py — Deterministic executor for a generated OpenClaw agent's workflow.

Reads workflows/main.yaml (v2) and executes steps in topological order.
One invocation = one run. Each run gets its own runs/<run_id>/ state dir.

Action types:
  run_script        subprocess execution of a skill's run.sh
  llm_task          emit llm_task_request to stdout + exit 2; parent LLM makes the call
  webhook_delivery  HTTP POST with retry on 5xx/429/network errors
  db_write          subprocess call to scripts/data_writer.py
  callback          emit pipeline_result from a completion file

Stdout protocol:
  {"type": "message_event", ...}      UI progress
  {"type": "llm_task_request", ...}   runner paused for LLM task
  {"type": "pipeline_result", ...}    pipeline complete
  {"type": "pipeline_error", ...}     terminal failure

Exit codes:
  0  pipeline complete
  1  pipeline failed
  2  paused for llm_task_request (parent must call LLM, write output, --resume)

Usage:
  python3 scripts/agent_runner.py workflows/main.yaml
  python3 scripts/agent_runner.py workflows/main.yaml --run-id <id> --resume
  python3 scripts/agent_runner.py workflows/main.yaml --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import socket
import string
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print(json.dumps({
        "type": "pipeline_error",
        "step_id": "bootstrap",
        "error": "pyyaml not installed — run: pip install -r requirements.txt",
    }), flush=True)
    sys.exit(1)

try:
    import jsonschema  # type: ignore
    _JSONSCHEMA_AVAILABLE = True
except ImportError:
    _JSONSCHEMA_AVAILABLE = False


DEFAULT_RETENTION_KEEP_LAST = 10
DEFAULT_TIMEOUT_MS = 120_000
DEFAULT_RETRIES = 2
DEFAULT_BACKOFF_MS = 5_000


# ── Utilities ──────────────────────────────────────────────────────────────


def now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat(timespec="seconds")


def new_run_id() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def emit(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def emit_message_event(status: str, title: str, message: str, phase: str = "run") -> None:
    emit({
        "type": "message_event",
        "status": status,
        "title": title,
        "message": message,
        "next_step": {"action": "wait", "label": title, "requires_input": False},
        "metadata": {"phase": phase},
    })


def emit_pipeline_result(result: dict[str, Any]) -> None:
    emit({"type": "pipeline_result", "status": "complete", **result})


def emit_pipeline_error(step_id: str, error_message: str) -> None:
    emit({"type": "pipeline_error", "step_id": step_id, "error": error_message})


def emit_llm_task_request(
    step_id: str,
    prompt_file: str,
    schema_file: str,
    rendered_prompt: str,
    model: str | None,
    thinking: str | None,
    output_path: str,
) -> None:
    emit({
        "type": "llm_task_request",
        "step_id": step_id,
        "prompt_file": prompt_file,
        "schema_file": schema_file,
        "rendered_prompt": rendered_prompt,
        "model": model,
        "thinking": thinking,
        "output_path": output_path,
    })


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    os.replace(tmp, path)


def get_by_dotted_path(obj: Any, path: str) -> Any:
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


class AgentTemplate(string.Template):
    """string.Template with dots allowed in identifiers (for ${env.VAR})."""

    idpattern = r"(?a:[_a-zA-Z][._a-zA-Z0-9]*)"


# ── Paths ──────────────────────────────────────────────────────────────────


class Paths:
    def __init__(self, system_dir: Path, workflow_yaml: Path, run_id: str) -> None:
        self.system_dir = system_dir.resolve()
        self.yaml = workflow_yaml.resolve()
        self.run_id = run_id
        self.runs_dir = self.system_dir / "runs"
        self.run_dir = self.runs_dir / run_id
        self.state = self.run_dir / "state.json"

    def step_output(self, step_id: str) -> Path:
        return Path(f"/tmp/{step_id}_{self.run_id}.json")

    def step_complete(self, step_id: str) -> Path:
        return self.run_dir / f"stage-{step_id}-complete.json"

    def step_failed(self, step_id: str) -> Path:
        return self.run_dir / f"stage-{step_id}-failed.json"

    def step_touch(self, step_id: str) -> Path:
        return self.run_dir / f"step-{step_id}-done.touch"

    def resolve(self, p: str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else (self.system_dir / path)


# ── Runs lifecycle ─────────────────────────────────────────────────────────


def prune_runs_dir(runs_dir: Path, keep_last: int) -> None:
    if not runs_dir.is_dir():
        return
    dirs = sorted(
        [d for d in runs_dir.iterdir() if d.is_dir()],
        key=lambda d: d.stat().st_mtime,
    )
    if len(dirs) <= keep_last:
        return

    def has_failure(d: Path) -> bool:
        return any(d.glob("stage-*-failed.json"))

    most_recent_failed: Path | None = None
    for d in reversed(dirs):
        if has_failure(d):
            most_recent_failed = d
            break

    to_delete = dirs[: len(dirs) - keep_last]
    for d in to_delete:
        if d == most_recent_failed:
            continue
        shutil.rmtree(d, ignore_errors=True)


# ── Pipeline & state loading ───────────────────────────────────────────────


def load_pipeline(paths: Paths) -> dict[str, Any]:
    if not paths.yaml.is_file():
        emit_pipeline_error("bootstrap", f"workflow YAML not found: {paths.yaml}")
        sys.exit(1)
    try:
        data = yaml.safe_load(paths.yaml.read_text())
    except yaml.YAMLError as e:
        emit_pipeline_error("bootstrap", f"workflow YAML invalid: {e}")
        sys.exit(1)
    if not isinstance(data, dict) or "steps" not in data:
        emit_pipeline_error("bootstrap", "workflow YAML missing top-level 'steps' array")
        sys.exit(1)
    if data.get("version") != 2:
        emit_pipeline_error(
            "bootstrap",
            f"unsupported workflow version: {data.get('version')!r}; expected 2",
        )
        sys.exit(1)
    return data


def validate_pipeline(pipeline: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    seen: set[str] = set()
    known_types = {"run_script", "llm_task", "webhook_delivery", "db_write", "callback"}
    for i, step in enumerate(pipeline["steps"]):
        sid = step.get("id")
        if not sid:
            errs.append(f"step[{i}] missing 'id'")
            continue
        if sid in seen:
            errs.append(f"duplicate step id: {sid}")
        seen.add(sid)
        if step.get("type") not in known_types:
            errs.append(f"step '{sid}' has unknown type: {step.get('type')!r}")
    for step in pipeline["steps"]:
        for dep in step.get("wait_for", []) or []:
            if dep not in seen:
                errs.append(f"step '{step['id']}' wait_for references unknown step: {dep}")
    return errs


def initial_state(pipeline: dict[str, Any], run_id: str, paths: Paths) -> dict[str, Any]:
    return {
        "version": "1.0",
        "run_id": run_id,
        "workflow_yaml": str(paths.yaml),
        "started_at": now_iso(),
        "last_updated": now_iso(),
        "current_step_index": 0,
        "steps": {
            step["id"]: {
                "status": "pending",
                "started_at": None,
                "completed_at": None,
                "attempts": 0,
            }
            for step in pipeline["steps"]
        },
    }


def load_state(paths: Paths) -> dict[str, Any] | None:
    if not paths.state.is_file():
        return None
    try:
        return json.loads(paths.state.read_text())
    except json.JSONDecodeError:
        return None


def save_state(state: dict[str, Any], paths: Paths) -> None:
    state["last_updated"] = now_iso()
    atomic_write_json(paths.state, state)


def mark(state: dict[str, Any], step_id: str, status: str) -> None:
    entry = state["steps"][step_id]
    entry["status"] = status
    if status == "in_progress" and not entry["started_at"]:
        entry["started_at"] = now_iso()
    if status in ("complete", "failed"):
        entry["completed_at"] = now_iso()


# ── Template rendering ─────────────────────────────────────────────────────


def build_template_context(state: dict[str, Any], paths: Paths) -> dict[str, str]:
    """Build the substitution context for AgentTemplate.

    For each completed step's output JSON, expose three styles so any of these
    intuitive references resolves correctly:
      ${<sid>_output}                → raw JSON file contents
      ${<sid>_<field>}               → top-level field (snake_case-keyed)
      ${<sid>_output.<field>}        → top-level field (dot-notation, including
                                       nested paths like .user.name)

    The dot-notation style was added because (per N3 review) users intuitively
    write ${slack_reminder_drafter_output.slack_message_text}; without this the
    placeholder fell back to the raw JSON, which Slack's webhook then double-
    encoded inside its {"text": ...} envelope, returning 400 invalid_payload.
    """
    ctx: dict[str, str] = {"RUN_ID": paths.run_id}
    for sid, entry in state["steps"].items():
        if entry["status"] != "complete":
            continue
        out_path = paths.step_output(sid)
        if not out_path.is_file():
            continue
        raw = out_path.read_text()
        key = sid.replace("-", "_")
        ctx[f"{key}_output"] = raw
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            _populate_dotpath_keys(ctx, dot_prefix=f"{key}_output", data=data, max_depth=4)
            # Backwards-compat: also populate top-level snake_case keys so
            # ${X_field} keeps working alongside ${X_output.field}.
            for k, v in data.items():
                ctx[f"{key}_{k}"] = (
                    json.dumps(v) if isinstance(v, (dict, list)) else str(v)
                )
    for k, v in os.environ.items():
        ctx[f"env.{k}"] = v
    return ctx


def _populate_dotpath_keys(
    ctx: dict[str, str], dot_prefix: str, data: Any, max_depth: int
) -> None:
    """Walk a nested dict, exposing every leaf at <dot_prefix>.<a>.<b>.<c>.

    Containers (dicts / lists) are also exposed as JSON strings at their dotted
    path so a template can reference a whole subtree. max_depth bounds the walk
    to prevent context bloat on huge LLM outputs.
    """
    if max_depth <= 0 or not isinstance(data, dict):
        return
    for k, v in data.items():
        path = f"{dot_prefix}.{k}"
        if isinstance(v, (dict, list)):
            ctx[path] = json.dumps(v)
            if isinstance(v, dict):
                _populate_dotpath_keys(ctx, path, v, max_depth - 1)
        else:
            ctx[path] = str(v)


def render_template(template_str: str, context: dict[str, str]) -> str:
    return AgentTemplate(template_str).safe_substitute(context)


# ── Prerequisite / idempotency ─────────────────────────────────────────────


def verify_prerequisites(step: dict[str, Any], state: dict[str, Any]) -> str | None:
    for dep in step.get("wait_for", []) or []:
        dep_entry = state["steps"].get(dep)
        if not dep_entry:
            return f"wait_for references unknown step: {dep}"
        if dep_entry["status"] != "complete":
            return f"wait_for '{dep}' is not complete (status={dep_entry['status']})"
    return None


def is_idempotent_complete(step: dict[str, Any], paths: Paths) -> bool:
    if step["type"] == "run_script":
        return paths.step_touch(step["id"]).is_file()
    return paths.step_complete(step["id"]).is_file()


def write_step_complete(step_id: str, result: dict[str, Any], paths: Paths) -> None:
    atomic_write_json(
        paths.step_complete(step_id),
        {
            "step_id": step_id,
            "status": "complete",
            "run_id": paths.run_id,
            "timestamp": now_iso(),
            "result": result,
            "error": None,
        },
    )


def write_step_failed(step_id: str, error_msg: str, attempts: int, paths: Paths) -> None:
    atomic_write_json(
        paths.step_failed(step_id),
        {
            "step_id": step_id,
            "status": "failed",
            "run_id": paths.run_id,
            "timestamp": now_iso(),
            "attempts": attempts,
            "error": {"message": error_msg},
            "result": None,
        },
    )


# ── Action executors ───────────────────────────────────────────────────────


def build_run_script_env(step: dict[str, Any], paths: Paths) -> dict[str, str]:
    env = os.environ.copy()
    env["RUN_ID"] = paths.run_id
    env["SKILL_ID"] = step["id"]
    env["PROJECT_ROOT"] = str(paths.system_dir)
    env["OUTPUT_FILE"] = str(paths.step_output(step["id"]))

    deps = step.get("wait_for", []) or []
    for dep in deps:
        env[f"INPUT_{dep.replace('-', '_')}_FILE"] = str(paths.step_output(dep))
    if deps:
        env["INPUT_FILE"] = str(paths.step_output(deps[0]))
    return env


def execute_run_script(
    step: dict[str, Any], paths: Paths, context: dict[str, str]
) -> tuple[bool, str]:
    command = step.get("command")
    if not command:
        return False, "run_script step missing 'command'"
    args_raw = step.get("args", []) or []

    cmd_resolved = render_template(command, context)
    args_resolved = [render_template(a, context) for a in args_raw]

    timeout_ms = step.get("timeout_ms", DEFAULT_TIMEOUT_MS)
    timeout_s = max(1, timeout_ms // 1000)
    env = build_run_script_env(step, paths)

    cmd_path = Path(cmd_resolved)
    if not cmd_path.is_absolute():
        cmd_path = paths.system_dir / cmd_path
    invoke = [str(cmd_path), *args_resolved] if cmd_path.is_file() else [cmd_resolved, *args_resolved]

    try:
        result = subprocess.run(
            invoke,
            cwd=str(paths.system_dir),
            env=env,
            timeout=timeout_s,
            capture_output=True,
            text=True,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"timed out after {timeout_s}s"
    except FileNotFoundError as e:
        return False, f"command not found: {e}"

    if result.returncode != 0:
        err_txt = (result.stderr or result.stdout or "").strip()[-800:]
        return False, f"exit {result.returncode}: {err_txt}"

    paths.step_touch(step["id"]).parent.mkdir(parents=True, exist_ok=True)
    paths.step_touch(step["id"]).write_text(now_iso())
    return True, ""


def execute_llm_task(
    step: dict[str, Any],
    paths: Paths,
    state: dict[str, Any],
    context: dict[str, str],
    is_resume: bool,
) -> tuple[str, str]:
    """Returns ('paused', '') to signal exit 2, ('success', '') on resume hit,
    or ('failed', err) on schema/parse failure."""
    sid = step["id"]
    prompt_file = step.get("prompt_file")
    schema_file = step.get("schema_file")
    if not prompt_file or not schema_file:
        return "failed", "llm_task missing 'prompt_file' or 'schema_file'"

    prompt_path = paths.resolve(prompt_file)
    schema_path = paths.resolve(schema_file)
    if not prompt_path.is_file():
        return "failed", f"prompt_file not found: {prompt_path}"
    if not schema_path.is_file():
        return "failed", f"schema_file not found: {schema_path}"

    output_path = paths.step_output(sid)

    if is_resume and output_path.is_file():
        try:
            data = json.loads(output_path.read_text())
        except json.JSONDecodeError as e:
            return "failed", f"LLM output is not valid JSON: {e}"
        try:
            schema = json.loads(schema_path.read_text())
        except json.JSONDecodeError as e:
            return "failed", f"schema_file is not valid JSON: {e}"
        err = validate_against_schema(data, schema)
        if err:
            return "failed", f"LLM output failed schema validation: {err}"
        write_step_complete(sid, {"output_path": str(output_path), "schema_valid": True}, paths)
        return "success", ""

    base_prompt = prompt_path.read_text()
    input_template = step.get("input_template", "")
    rendered_prompt = render_template(base_prompt, context)
    if input_template:
        rendered_prompt = rendered_prompt + "\n\n" + render_template(input_template, context)

    emit_llm_task_request(
        step_id=sid,
        prompt_file=str(prompt_path),
        schema_file=str(schema_path),
        rendered_prompt=rendered_prompt,
        model=step.get("model"),
        thinking=step.get("thinking"),
        output_path=str(output_path),
    )
    return "paused", ""


def validate_against_schema(data: Any, schema: dict[str, Any]) -> str | None:
    if _JSONSCHEMA_AVAILABLE:
        try:
            jsonschema.validate(instance=data, schema=schema)
            return None
        except jsonschema.ValidationError as e:  # type: ignore[attr-defined]
            return e.message
    expected = schema.get("type")
    if expected == "object" and not isinstance(data, dict):
        return f"expected object, got {type(data).__name__}"
    if expected == "array" and not isinstance(data, list):
        return f"expected array, got {type(data).__name__}"
    for req in schema.get("required", []) or []:
        if isinstance(data, dict) and req not in data:
            return f"missing required field: {req}"
    return None


def execute_webhook_delivery(
    step: dict[str, Any], paths: Paths, context: dict[str, str]
) -> tuple[bool, str]:
    channel = step.get("channel", "generic")
    webhook_env = step.get("webhook_env")
    message_template = step.get("message_template", "")
    retries = step.get("retries", DEFAULT_RETRIES)
    backoff_ms = step.get("backoff_ms", DEFAULT_BACKOFF_MS)
    timeout_ms = step.get("timeout_ms", DEFAULT_TIMEOUT_MS)

    if channel == "email":
        return False, "email channel not implemented in runner v2 — use run_script with SMTP"

    rendered_message = render_template(message_template, context)

    url, body, headers = build_webhook_request(channel, webhook_env, rendered_message, context)
    if url is None:
        return False, body  # body holds the error message in this path

    last_err = ""
    for attempt in range(retries + 1):
        ok, err = do_http_post(url, body, headers, timeout_ms)
        if ok:
            write_step_complete(
                step["id"],
                {"channel": channel, "attempts": attempt + 1, "http_status": 200},
                paths,
            )
            return True, ""
        last_err = err
        if not err.startswith("retryable:"):
            return False, err
        if attempt < retries:
            time.sleep(backoff_ms / 1000.0)
    return False, f"webhook failed after {retries + 1} attempts: {last_err}"


def build_webhook_request(
    channel: str, webhook_env: str | None, message: str, context: dict[str, str]
) -> tuple[str | None, bytes | str, dict[str, str]]:
    if channel == "telegram":
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not token or not chat_id:
            return None, "telegram requires TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID env vars", {}
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = json.dumps({"chat_id": chat_id, "text": message}).encode()
        return url, payload, {"Content-Type": "application/json"}

    if not webhook_env:
        return None, f"{channel} requires 'webhook_env' pointing to an env var holding the URL", {}
    url = os.environ.get(webhook_env)
    if not url:
        return None, f"env var {webhook_env} is not set", {}

    if channel == "slack":
        payload = json.dumps({"text": message}).encode()
    elif channel == "discord":
        payload = json.dumps({"content": message}).encode()
    else:  # generic / custom_webhook
        payload = json.dumps({"message": message}).encode()
    return url, payload, {"Content-Type": "application/json"}


def do_http_post(
    url: str, body: bytes | str, headers: dict[str, str], timeout_ms: int
) -> tuple[bool, str]:
    if isinstance(body, str):
        body = body.encode()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=max(1, timeout_ms // 1000)) as resp:
            status = resp.status
            if 200 <= status < 300:
                return True, ""
            return False, f"unexpected success-range status {status}"
    except urllib.error.HTTPError as e:
        if e.code in (429,) or 500 <= e.code < 600:
            return False, f"retryable: HTTP {e.code}"
        return False, f"HTTP {e.code}: {e.reason}"
    except (urllib.error.URLError, socket.timeout, TimeoutError) as e:
        return False, f"retryable: network error: {e}"


def execute_db_write(
    step: dict[str, Any], paths: Paths, context: dict[str, str]
) -> tuple[bool, str]:
    table = step.get("table")
    conflict = step.get("conflict_columns") or []
    records_from = step.get("records_from")
    if not table:
        return False, "db_write missing 'table'"
    if not records_from:
        return False, "db_write missing 'records_from' (upstream step id)"

    records_path = paths.step_output(records_from)
    if not records_path.is_file():
        return False, f"records source missing: {records_path}"

    data_writer = paths.system_dir / "scripts" / "data_writer.py"
    if not data_writer.is_file():
        return False, f"data_writer.py not found at {data_writer}"

    cmd = [
        "python3", str(data_writer), "write",
        "--table", table,
        "--conflict", ",".join(conflict),
        "--run-id", paths.run_id,
        "--records-file", str(records_path),
    ]
    timeout_ms = step.get("timeout_ms", DEFAULT_TIMEOUT_MS)

    try:
        result = subprocess.run(
            cmd, cwd=str(paths.system_dir),
            timeout=max(1, timeout_ms // 1000),
            capture_output=True, text=True, check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"db_write timed out after {timeout_ms // 1000}s"
    except FileNotFoundError as e:
        return False, f"python3 not found: {e}"

    if result.returncode != 0:
        return False, f"data_writer exit {result.returncode}: {(result.stderr or '').strip()[-800:]}"

    stats: dict[str, Any] = {}
    try:
        stats = json.loads(result.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        pass
    write_step_complete(step["id"], {"table": table, **stats}, paths)
    return True, ""


def execute_callback(step: dict[str, Any], paths: Paths) -> tuple[bool, str]:
    src_path = paths.resolve(step.get("result_source", ""))
    if not src_path.is_file():
        return False, f"callback result_source not found: {src_path}"
    try:
        src = json.loads(src_path.read_text())
    except json.JSONDecodeError as e:
        return False, f"result_source invalid JSON: {e}"

    result: dict[str, Any] = {}
    for out_key, dotted in (step.get("result_fields") or {}).items():
        val = get_by_dotted_path(src, dotted)
        if val is None:
            return False, f"result_source missing '{dotted}' for '{out_key}'"
        result[out_key] = val

    write_step_complete(step["id"], result, paths)
    emit_pipeline_result(result)
    return True, ""


# ── Step dispatch with retries ─────────────────────────────────────────────


def execute_step(
    step: dict[str, Any], paths: Paths, state: dict[str, Any], is_resume: bool
) -> tuple[str, str]:
    """Returns (outcome, error_message).
    outcome ∈ {'success', 'failed', 'paused'} — 'paused' means exit code 2 for llm_task."""
    sid = step["id"]
    step_type = step["type"]
    context = build_template_context(state, paths)
    retries = step.get("retries", DEFAULT_RETRIES)
    backoff_ms = step.get("backoff_ms", DEFAULT_BACKOFF_MS)

    if step_type == "llm_task":
        state["steps"][sid]["attempts"] += 1
        outcome, err = execute_llm_task(step, paths, state, context, is_resume)
        return outcome, err

    if step_type == "callback":
        state["steps"][sid]["attempts"] += 1
        ok, err = execute_callback(step, paths)
        return ("success", "") if ok else ("failed", err)

    err = ""
    for attempt in range(retries + 1):
        state["steps"][sid]["attempts"] = attempt + 1
        save_state(state, paths)

        if step_type == "run_script":
            ok, err = execute_run_script(step, paths, context)
        elif step_type == "webhook_delivery":
            ok, err = execute_webhook_delivery(step, paths, context)
        elif step_type == "db_write":
            ok, err = execute_db_write(step, paths, context)
        else:
            return "failed", f"unknown step type: {step_type}"

        if ok:
            return "success", ""
        if attempt < retries:
            time.sleep(backoff_ms / 1000.0)

    return "failed", err


# ── Main orchestration ─────────────────────────────────────────────────────


def find_resume_start(state: dict[str, Any], pipeline: dict[str, Any]) -> int:
    for i, step in enumerate(pipeline["steps"]):
        if state["steps"][step["id"]]["status"] != "complete":
            return i
    return len(pipeline["steps"])


def run_pipeline(paths: Paths, pipeline: dict[str, Any], is_resume: bool) -> int:
    state = load_state(paths) if is_resume else None
    if state is None:
        state = initial_state(pipeline, paths.run_id, paths)
        paths.run_dir.mkdir(parents=True, exist_ok=True)
        save_state(state, paths)

    start = find_resume_start(state, pipeline)
    steps = pipeline["steps"]

    for i in range(start, len(steps)):
        step = steps[i]
        sid = step["id"]

        if state["steps"][sid]["status"] == "complete":
            continue

        prereq_err = verify_prerequisites(step, state)
        if prereq_err:
            mark(state, sid, "failed")
            write_step_failed(sid, prereq_err, state["steps"][sid]["attempts"], paths)
            save_state(state, paths)
            emit_pipeline_error(sid, prereq_err)
            return 1

        if is_idempotent_complete(step, paths):
            mark(state, sid, "complete")
            save_state(state, paths)
            continue

        if step.get("progress"):
            prog = step["progress"]
            emit_message_event(
                status="progress",
                title=prog.get("title", sid),
                message=prog.get("message", ""),
                phase=prog.get("phase", "run"),
            )

        mark(state, sid, "in_progress")
        state["current_step_index"] = i
        save_state(state, paths)

        outcome, err_msg = execute_step(step, paths, state, is_resume)

        if outcome == "paused":
            mark(state, sid, "awaiting_llm")
            save_state(state, paths)
            return 2

        if outcome == "failed":
            mark(state, sid, "failed")
            write_step_failed(sid, err_msg, state["steps"][sid]["attempts"], paths)
            save_state(state, paths)
            emit_pipeline_error(sid, err_msg)
            return 1

        mark(state, sid, "complete")
        save_state(state, paths)

    last = steps[-1]
    if last["type"] != "callback":
        emit_pipeline_result({"run_id": paths.run_id})
    return 0


# ── Entry point ────────────────────────────────────────────────────────────


def resolve_run_id(args: argparse.Namespace, system_dir: Path) -> str:
    if args.run_id:
        return args.run_id
    if args.resume:
        runs = system_dir / "runs"
        if runs.is_dir():
            dirs = sorted(
                [d for d in runs.iterdir() if d.is_dir()],
                key=lambda d: d.stat().st_mtime,
            )
            if dirs:
                return dirs[-1].name
        emit_pipeline_error("bootstrap", "--resume requires an existing run_id (none found)")
        sys.exit(1)
    rid = new_run_id()
    runs = system_dir / "runs"
    if (runs / rid).exists():
        rid = f"{rid}-{''.join(random.choices('0123456789abcdef', k=4))}"
    return rid


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="OpenClaw agent workflow runner (v2)")
    p.add_argument("workflow_yaml", help="Path to workflows/main.yaml")
    p.add_argument("--run-id", help="Existing run_id (for --resume or pinning)")
    p.add_argument("--resume", action="store_true", help="Resume the latest (or --run-id) run")
    p.add_argument("--dry-run", action="store_true", help="Validate YAML and print plan; no execution")
    return p.parse_args()


def dry_run_report(pipeline: dict[str, Any]) -> int:
    errs = validate_pipeline(pipeline)
    if errs:
        for e in errs:
            sys.stderr.write(f"VALIDATION ERROR: {e}\n")
        return 1
    print(f"workflow: {pipeline.get('name', '<unnamed>')} (v{pipeline.get('version')})")
    print(f"steps: {len(pipeline['steps'])}")
    for step in pipeline["steps"]:
        deps = ", ".join(step.get("wait_for", []) or []) or "—"
        print(f"  [{step['type']}] {step['id']}  (wait_for: {deps})")
    return 0


def main() -> int:
    args = parse_args()
    workflow_yaml = Path(args.workflow_yaml).resolve()
    system_dir = workflow_yaml.parent.parent  # workflows/main.yaml → system root

    run_id = resolve_run_id(args, system_dir) if not args.dry_run else "dryrun"
    paths = Paths(system_dir, workflow_yaml, run_id)
    pipeline = load_pipeline(paths)

    if args.dry_run:
        return dry_run_report(pipeline)

    errs = validate_pipeline(pipeline)
    if errs:
        emit_pipeline_error("bootstrap", "; ".join(errs))
        return 1

    retention = (pipeline.get("retention") or {}).get("keep_last", DEFAULT_RETENTION_KEEP_LAST)
    if not args.resume:
        prune_runs_dir(paths.runs_dir, keep_last=retention)
        paths.run_dir.mkdir(parents=True, exist_ok=True)

    try:
        return run_pipeline(paths, pipeline, is_resume=args.resume)
    except KeyboardInterrupt:
        emit_pipeline_error("runner", "interrupted by user")
        return 1
    except Exception as e:
        emit_pipeline_error("runner", f"unexpected error: {type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
