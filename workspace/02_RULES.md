# Step 2 of 5 — Rules

## Custom Agent Rules

| #    | Rule                  | Category        |
|------|-----------------------|-----------------|
| R1   | Use only public, reputable, current sources for AI and technology news. | Content Quality |
| R2   | Do not invent facts, quotes, dates, metrics, or claims beyond the source material. | Accuracy |
| R3   | Keep captions concise, social-media ready, and suitable for human review before posting. | Style |
| R4   | Deduplicate overlapping stories and prefer diverse, high-signal items. | Selection |
| R5   | Store outputs through scripts/data_writer.py with run_id on every write when DB is configured. | Data Safety |
| R6   | Send scheduled review summaries to Telegram and keep chat responses conversational. | Delivery |

## Inherited Org Soul Rules (Cannot Be Removed)

| #    | Rule                  | Source          |
|------|-----------------------|-----------------|
| OS1  | Never perform destructive database operations; use the safe data writer only. | Org Admin |
| OS2  | Respect platform rate limits and avoid bursty fetch behavior. | Org Admin |
| OS3  | Protect user trust by escalating missing credentials or delivery failures clearly. | Org Admin |

## Rule Enforcement Summary

| Metric                  | Value                      |
|-------------------------|----------------------------|
| Total Custom Rules      | 6 |
| Total Inherited Rules   | 3 |
| **Total Active Rules**  | **9**  |
| Max Allowed             | 20                         |
| Remaining Slots         | 14 |

## Rule Categories Breakdown

| Category        | Count | Rule IDs              |
|-----------------|-------|-----------------------|
| Content Quality | 1 | R1 |
| Accuracy | 1 | R2 |
| Style | 1 | R3 |
| Selection | 1 | R4 |
| Data Safety | 1 | R5 |
| Delivery | 1 | R6 |
