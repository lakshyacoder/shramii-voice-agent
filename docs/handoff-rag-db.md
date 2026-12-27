# Handoff: `rag-db` branch (Tasks 2 & 3)

Tool: Antigravity
Branch: `rag-db`

## Done
- **Task 2 — Offline RAG over `data/faq.md`**
  - Replaced the keyword stub in `app/faq.py` with a pure-Python TF-IDF cosine similarity retriever (`load_chunks`, `tokenize`, `retrieve`).
  - Kept the exact `answer(question)` interface used by `app/graph.py`.
  - Added small English/Hinglish word aliases (`kitna`/`kharcha` -> `cost`, `samay`/`kab` -> `slot`, etc.) so both English and Hinglish questions match FAQ bullets.
  - Preserved the safety rule: cost/charge/inspection queries always include both the Rs 299 visit charge and that final repair cost is told only after inspection, with a human follow-up note. Out-of-FAQ questions safely say the detail isn't in the FAQ and a team member will follow up.
  - Expanded `data/faq.md` slightly with mock operational bullets (slots, cancel/reschedule, safety, do-not-call) while keeping all 3 original facts.
- **Task 3 — PostgreSQL + MongoDB storage**
  - Added `app/storage.py` with:
    - Shared SQL/Mongo constants: `SCHEDULE_SQL`, `INSERT_CALL_RESPONSE_SQL`, `CANCEL_VISIT_SQL`, `BOOK_VISIT_SQL`, `MONGO_HUMAN_CASES_QUERY`, and `human_cases_query()`.
    - `InMemoryStore`: offline mirror of the Postgres schedule + Mongo call logs that enforces the same `one_booking_per_slot` no-double-booking rule as `db/schema.sql`.
    - `PostgresStore` & `MongoLogStore`: thin adapters for real DB-API 2.0 (`psycopg`/`psycopg2`) and PyMongo collections.
    - `build_storage()`: uses real DBs when `POSTGRES_URL` / `MONGO_URL` are set and drivers are installed, otherwise falls back cleanly to `InMemoryStore`.
  - Added `docker-compose.yml` for `postgres:16-alpine` (auto-loads `db/schema.sql` and `db/seed.sql`) and `mongo:7`.
  - Added `db/seed.sql` (mock 3 technicians, 10 visits tomorrow, 4 waiting-list entries matching `app/schedule.py`).
  - Added `db/queries.sql` (schedule query, open slots query, double-booking check, and MongoDB `human` query comment).
- **Tests**
  - Added `tests/test_rag_and_storage.py` covering RAG loading/retrieval/Hinglish/cost-rule/unknown fallback, `InMemoryStore` no-double-booking/cancel/waitlist/human cases, SQL/Mongo query helpers, fake DB-API & PyMongo adapter tests, and offline `build_storage()` fallback.
  - Did not modify `app/extract.py`, `app/graph.py`, `HANDOFF.md`, or `tests/test_cases.py`.
  - `make test` passes offline (`18 passed, 1 warning`).

## How to run with Docker later
```bash
docker compose up -d
# Optional drivers in .venv:
# pip install psycopg[binary] pymongo
```
Set `POSTGRES_URL` (e.g. `postgresql://shramii:shramii_dev_password@localhost:5432/shramii`) and `MONGO_URL` (`mongodb://localhost:27017`).

## Next
- Merge `rag-db` with Codex's `app/extract.py` branch.
- Wire `app/storage.py` into `app/graph.py` / `app/main.py` once `app/graph.py` is unlocked.
- Add `psycopg[binary]` and `pymongo` to `requirements.txt` if you want them installed by `make setup`.
