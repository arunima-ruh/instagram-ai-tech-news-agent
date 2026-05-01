# Step 4 of 5 — Triggers

## Active Triggers

### T1 — On User Message (Always On)

| Field       | Value                              |
|-------------|------------------------------------|
| **Type**    | Conversational                     |
| **Status**  | ✅ Always On                       |
| **Channel** | Chat session in OpenClaw |

**Sample User Queries This Trigger Handles:**

- "What drafts did you prepare today?"
- "Summarize the latest AI news you selected."
- "Show me the top Instagram caption draft."
- "What is queued for Telegram review?"
- "Which stories did you skip and why?"

---

### T2 — Scheduled: Daily Instagram Draft Run

| Field           | Value                              |
|-----------------|------------------------------------|
| **Type**        | Scheduled                          |
| **Status**      | ✅ Active                          |
| **Frequency**   | Daily                      |
| **Time**        | 10:00 AM IST (04:30 UTC)             |
| **Cron**        | `30 4 * * *`              |

**What It Does:**

- Collects current AI and technology news from public sources.
- Selects the strongest stories for an Instagram audience.
- Generates draft posts and sends a review summary to Telegram.

---

## Trigger Summary

| Trigger ID | Type       | Frequency             | Status |
|------------|------------|-----------------------|--------|
| T1 | User Msg | Always on | ✅ |
| T2 | Scheduled | Every day at 10:00 AM IST | ✅ |
