COMPOSE := docker compose

.PHONY: up down test lint typecheck

up:
	$(COMPOSE) up --build --detach --wait

down:
	$(COMPOSE) down

test:
	cd backend && uv run pytest
	cd comments && uv run pytest

lint: frontend/node_modules
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd comments && uv run ruff check . && uv run ruff format --check .
	cd frontend && npm run lint

typecheck: frontend/node_modules
	cd backend && uv run mypy
	cd comments && uv run mypy
	cd frontend && npm run typecheck

frontend/node_modules: frontend/package-lock.json
	cd frontend && npm ci
	@touch $@
