# Agent rules (Codex, Antigravity, Claude)
Read this, then HANDOFF.md, before touching code.

## Project
Shramii take-home: voice AI agent (text simulation) that confirms repair visits.
Spec summary: docs/SPEC.md. Deadline: Mon 28 Dec 2026, ~6:50 PM IST.

## Rules
1. LLM extracts, plain Python decides. No routing or booking decisions inside prompts.
2. Never weaken or delete a test to make it pass.
3. Run `make test` before and after every change.
4. Small changes, one task at a time. Explain new code to Lakshya in plain words.
5. Mock data only. Never commit .env or keys.
6. One tool edits at a time.

## Ending a session
Update HANDOFF.md (done, next, problems), then commit: `git commit -am "<tool>: <what>"`.
