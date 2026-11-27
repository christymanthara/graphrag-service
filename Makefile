.PHONY: setup dev ui test lint fmt migrate compose-up compose-down

setup: ; uv sync --all-extras --group dev
dev: ; uv run uvicorn graphrag_service.api.main:create_app --factory --reload
ui: ; uv run graphrag ui
test: ; uv run pytest
lint: ; uv run ruff format --check . && uv run ruff check . && uv run lint-imports && uv run mypy src
fmt: ; uv run ruff format . && uv run ruff check --fix .
migrate: ; uv run graphrag db migrate
compose-up: ; docker compose -f docker/docker-compose.yml up -d
compose-down: ; docker compose -f docker/docker-compose.yml down
