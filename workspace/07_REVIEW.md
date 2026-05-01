# Review — Final Summary Before Deployment

## Agent Card

| Field              | Value                          |
|--------------------|--------------------------------|
| **Name**           | 📰 Instagram AI Tech News Agent      |
| **ID**             | `instagram-ai-tech-news-agent`                 |
| **Version**        | 1.0.0                    |
| **Scope**          | Prepare two Instagram-ready AI and technology news posts each day from public web sources, deliver them to Telegram for review, and support conversational chat responses between runs.                      |
| **Tone**           | Current, concise, and social-media ready                       |
| **Model**          | OpenClaw default LLM task model                      |
| **Token Budget**   | TBD                      |

---

## Rules Summary

| Type               | Count                    |
|--------------------|--------------------------|
| Custom Rules       | 6   |
| Inherited Org Rules| 3      |
| **Total**          | **9**|

---

## Skills Summary

| Skill                     | Mode         |
|---------------------------|--------------|
| Data Writer | 🟢 Auto |
| News Collector | 🟢 Auto |
| News Selector | 🟢 Auto |
| Instagram Draft Generator | 🟢 Auto |
| Run Summary Formatter | 🟢 Auto |
| Telegram Review Delivery | 🟢 Auto |
| Chat Review Response | 🟢 Auto |

| Mode     | Count              |
|----------|--------------------|
| 🔴 HiTL | 0     |
| 🟢 Auto | 7     |
| **Total**| **7**|

---

## Triggers Summary

| Trigger                    | Type       | Schedule              |
|----------------------------|------------|-----------------------|
| User message                | Conversational   | Always on          |
| Daily Instagram Draft Run         | Scheduled   | Every day at 10:00 AM IST          |

---

## Access Summary

| Field                  | Value                          |
|------------------------|--------------------------------|
| **Teams**              | Content Operations, Marketing / Social                  |
| **Approver (default)** | Human reviewer in Telegram workflow           |
| **Approver (elevated)**| Developer / operator           |
| **Approval SLA**       | Normal: next business day; High: 4 hours; Critical: 1 hour                |

---

## ⚠️ Deployment Warnings

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  ⚠️  0 skills require Human-in-the-Loop                     │
│                                                             │
│     • None configured                                       │
│                                                             │
│  ⚠️  0 webhook endpoints will be generated                  │
│                                                             │
│     • None configured                                       │
│                                                             │
│  ⚠️  Heartbeat monitor will check 0 sources                 │
│                                                             │
│     • None configured                                       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Deployment Actions

| Action                                  | Status    |
|-----------------------------------------|-----------|
| [← Edit] Go back and modify any step   | Available |
| [🚀 Create Agent] Deploy and activate   | Ready     |

---

## Post-Deployment Checklist

- [ ] Set `PG_CONNECTION_STRING`, `ORG_ID`, and `AGENT_ID`.
- [ ] Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
- [ ] Confirm the cron schedule matches the intended 10:00 AM IST delivery window.
- [ ] Run an end-to-end test and review the Telegram digest formatting.
- [ ] Verify PostgreSQL tables provision successfully on first run.
