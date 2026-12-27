# Handoff
Last tool: Codex (Task 1)

## Done
- LangGraph flow, Gemini structured-output extractor with safe rule fallback, in-memory schedule
- Postgres schema, mock data, 8 test cases
- Task 1: `app/extract.py` loads `GEMINI_API_KEY` from `.env`, uses a Pydantic schema
  with Gemini when available; rule or model flags can trigger urgent/do-not-call handling
- Restricted extracted slots and language codes; refined Hindi urgency matching and added tests.
- Added more Hindi urgency phrases, safe failure logging, configurable Gemini model, and offline test setup.
- Confirm and reschedule requests with extraction confidence below 0.6 go to a human after flag checks; tests disable tracing.

## Next (in order)
- [ ] 2. RAG over data/faq.md (replace keyword stub in app/faq.py)
- [ ] 3. Postgres + MongoDB storage (docker compose), schedule SQL and Mongo human-case query
- [ ] 4. LangSmith tracing: one success, one real failure
- [ ] 5. Re-prompt / retry loops and LangGraph interrupt for human handoff
- [ ] 6. README, diagrams, integration page, 10 JSONL samples, video

## Known gaps
- Wrong key and no answer go straight to a human (no retry yet)
- Hindi handling is only a few keywords
- Offline extraction and model failures have zero confidence, so confirm/reschedule requests need human review.
- Waiting-list customers are booked without a confirmation call
- Gemini extraction needs `make setup` after pulling to install `langchain-google-genai`
  and `python-dotenv`; no API key is needed for tests
