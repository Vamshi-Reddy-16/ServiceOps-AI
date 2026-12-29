.PHONY: test lint frontend-lint frontend-test frontend-build

test:
	pytest

lint:
	ruff check backend

frontend-build:
	cd frontend && npm run build

frontend-lint:
	cd frontend && npm run lint

frontend-test:
	cd frontend && npm run test

