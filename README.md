# Voice AI Agent: repair visit confirmation

A text simulation of an agent that calls customers to confirm tomorrow's repair visits,
collects details, and builds the technician schedule. All data is mock data.

## How it works
`call` (keypress, retries) -> `detail` (Gemini -> structured JSON) -> `decide` (Python rules) -> `human` handoff.

The model only extracts information. Routing, safety and booking decisions are plain Python,
so they can be tested and explained. See [docs/FLOW.md](docs/FLOW.md) and
[docs/INTEGRATION.md](docs/INTEGRATION.md).

## Setup
Needs Python 3.12 and Docker.

    python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
    make test          # no API key or Docker needed

Create `.env` (never committed):

    GEMINI_API_KEY=...
    LANGSMITH_TRACING=true
    LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com   # match your account region
    LANGSMITH_API_KEY=...
    LANGSMITH_PROJECT=shramii-voice-agent

## Run
| Command | What it does |
|---|---|
| `make demo` | 8 test cases, scripted extraction, in memory |
| `make demo-live` | 8 test cases with Gemini |
| `make db` | Start PostgreSQL (55432) and MongoDB (57017) |
| `make day` / `make day-live` | All 10 customers, scripted / Gemini, saved to both databases |
| `make show` | Schedule by technician, human cases, one saved document |

## Test cases
| # | Customer behaviour | System response |
|---|---|---|
| 1 | Presses 7 | Re-prompts up to 2 times, then human; slot kept |
| 2 | No answer | Retries once, then human; slot kept |
| 3 | Presses 1, "I will not be home" | Contradiction: human; slot kept |
| 4 | "After lunch, maybe" | Offers open slots; human |
| 5 | Asks for a full slot | Lists open slots, keeps old booking; human |
| 6 | Burning smell | Safety advice; urgent handoff |
| 7 | "How much will it cost?" | Says final cost is known only after inspection; a team member follows up |
| 8 | "Do not call me again" | Sets `do_not_call`, never dials again; human confirms |

`make demo` runs one attempt per case; the retry loops are shown by C4 and C5 in `make day`.

## Why two databases
**PostgreSQL** holds customers, visits, technicians, the waiting list, call responses and the
schedule. These are related records that need transactions and constraints. The partial unique
index `one_booking_per_slot` stops a technician slot being booked twice, even by concurrent writers.

**MongoDB** holds transcripts, extracted JSON and decision logs. These are nested documents whose
shape differs between calls, and they are read as a whole.

Schedule query and schema: [db/schema.sql](db/schema.sql), [db/queries.sql](db/queries.sql).
Human-case query: `db.call_logs.find({ action: "human" })`.

## RAG
[data/faq.md](data/faq.md) is split by line and ranked with TF-IDF through a LangChain retriever.
With an API key, Gemini answers only from the retrieved lines or returns `NOT_FOUND`, which goes
to a human. Without a key, the retrieved lines are returned as they are.

## Failure handling
If Gemini fails, keyword rules still catch safety and do-not-call phrases, confidence is 0, and
confirm or reschedule requests go to a human. The failed LangSmith trace was forced by setting
`GEMINI_MODEL` to a model that does not exist.

## Fine-tuning samples
10 Hindi, Hinglish and English examples in [data/samples.jsonl](data/samples.jsonl). No model was trained.

## Limitations
- Text simulation: no telephony or speech recognition.
- Human handoff is a saved queue; there is no resumable review step.
- Waiting-list customers are booked in queue order without a confirmation call, ignoring preferred slot.
- Rule-based safety matching covers limited phrases and can miss some or over-match.
- TF-IDF matches words, not meaning, and works poorly for Devanagari questions.
- PostgreSQL and MongoDB writes are not atomic with each other.

## LangSmith traces
- Success (Hinglish reschedule): https://aws.smith.langchain.com/o/05ca9038-91ca-4020-b1cf-c6307d04abb8/a/shramii-voice-agent/projects/p/671f6249-48f7-4772-b901-d20f8be59896?runview=traces&peek=01a2b71b-1f2a-7765-a630-16f5c742fa37&peeked_trace=01a2b71b-1f1b-75a8-8af0-215cdc0fd7a1&start_time=2026-12-27T10%3A45%3A37.706176Z&peek_project=671f6249-48f7-4772-b901-d20f8be59896
- Forced failure (invalid model, safe handoff): https://aws.smith.langchain.com/public/e9aa8e63-830c-468b-8aee-2030c9919c85/r/01a2b71e-69fb-7540-b9e7-66746d4169a6?start_time=2026-12-27T10%3A49%3A13.467382Z
