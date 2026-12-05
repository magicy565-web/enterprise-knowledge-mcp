.PHONY: install dev test lint migrate run up down

install:
	python -m pip install -e '.[test,dev]'

dev:
	uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

test:
	pytest -q

lint:
	ruff check .

migrate:
	alembic upgrade head

run:
	uvicorn app.main:app --host 0.0.0.0 --port 8000

up:
	docker compose up -d --build

down:
	docker compose down
