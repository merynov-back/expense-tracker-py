# Аудит CI

Гілка `lab4-ci-audit`, [PR #9](https://github.com/merynov-back/expense-tracker-py/pull/9). Кожен коміт ламає рівно одну перевірку й відкочує попередню поломку; кожен push — окремий прогін CI. Коміти зроблено з `--no-verify`, щоб локальні git-хуки не зупинили поломку до CI.

| # | Поломка | Коміт | Джоб, що впав (крок) | Прогін |
|---|---------|-------|----------------------|--------|
| 1 | `ruff format`: одинарні лапки в `app/core/config.py` | [`694cb74`](https://github.com/merynov-back/expense-tracker-py/commit/694cb74) | `lint` (`ruff format --check`) | [50210992325](https://github.com/merynov-back/expense-tracker-py/actions/runs/50210992325) |
| 2 | `ruff check`: невикористаний `import json` | [`fa7bd88`](https://github.com/merynov-back/expense-tracker-py/commit/fa7bd88) | `lint` (`ruff check`) | [50211187738](https://github.com/merynov-back/expense-tracker-py/actions/runs/50211187738) |
| 3 | `mypy`: `get_git_sha() -> int` замість `str` | [`f976a3c`](https://github.com/merynov-back/expense-tracker-py/commit/f976a3c) | `lint` (`mypy`) | [50211357995](https://github.com/merynov-back/expense-tracker-py/actions/runs/50211357995) |
| 4 | import-linter: `app.expenses.service` імпортує `app.users.repository` | [`3996e7c`](https://github.com/merynov-back/expense-tracker-py/commit/3996e7c) | `lint` (`lint-imports`) | [50211522105](https://github.com/merynov-back/expense-tracker-py/actions/runs/50211522105) |
| 5 | тести: `40P01` прибрано з `RETRYABLE_SQLSTATES` (deadlock більше не повторюється) | [`f72fc6e`](https://github.com/merynov-back/expense-tracker-py/commit/f72fc6e) | `test` (`pytest`: 5 failed, 91 passed) | [50211714038](https://github.com/merynov-back/expense-tracker-py/actions/runs/50211714038) |
| 6 | `docker build`: `RUNN` замість `RUN` у `Dockerfile` | [`3664074`](https://github.com/merynov-back/expense-tracker-py/commit/3664074) | `docker` (`docker build`) | [50211881274](https://github.com/merynov-back/expense-tracker-py/actions/runs/50211881274) |
| 7 | conventional commits: коміт «fixed stuff» (код уже збігається з `main`) | [`d4ca42e`](https://github.com/merynov-back/expense-tracker-py/commit/d4ca42e) | `commits` (`not a conventional commit: d4ca42e fixed stuff`) | [50212077605](https://github.com/merynov-back/expense-tracker-py/actions/runs/50212077605) |

У кожному прогоні впав лише один джоб, решта — зелені.

## Мердж заблоковано

Після останнього прогону PR #9 мав `mergeStateStatus=BLOCKED`. `gh pr merge 9 --merge` відмовив: «the base branch policy prohibits the merge». Захист `main`: обов'язкові перевірки `lint`, `test`, `docker`, `commits`, гілка має бути актуальною, правила діють і для адмінів, без force push і видалення. PR #9 закрито без мерджу.
