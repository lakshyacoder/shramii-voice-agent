.PHONY: setup test demo db show

setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
test:
	.venv/bin/python -m pytest -q
demo:
	POSTGRES_URL=postgresql://shramii:shramii_dev_password@localhost:55432/shramii MONGO_URL=mongodb://localhost:57017 .venv/bin/python -m app.main
db:
	docker compose up -d --wait
show:
	POSTGRES_URL=postgresql://shramii:shramii_dev_password@localhost:55432/shramii MONGO_URL=mongodb://localhost:57017 .venv/bin/python -m app.show
