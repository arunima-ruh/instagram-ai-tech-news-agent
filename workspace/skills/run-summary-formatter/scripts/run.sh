#!/usr/bin/env bash
# Auto-generated script for run-summary-formatter
# DO NOT MODIFY — this script is executed verbatim by the OpenClaw agent
set -euo pipefail

SKILL_ID="run-summary-formatter"
export SKILL_ID
PROJECT_ROOT="${PROJECT_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"
export PROJECT_ROOT

# ── Environment validation ────────────────────────────────────────────────────
: "${RUN_ID:?ERROR: RUN_ID not set}"
: "${PG_CONNECTION_STRING:?ERROR: PG_CONNECTION_STRING not set}"
: "${ORG_ID:?ERROR: ORG_ID not set}"
: "${AGENT_ID:?ERROR: AGENT_ID not set}"

# ── File paths ────────────────────────────────────────────────────────────────
INPUT_instagram_draft_generator_FILE="/tmp/instagram-draft-generator_${RUN_ID}.json"
INPUT_FILE="${INPUT_instagram_draft_generator_FILE}"
OUTPUT_FILE="/tmp/run-summary-formatter_${RUN_ID}.json"
export OUTPUT_FILE INPUT_instagram_draft_generator_FILE INPUT_FILE

# ── Input validation ──────────────────────────────────────────────────────────
[ -s "${INPUT_instagram_draft_generator_FILE}" ] || { echo "ERROR: input missing: ${INPUT_instagram_draft_generator_FILE}" >&2; exit 1; }

# ── Main logic ────────────────────────────────────────────────────────────────
# Body pre-authored by the Scripter agent. See .pipeline/skill-logic.json.
python3 - <<'PY'
import json, os
from datetime import datetime, timezone

input_path = os.environ.get("INPUT_instagram_draft_generator_FILE") or os.environ.get("INPUT_FILE")
output_path = os.environ["OUTPUT_FILE"]
schedule_label = os.environ.get("AGENT_SCHEDULE_DESCRIPTION") or os.environ.get("AGENT_SCHEDULE") or "Scheduled run"
agent_name = os.environ.get("AGENT_NAME") or "Instagram AI Tech News Agent"

with open(input_path) as f:
    drafts = json.load(f)
if isinstance(drafts, dict):
    drafts = [drafts]
drafts = [d for d in drafts if isinstance(d, dict)]

draft_count = len(drafts)
candidate_count = draft_count
run_date = datetime.now(timezone.utc).date().isoformat()

lines = [
    f"{agent_name}",
    f"Run date: {run_date}",
    f"Schedule: {schedule_label}",
    f"Prepared drafts: {draft_count}",
    ""
]

topic_counts = {}
for draft in drafts:
    topic = draft.get("topic_category") or "unknown"
    topic_counts[topic] = topic_counts.get(topic, 0) + 1
    caption = (draft.get("instagram_caption") or "").replace("
", " ").strip()
    caption_preview = caption[:180] + ("..." if len(caption) > 180 else "")
    hashtags = draft.get("hashtags") or []
    hashtag_preview = ", ".join(str(x) for x in hashtags[:6])
    lines.extend([
        f"{draft.get('post_rank', '?')}. [{topic}] {draft.get('hook_line', '').strip()}",
        f"   Caption: {caption_preview}",
        f"   Hashtags: {hashtag_preview}",
        f"   Status: {draft.get('review_status', 'prepared')}",
        f"   Source: {draft.get('source_url', '')}",
        ""
    ])

result = {
    "run_date": run_date,
    "scheduled_time_label": schedule_label,
    "candidate_count": candidate_count,
    "draft_count": draft_count,
    "delivery_channel": "telegram",
    "run_summary": "
".join(lines).strip(),
    "run_metrics": {
        "draft_keys": [d.get("draft_key") for d in drafts if d.get("draft_key")],
        "source_urls": [d.get("source_url") for d in drafts if d.get("source_url")],
        "selected_draft_references": [
            {
                "draft_key": d.get("draft_key"),
                "post_rank": d.get("post_rank"),
                "topic_category": d.get("topic_category"),
                "review_status": d.get("review_status")
            }
            for d in drafts
        ],
        "topic_category_counts": topic_counts,
        "downstream_consumers": ["telegram-review-delivery", "chat-review-response"]
    }
}

with open(output_path, 'w') as f:
    json.dump(result, f, indent=2)
print(f"Formatted summary for {draft_count} drafts")
PY

# ── Output validation ─────────────────────────────────────────────────────────
[ -s "${OUTPUT_FILE}" ] || { echo "ERROR: output empty: ${OUTPUT_FILE}" >&2; exit 1; }

echo "OK: run-summary-formatter complete"
