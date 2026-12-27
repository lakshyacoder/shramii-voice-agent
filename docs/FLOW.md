# Call flow
Attempts are supplied as a list of `{answered, key, reply}` objects. A wrong key
allows two more inputs; no answer allows one more call. If the list runs out,
the simulation hands off instead of inventing a response. The human node puts
the customer and reason in the handoff queue; persisted runs save it in MongoDB.

```mermaid
flowchart TD
  A[Call customer] -->|no answer, retry available| A
  A -->|wrong key, retry available| A
  A -->|retry limit or no more attempts| H[Human node: add reason to queue]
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
```

The human node records a handoff; a resumable LangGraph interrupt is still planned.

`make demo` runs the eight cases independently in memory. `make day` creates a
separate PostgreSQL schema for a fresh mock day and calls C1–C10, then fills open
slots from the waiting list. The day uses explicitly scripted mock extraction,
including Hindi appliance details; it does not claim a live Gemini result. Calls
and handoffs are saved to MongoDB and call responses to PostgreSQL. `make show`
displays the latest completed day's schedule and a document with a transcript and
extracted JSON. Each day schema persists for inspection.

`make day-live` uses the same simulated customers with Gemini extraction and
the `.env` tracing settings. Confirm and reschedule calls print and save the
appliance problem, landmark and preferred-slot question with the customer reply.
Two of the replies contain Hindi or Hinglish appliance and landmark details.
