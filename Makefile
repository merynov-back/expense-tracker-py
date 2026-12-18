.PHONY: format lint typecheck lint-imports test check hooks db mutation indexes data seed verify-staging watch-deploy seed-load load profile explain

format:
	uv run ruff format

lint:
	uv run ruff check
	uv run ruff format --check

typecheck:
	uv run mypy

lint-imports:
	uv run lint-imports

test: db
	uv run pytest
	uv run pytest tests/unit -q --cov-fail-under=0 --cov-report=
	uv run coverage report --include=app/core/db.py --fail-under=100
	uv run pytest libs/auth/tests -q --cov-fail-under=0 --cov-report=
	uv run coverage report --include='libs/auth/src/*' --fail-under=100

check: lint typecheck lint-imports test

hooks:
	git config core.hooksPath .githooks

db:
	docker compose up -d
	until docker compose exec -T postgres pg_isready -h 127.0.0.1 -U expense -d expense_tracker >/dev/null 2>&1; do sleep 1; done
	uv run alembic upgrade head

mutation:
	uv run mutmut run
	uv run mutmut results

indexes:
	uv run python -m scripts.create_indexes

data:
	uv run python -m scripts.data_migrations

seed:
	uv run python -m scripts.seed_local

verify-staging:
	git fetch -q origin main
	uv run python -m scripts.verify_staging

watch-deploy:
	uv run python -m scripts.watch_deploy

seed-load:
	uv run python -m scripts.seed_load

load: db seed-load
	uv run python -m scripts.run_load

profile: db seed-load
	uv run python -m scripts.profile_load

explain: db seed-load
	uv run python -m scripts.explain_queries
