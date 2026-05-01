# Step 5 of 5 — Access

## User Access

| Field              | Value                          |
|--------------------|--------------------------------|
| **Access Type**    | Shared operational access with scheduled delivery |

### Authorized Teams

| Team               | Access Level | Members (approx) |
|--------------------|-------------|-------------------|
| Content Operations | Operate and review outputs | 3–10 |
| Marketing / Social | Review and approve drafts | 3–10 |

### Restricted From

| Team / Role          | Reason                          |
|----------------------|---------------------------------|
| Public end users     | Internal workflow and draft review only |
| Unconfigured operators | Missing credentials or delivery targets block safe use |

---

## HiTL Approvers

No HiTL approval gates are configured in this version. Human review happens outside the workflow after Telegram delivery.

### Approval Thresholds

Not applicable — no amount-based approval routing is configured.

### Approval SLA

| Priority   | Max Response Time     |
|------------|-----------------------|
| Normal     | Next business day        |
| High       | 4 hours        |
| Critical   | 1 hour      |

If approver does not respond within SLA → auto-escalate to fallback approver.

---

## Model Configuration

| Field                | Value                          |
|----------------------|--------------------------------|
| **Primary Model**    | OpenClaw default LLM task model |
| **Fallback Model**   | Platform default fallback |
| **Reason**           | Balanced for reliable daily collection, ranking, and caption drafting. |

### Model Routing (if Auto mode were selected)

| Task Type                        | Recommended Model  |
|----------------------------------|--------------------|
| News ranking and structured selection                  | Default LLM task model        |
| Caption drafting and formatting                  | Default LLM task model        |

---

## Token Budget

| Field                  | Value                  |
|------------------------|------------------------|
| **Monthly Budget**     | TBD       |
| **Alert Threshold**    | 80% usage    |
| **Auto-Pause on Limit**| No        |

---

## Security & Permissions

| Permission                         | Allowed    |
|------------------------------------|------------|
| Read public web content                   | ✅    |
| Write approved records via scripts/data_writer.py                   | ✅    |
| Send Telegram review summaries                   | ✅  |
