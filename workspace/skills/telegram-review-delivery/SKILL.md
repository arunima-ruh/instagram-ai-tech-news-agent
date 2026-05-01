---
name: telegram-review-delivery
version: 1.0.0
description: "Delivers each scheduled run's prepared Instagram draft summary to Telegram for human review."
user-invocable: false
metadata:
  openclaw:
    requires:
      bins: []
      env: []
    delivery_channel: telegram
---

# Telegram Review Delivery

## I/O Contract

- **Input:** rendered message assembled by the runner from upstream outputs + `message_template`
- **Output:** HTTP POST to telegram
- **Env:** set at the workflow step level

## Execute

Not directly executable. The runner (`scripts/agent_runner.py`) POSTs to the
telegram endpoint with retry-on-5xx/429/network-error semantics. Message shape,
retries, and backoff are declared on the workflow step in `workflows/main.yaml`.
