# Handoff
Last tool: Codex (Task 1)

## Done
- LangGraph flow, Gemini structured-output extractor with safe rule fallback, PostgreSQL schedule and MongoDB logs
- Postgres schema, mock data, 8 test cases
- Task 1: `app/extract.py` loads `GEMINI_API_KEY` from `.env`, uses a Pydantic schema
  with Gemini when available; rule or model flags can trigger urgent/do-not-call handling
- Restricted extracted slots and language codes; refined Hindi urgency matching and added tests.
- Added more Hindi urgency phrases, safe failure logging, configurable Gemini model, and offline test setup.
- Confirm and reschedule requests with extraction confidence below 0.6 go to a human after flag checks; tests disable tracing.
- Real run saves call responses and schedule in PostgreSQL and call documents in MongoDB; reschedules and waiting-list fills use the unique booking index.
- FAQ covers mock prices and common questions; `make db`, `make demo` and `make show` use separate local ports 55432 and 57017.
- Graph retries simulated attempts (two wrong-key re-prompts, one no-answer retry) and routes escalations through a human node with a saved handoff queue.
- `make demo` keeps its eight cases isolated; `make day` uses a fresh database schema and scripted mock extraction for C1–C10, and `make show` selects a document containing extracted details.
- Verified `make day` against local PostgreSQL and MongoDB: Hindi confirmation, reschedule, cancellation, all three human cases, 12 final visits and W4 still waiting; `make show` displayed a saved extracted document.
- Added `make day-live`, using Gemini and `.env` tracing settings with the same mock customers; follow-up questions and replies are printed and saved in transcripts.
- Verified live Gemini day and `make show`: the Hindi visit confirmed, the Hinglish visit rescheduled, and the saved document includes its extracted problem, landmark, language and slot.

## Next (in order)
- [x] 2. RAG over data/faq.md
- [x] 3. Postgres + MongoDB storage (docker compose), schedule SQL and Mongo human-case query
- [ ] 4. LangSmith tracing: one success, one real failure
- [ ] 5. Add LangGraph interrupt to resume a human handoff (retry loops and human node are done)
- [ ] 6. README, diagrams, integration page, 10 JSONL samples, video

## Known gaps
- Simulations require an explicit list of attempts; if it runs out, the graph hands off rather than inventing replies.
- Hindi handling is only a few keywords
- Offline extraction and model failures have zero confidence, so confirm/reschedule requests need human review.
- Waiting-list customers are booked without a confirmation call
- Each `make day` creates a persistent PostgreSQL schema; runs do not overwrite previous days.
- FAQ question detection and retrieval are heuristic; customer questions are sent to a human after answering.
- PostgreSQL and MongoDB writes are separate; an outage between them can leave a partial record.
- Verified `make demo` and `make show` with real local containers and offline extraction; the initial run saved 9 call records and 12 active visits.
- Gemini extraction needs `make setup` after pulling to install `langchain-google-genai`
  and `python-dotenv`; no API key is needed for tests
