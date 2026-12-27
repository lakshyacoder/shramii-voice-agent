.PHONY: setup test demo demo-live day day-live db show

setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
test:
	.venv/bin/python -m pytest -q
demo:
	GEMINI_API_KEY='' LANGSMITH_TRACING=false .venv/bin/python -m app.main
demo-live:
	.venv/bin/python -m app.main --live
day:
	POSTGRES_URL=postgresql://shramii:shramii_dev_password@localhost:55432/shramii MONGO_URL=mongodb://localhost:57017 LANGSMITH_TRACING=false .venv/bin/python -m app.day
day-live:
	POSTGRES_URL=postgresql://shramii:shramii_dev_password@localhost:55432/shramii MONGO_URL=mongodb://localhost:57017 .venv/bin/python -m app.day --live
db:
	docker compose up -d --wait
show:
	POSTGRES_URL=postgresql://shramii:shramii_dev_password@localhost:55432/shramii MONGO_URL=mongodb://localhost:57017 .venv/bin/python -m app.show
