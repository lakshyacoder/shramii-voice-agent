# Integration design

```mermaid
flowchart LR
  B[Booking platform] -->|GET tomorrow's visits| S[Agent service]
  S -->|start call| T[Telephony: Twilio or Exotel]
  T -->|webhook: status, key, speech| S
  S -->|PATCH visit status| B
  S --> P[(PostgreSQL)]
  S --> M[(MongoDB)]
  S --> Q[Human dashboard]
```

**APIs:** `GET /visits?date=`, `GET /waitlist`, `PATCH /visits/{id}`, `POST /handoffs`.

**Webhooks in:** `call.status`, `call.input` from telephony; `booking.changed` from the platform. Verify signatures.

**PostgreSQL:** customers, technicians, visits, waiting_list, call_responses. Relations and transactions; a unique index blocks double booking.

**MongoDB:** transcripts, extracted JSON, decision logs. Their shape varies per call.

| Failure | Handling |
|---|---|
| No answer or busy | Retry once, then human; keep slot |
| Duplicate webhook | Ignore repeats using call ID + event ID |
| Model timeout or bad JSON | Rule-based safety checks, then human |
| Booking API down | Retry with backoff from an outbox table |
| Slot taken meanwhile | Database rejects it; offer another |
| Database down | Stop placing new calls and alert staff |
