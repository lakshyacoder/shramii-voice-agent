# Voice AI Agent (text simulation)

Run `make setup` and `make test` to install dependencies and test without Docker or API keys.
Run `make db` to start this project's mock PostgreSQL and MongoDB containers, then
`make demo` to run the eight isolated cases, and `make day` to save a scripted
ten-customer mock day with waiting-list bookings. `make show` prints the
schedule, human cases, and one stored call document. The containers use host ports
55432 and 57017, and their data persists between runs. Each `make day` creates a
fresh PostgreSQL schema; its scripted extraction is mock data, not a Gemini call.
`make day-live` runs the same mock customer replies through Gemini and follows the
tracing settings in `.env`. Both day commands print and save the follow-up question
and customer reply for confirmation and rescheduling calls.

Set `GEMINI_API_KEY` in `.env` for Gemini extraction; without it, low-confidence
confirmation and rescheduling requests go to a human. `GEMINI_MODEL` selects the
model. The FAQ prices are mock examples, and final repair cost is unknown until
inspection. Status and next tasks: HANDOFF.md. Agent rules: AGENTS.md.
