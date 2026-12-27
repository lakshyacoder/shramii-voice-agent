# Handoff
Last tool: Claude (scaffold)

## Done
- LangGraph flow, rule-based placeholder extractor, in-memory schedule
- Postgres schema, mock data, 8 test cases

## Next (in order)
- [ ] 1. Real LangChain structured-output extractor in app/extract.py (keep rules as offline fallback; safety and do-not-call rules always run)
- [ ] 2. RAG over data/faq.md (replace keyword stub in app/faq.py)
- [ ] 3. Postgres + MongoDB storage (docker compose), schedule SQL and Mongo human-case query
- [ ] 4. LangSmith tracing: one success, one real failure
- [ ] 5. Re-prompt / retry loops and LangGraph interrupt for human handoff
- [ ] 6. README, diagrams, integration page, 10 JSONL samples, video

## Known gaps
- Wrong key and no answer go straight to a human (no retry yet)
- Hindi handling is only a few keywords
- Waiting-list customers are booked without a confirmation call
