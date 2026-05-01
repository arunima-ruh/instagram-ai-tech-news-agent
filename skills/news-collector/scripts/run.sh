#!/usr/bin/env bash
# Auto-generated script for news-collector
# DO NOT MODIFY — this script is executed verbatim by the OpenClaw agent
set -euo pipefail

SKILL_ID="news-collector"
export SKILL_ID
PROJECT_ROOT="${PROJECT_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"
export PROJECT_ROOT

# ── Environment validation ────────────────────────────────────────────────────
: "${RUN_ID:?ERROR: RUN_ID not set}"
: "${PG_CONNECTION_STRING:?ERROR: PG_CONNECTION_STRING not set}"
: "${ORG_ID:?ERROR: ORG_ID not set}"
: "${AGENT_ID:?ERROR: AGENT_ID not set}"

# ── File paths ────────────────────────────────────────────────────────────────
INPUT_data_writer_FILE="/tmp/data-writer_${RUN_ID}.json"
INPUT_FILE="${INPUT_data_writer_FILE}"
OUTPUT_FILE="/tmp/news-collector_${RUN_ID}.json"
export OUTPUT_FILE INPUT_data_writer_FILE INPUT_FILE

# ── Input validation ──────────────────────────────────────────────────────────
[ -s "${INPUT_data_writer_FILE}" ] || { echo "ERROR: input missing: ${INPUT_data_writer_FILE}" >&2; exit 1; }

# ── Main logic ────────────────────────────────────────────────────────────────
# Body pre-authored by the Scripter agent. See .pipeline/skill-logic.json.
# ⚠️ NEEDS REVIEW: Scripter could not fully resolve this skill's API.
# Verify endpoint URL, auth header, and response shape before production use.
python3 - "$OUTPUT_FILE" <<'PY'
import json, os, sys, time, urllib.parse, urllib.request, re
from datetime import datetime, timezone

out = sys.argv[1]
api_key = os.environ.get("BRAVE_API_KEY")
queries = [
    "latest AI news today",
    "latest technology news today",
    "artificial intelligence announcements last 24 hours",
    "tech industry news last 24 hours"
]
headers = {"Accept": "application/json"}
if api_key:
    headers["X-Subscription-Token"] = api_key

article_re = re.compile(r"<article\b", re.I)
time_re = re.compile(r"datetime=["']([^"']+)["']", re.I)
meta_pub_re = re.compile(r"property=["']article:published_time["']\s+content=["']([^"']+)["']", re.I)
title_re = re.compile(r"<title>(.*?)</title>", re.I|re.S)

def fetch_json(url):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))

def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")

def infer_publisher(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    host = host.removeprefix("www.")
    return host.split(":")[0] or None

def canonicalize(url):
    p = urllib.parse.urlparse(url)
    if not p.scheme or not p.netloc:
        return url
    q = urllib.parse.parse_qsl(p.query, keep_blank_values=True)
    q = [(k, v) for k, v in q if not k.lower().startswith("utm_")]
    return urllib.parse.urlunparse((p.scheme, p.netloc, p.path or '/', p.params, urllib.parse.urlencode(q), ''))

def score_item(item):
    score = 0.0
    publisher = (item.get("publisher_name") or "").lower()
    credible = ["techcrunch", "theverge", "wired", "openai", "anthropic", "google", "microsoft", "reuters", "arstechnica"]
    if any(c in publisher for c in credible):
        score += 25
    topic = (item.get("topic_category") or "").lower()
    if topic == 'ai':
        score += 20
    elif topic == 'technology':
        score += 15
    summary = (item.get("article_summary") or "")
    score += min(len(summary.split()), 40) / 2
    published_at = item.get("published_at")
    if published_at:
        try:
            dt = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            hours = max((datetime.now(timezone.utc) - dt).total_seconds() / 3600, 0)
            score += max(0, 30 - min(hours, 30))
        except Exception:
            score += 5
    else:
        score += 3
    return round(score, 2)

items = []
seen = set()
for query in queries:
    try:
        url = "https://api.search.brave.com/res/v1/web/search?" + urllib.parse.urlencode({"q": query, "count": 5, "freshness": "day", "search_lang": "en"})
        payload = fetch_json(url)
    except Exception:
        continue
    for result in (((payload.get("web") or {}).get("results")) or []):
        raw_url = result.get("url")
        if not raw_url:
            continue
        source_url = canonicalize(raw_url)
        if source_url in seen:
            continue
        seen.add(source_url)
        snippet = (result.get("description") or result.get("snippet") or "").strip()
        title = (result.get("title") or "").strip()
        html = ""
        try:
            html = fetch_text(source_url)
            time.sleep(0.4)
        except Exception:
            pass
        text_title = title
        if html:
            m = title_re.search(html)
            if m:
                text_title = re.sub(r"\s+", " ", m.group(1)).strip() or title
        published_at = None
        if html:
            m = time_re.search(html) or meta_pub_re.search(html)
            if m:
                published_at = m.group(1).strip()
        lower_blob = f"{title} {snippet}".lower()
        topic_category = "AI" if any(tok in lower_blob for tok in [" ai ", "artificial intelligence", "llm", "model", "openai", "anthropic", "gemini"]) else "technology"
        summary = snippet or text_title
        item = {
            "source_url": source_url,
            "headline": text_title[:500],
            "publisher_name": infer_publisher(source_url),
            "topic_category": topic_category,
            "published_at": published_at,
            "article_summary": summary[:4000],
            "source_metadata": {
                "fetched_url": raw_url,
                "search_query": query,
                "fetch_timestamp": datetime.now(timezone.utc).isoformat(),
                "search_title": title,
                "search_snippet": snippet,
                "html_article_tag_present": bool(article_re.search(html)) if html else False
            }
        }
        item["selection_score"] = score_item(item)
        items.append(item)

items.sort(key=lambda x: x.get("selection_score") or 0, reverse=True)
with open(out, 'w') as f:
    json.dump(items[:12], f, indent=2)
print(f"Collected {len(items[:12])} candidate articles")
PY

# ── Output validation ─────────────────────────────────────────────────────────
[ -s "${OUTPUT_FILE}" ] || { echo "ERROR: output empty: ${OUTPUT_FILE}" >&2; exit 1; }

echo "OK: news-collector complete"
