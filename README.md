# Voice AI Agent (text simulation)

Run `make setup` and `make test` to install dependencies and test without Docker or API keys.
Run `make db` to start this project's mock PostgreSQL and MongoDB containers, then
`make demo` to save the demo calls and waiting-list bookings. `make show` prints the
schedule, human cases, and one stored call document. The containers use host ports
55432 and 57017, and their data persists between runs. The demo changes the mock
schedule, so later runs use the saved state rather than resetting it.

Set `GEMINI_API_KEY` in `.env` for Gemini extraction; without it, low-confidence
confirmation and rescheduling requests go to a human. `GEMINI_MODEL` selects the
model. The FAQ prices are mock examples, and final repair cost is unknown until
inspection. Status and next tasks: HANDOFF.md. Agent rules: AGENTS.md.
