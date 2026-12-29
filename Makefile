.PHONY: test integration-test lint format-check format frontend-lint frontend-test frontend-build migrate seed

test:
	pytest

integration-test:
	conda run -n serviceops-ai pytest -q -m integration

lint:
	ruff check backend

format:
	ruff format backend

format-check:
	ruff format --check backend

migrate:
	alembic upgrade head

seed:
	python -m serviceops_api.seed

frontend-build:
	cd frontend && npm run build

frontend-lint:
	cd frontend && npm run lint

frontend-test:
	cd frontend && npm run test

