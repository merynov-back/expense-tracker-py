.PHONY: format lint typecheck lint-imports test check

format:
	uv run ruff format

lint:
	uv run ruff check
	uv run ruff format --check

typecheck:
	uv run mypy

lint-imports:
	uv run lint-imports

test:
	uv run pytest

check: lint typecheck lint-imports test
