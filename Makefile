.PHONY: help install up down logs migrate run test lint fmt typecheck check

COMPOSE = docker compose -f compose.local.yml
OWNER_DB = postgresql+asyncpg://docmate:docmate@localhost:5432/docmate

help: ## Show commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

install: ## Install Python dependencies (needs uv)
	uv sync

up: ## Start the full local stack (Postgres, Valkey, migrations, API)
	$(COMPOSE) up --build -d
	@echo "API: http://localhost:8000/docs"

down: ## Stop the local stack
	$(COMPOSE) down

logs: ## Tail API logs
	$(COMPOSE) logs -f api

migrate: ## Apply migrations to the local database
	DATABASE_URL=$(OWNER_DB) uv run alembic upgrade head

run: ## Run the API on your machine with auto-reload (needs `make up` for the databases)
	uv run uvicorn app.main:app --reload

test: ## Run tests
	uv run pytest

lint: ## Lint and check formatting
	uv run ruff check .
	uv run ruff format --check .

fmt: ## Auto-fix lint issues and format
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## Static type checks
	uv run mypy app tests

check: lint typecheck test ## Everything CI runs
