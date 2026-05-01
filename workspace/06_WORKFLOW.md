# Workflow — End-to-End Process Flow

## Complete Workflow

```
┌──────────────────────────────────────────────────────────────────────────┐
│                                                                          │
│   PHASE 1: News Collection                                               │
│                                                                          │
│   Receive chat request or daily cron trigger                             │
│           ↓                                                              │
│   Search and fetch current AI/technology stories   ← [Auto: T1/T2]      │
│           ↓                                                              │
│   Normalize candidate articles for ranking        ← [Auto]              │
│           ↓                                                              │
│   If sources fail → Continue with remaining reputable sources            │
│   If candidates exist → Pass ranked set to selection                     │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   PHASE 2: Selection and Drafting                                        │
│                                                                          │
│   Rank the strongest candidate stories             ← [Auto]              │
│           ↓                                                              │
│   Generate Instagram-ready draft posts             ← [Auto]              │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   PHASE 3: Summarize and Store                                           │
│                                                                          │
│   Build run summary and metrics object             ← [Auto]              │
│           ↓                                                              │
│   Upsert records into approved PostgreSQL tables   ← [Auto]              │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   PHASE 4: Deliver Results                                               │
│                                                                          │
│   Send scheduled review digest to Telegram         ← [Auto: T2]          │
│           ↓                                                              │
│   Return conversational recap in chat              ← [Auto: T1]          │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

## Exception Handling

| Exception                        | Agent Action                          | Escalation           |
|----------------------------------|---------------------------------------|----------------------|
| Public news source unavailable or fetch fails | Skip the failed source, continue with other sources, and log a thinner candidate set | Operator via chat or Telegram review context |
| Required environment variable missing | Refuse the affected step and explain which configuration is missing | Developer / deployer |
| No credible stories found for the day | Return a clear no-results summary instead of forcing weak drafts | Content owner |
