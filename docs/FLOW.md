# Call flow
Dashed lines are planned, not built yet.

```mermaid
flowchart TD
  A[Call customer] -->|no answer| H[Human queue]
  A -->|wrong key| H
  A -->|2| C[Cancel, free slot]
  A -->|1 or 3| D[Detail agent: reply to JSON]
  D --> E{Decision agent: rules}
  E -->|urgent, do not call, not home, cost, vague, slot full| H
  E -->|1, no issues| K[Confirm]
  E -->|3, slot free| R[Reschedule]
  C --> W[Fill from waiting list]
  R --> W
  K --> S[Final schedule]
  W --> S
  A -.retry once.-> A
```
