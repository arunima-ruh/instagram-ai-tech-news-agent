# Step 3 of 5 — Skills

## Plain English Description (Input)

```
Prepare two Instagram-ready AI and technology news posts each day from public web sources, deliver them to Telegram for review, and support conversational chat responses between runs.
```

## Added Skills

| #    | Skill ID          | Skill Name           | Mode   | Risk Level | Description                |
|------|-------------------|----------------------|--------|------------|----------------------------|
| S1 | `data-writer` | Data Writer | Auto | Medium | Provides safe PostgreSQL writes for approved result tables. |
| S2 | `news-collector` | News Collector | Auto | Medium | Collects current AI and technology news from public web sources using native web search and fetch capabilities. |
| S3 | `news-selector` | News Selector | Auto | Low | Ranks collected articles and selects the top items to turn into Instagram content drafts. |
| S4 | `instagram-draft-generator` | Instagram Draft Generator | Auto | Medium | Creates Instagram-ready captions, hook lines, hashtags, and image briefs for the selected news items. |
| S5 | `run-summary-formatter` | Run Summary Formatter | Auto | Medium | Builds a readable review summary for scheduled delivery and chat responses, including draft references and status details. |
| S6 | `telegram-review-delivery` | Telegram Review Delivery | Auto | High | Delivers each scheduled run's prepared Instagram draft summary to Telegram for human review. |
| S7 | `chat-review-response` | Chat Review Response | Auto | Low | Returns conversational summaries of prepared Instagram drafts when the user chats with the agent on demand. |

## Execution Mode Summary

| Mode  | Count          | Skill IDs                  |
|-------|----------------|----------------------------|
| HiTL  | 0 | None |
| Auto  | 7 | `data-writer`, `news-collector`, `news-selector`, `instagram-draft-generator`, `run-summary-formatter`, `telegram-review-delivery`, `chat-review-response` |

## HiTL Skills — Approval Details

No HiTL skills configured for this agent.

## Skill Dependencies (Execution Order)

```
data-writer
    ↓
news-collector
    ↓
news-selector
    ↓
instagram-draft-generator
    ↓
run-summary-formatter
    ↓
telegram-review-delivery
    ↓
chat-review-response
```

## Skills Not Found in Library — Custom Built

| Skill ID              | Reason for Custom Build                |
|-----------------------|----------------------------------------|
| `data-writer` | Bundled safety utility required for PostgreSQL provisioning, writes, and queries |
| `news-collector` | Designed specifically for this agent workflow and output schema |
| `news-selector` | Designed specifically for this agent workflow and output schema |
| `instagram-draft-generator` | Designed specifically for this agent workflow and output schema |
| `run-summary-formatter` | Designed specifically for this agent workflow and output schema |
| `telegram-review-delivery` | Designed specifically for this agent workflow and output schema |
| `chat-review-response` | Custom terminal behavior built around the native message tool for chat responses |

## ClawHub Skills Considered but Not Added

None — all required workflow skills were custom-built or fulfilled through native runtime capabilities.
