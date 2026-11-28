.PHONY: setup dev ui worker test lint fmt migrate docs docs-build compose-up compose-down

setup: ; uv sync --all-extras --all-groups
dev: ; uv run uvicorn graphrag_service.api.main:create_app --factory --reload
ui: ; uv run graphrag ui
worker: ; uv run arq graphrag_service.worker.app.WorkerSettings
test: ; uv run pytest
lint: ; uv run ruff format --check . && uv run ruff check . && uv run lint-imports && uv run mypy src
fmt: ; uv run ruff format . && uv run ruff check --fix .
migrate: ; uv run graphrag db migrate
docs: ; uv run mkdocs serve --dev-addr 127.0.0.1:8010
docs-build: ; uv run mkdocs build --strict
compose-up: ; docker compose -f docker/docker-compose.yml up -d
compose-down: ; docker compose -f docker/docker-compose.yml down
