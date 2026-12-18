# Промпти: Завдання 4 — CI/CD і розгортання

Промпти користувача дослівно, мовою оригіналу (російською, частково українською), у порядку надсилання, по гілках. Окремо позначено відповіді на уточнювальні запитання, дозволи на одну команду, повідомлення, надіслані під час виконання попереднього запиту, і перервані запити. Час — UTC.

## Гілка `lab4-cicd`

### 1 · 2026-12-18 02:09

````text
смержи PR #5 в main через gh, ветку не удаляй. потом от main создай ветку lab4-cicd

добавь в spec.md раздел "CI/CD" на украинском, коротко, с критериями приемки:
- CI на кожен PR і push у main: ruff format і check, mypy, import-linter, тести на Postgres-сервісі раннера, docker build, conventional commits
- мердж у main заблоковано без зеленого CI
- push у main -> автодеплой на стейдж Render після зеленого CI, без SSH, у CI немає секретів БД
- міграції структури на старті контейнера з lock_timeout; дані та індекси (CREATE INDEX CONCURRENTLY) окремими командами; seed лише локально
- blue-green: нова версія отримує трафік лише після /ready
- /version на стейджі повертає SHA задеплоєного коміту

создай adr/0005-ci-cd-tools.md по MADR на украинском: CI (GitHub Actions vs GitLab CI), хостинг (Render + Neon vs Railway/Fly.io vs GitHub Pages), conventional commits (свой скрипт vs commitlint на node). выбраны первые варианты, причины: репозиторий и PR на GitHub; Render и Neon бесплатно без карты; Railway и Fly требуют карту после триала; GitHub Pages только статика; без node в python-проекте. минусы: Render free засыпает после 15 минут, Render Postgres 30 дней поэтому БД в Neon

закоммить двумя коммитами и покажи git log --oneline -n 4
````

### 2 · 2026-12-18 02:12

````text
дальше в lab4-cicd, коммить по шагам на английском:

1) эндпоинты: /version отдает {"sha": ...} из env RENDER_GIT_COMMIT, если нет то GIT_SHA, иначе "unknown". /ready делает SELECT 1 через функцию в core/db (не в роутере), 200 если база ок, 503 если нет. тесты на оба

2) миграции: в alembic/env.py SET lock_timeout = '5s' перед миграциями. новый индекс expenses(created_by) не в миграции а отдельной командой make indexes через CREATE INDEX CONCURRENTLY IF NOT EXISTS (вне транзакции). отдельная команда make data для миграций данных (пока один идемпотентный шаг, например trim пробелов в campaign). make seed только для локальной базы, в контейнер не попадает. тест: если таблица заблокирована другой транзакцией, ALTER с lock_timeout падает быстро (55P03), а не висит

3) Dockerfile: python 3.12 slim, uv, не root, на старте alembic upgrade head и потом uvicorn на $PORT. .dockerignore. проверь локально: docker build, запуск контейнера с базой из docker compose, /ready 200, /version отдает sha

4) .github/workflows/ci.yml на PR и push в main: ruff format --check, ruff check, mypy, lint-imports, тесты с сервисом postgres 16, docker build, проверка conventional commits скриптом scripts/check_commits.py для коммитов PR (merge коммиты пропускать). секретов БД в CI нет

запушь lab4-cicd и открой PR в main на английском, дождись CI и покажи статус всех джобов. не мержи
````

### 3 · 2026-12-18 02:21

````text
в alembic/env.py сделай include_object чтобы alembic игнорировал индексы которые создаются через make indexes (список имен держи в одном месте, импортируемом и скриптом и env.py, но не в scripts/ потому что его нет в образе). проверь: make indexes, потом alembic check без расхождений. закоммить

mutation-report не трогай, это lab3

включи защиту main через gh api: обязательные проверки lint, test, docker, commits, требовать актуальную ветку, применять и к админам, без force push и удаления. покажи текущие настройки защиты

запушь, дождись зеленого CI на PR #6 и смержи его в main (ветку не удаляй). покажи gh pr view 6 и git log --oneline -n 3 на main
````

## Гілка `lab4-staging`

### 4 · 2026-12-18 02:31

````text
стейдж поднялся: https://expense-tracker-py-jnxv.onrender.com, /version отдает be703ee, /ready ok. render деплоит main после зеленого CI

от main создай ветку lab4-staging:
- scripts/verify_staging.py и make verify-staging: берет STAGING_URL (по умолчанию адрес выше), ждет пока сервис проснется (free засыпает, до 90 сек), сравнивает /version с git rev-parse origin/main, печатает OK или FAIL с обоими sha
- scripts/watch_deploy.py и make watch-deploy: раз в секунду опрашивает /version и /ready, пишет время, коды ответа и sha в консоль и в файл, останавливается когда sha сменился и /ready 200 подряд 10 раз или через 10 минут
- docs/staging.md на украинском: адрес стейджа, как работает деплой (render, after CI checks pass, health check /ready, миграции на старте), команды verify-staging и watch-deploy

закоммить, запушь, открой PR, дождись зеленого CI. перед мержем запусти make watch-deploy в фоне, потом смержи PR. дождись пока watch-deploy закончится, потом make verify-staging. результат watch-deploy (был ли момент когда сервис не отвечал или отвечала старая версия) и verify-staging запиши в docs/staging.md отдельным PR. покажи итог
````

## Гілка `lab4-ci-audit`

### 5 · 2026-12-18 02:37

````text
от main сделай ветку lab4-ci-audit и для каждой проверки отдельным коммитом сломай одно (каждый пуш = отдельный прогон CI, жди результат перед следующим):
1) ruff format: плохое форматирование
2) ruff check: неиспользуемый импорт
3) mypy: неверный тип
4) import-linter: импорт чужого repository из сервиса
5) тесты: реальный баг (например в _is_retryable 40P01 перестает ретраиться)
6) docker build: битая строка в Dockerfile
7) conventional commits: коммит с сообщением "fixed stuff"
каждый раз откатывай предыдущую поломку, чтобы падала только одна проверка. открой PR в main, покажи что он BLOCKED и мерж не проходит (gh pr merge должен отказать). потом закрой PR без мержа

запиши docs/ci-audit.md на украинском: таблица поломка / коммит / какой джоб упал / ссылка на прогон, и что мерж был заблокирован. сам документ добавь отдельной веткой и PR от main, дождись зеленого CI и смержи
````

## Гілка `lab4-staging-check`

### 6 · 2026-12-18 02:58

````text
обнови PR #8 свежим main (merge, не rebase), дождись зеленого CI и смержи. покажи итог watch-deploy из docs/staging.md (сколько опросов без 200, была ли старая версия после новой) и полный текст пункта 4 про health check в docs/staging.md. после деплоя этого мержа запусти make verify-staging и покажи вывод
````

## Гілка `lab4-defense`

### 7 · 2026-12-18 03:03

````text
от main ветка lab4-defense. создай DEFENSE-lab4.md дословно текстом ниже:

# DEFENSE - Завдання 4: CI/CD і розгортання

**1. Що я просив у AI.** CI, що блокує мердж, і CD на стейдж за розділом "CI/CD" в `spec.md`: перевірки стилю, лінту, типів, меж модулів, тести на Postgres, docker build, conventional commits; автодеплой `main` на Render після зеленого CI; міграції на старті контейнера, індекси й дані окремими командами; `/version` і `/ready`. Промпти: `ai/lab4-prompts.md`, хід роботи: `ai/log.md`.

**2. Топ-3 розбіжності, які я знайшов і виправив** (spec <-> вихід AI):

| # | Що було не так | Мій слід | Виправлення |
| - | -------------- | -------- | ----------- |
| 1 | Індекс із `make indexes` ламав `alembic check`: наступна автогенерована міграція видалила б його | `ai/lab4-prompts.md`: імена індексів в одному місці, `include_object` | `d021dd3` |
| 2 | Після додавання CI мердж ще не був заблокований, критерій spec не виконувався | `ai/lab4-prompts.md`: захист `main` через `gh api`, перевірено PR #9 | PR #9 BLOCKED, `docs/ci-audit.md` |
| 3 | `docs/staging.md` стверджував blue-green без доказу, а Render free не обіцяє zero downtime | `ai/lab4-prompts.md`: `make watch-deploy` під час реального деплою | PR #8, `docs/staging.md` |

**3. Ключові рішення:** GitHub Actions, Render + Neon, свій скрипт conventional commits (`adr/0005-ci-cd-tools.md`): репозиторій і PR на GitHub, хостинг і БД безкоштовні без карти, без Node.js у Python-проєкті.

**4. Перевірка:**
- Стейдж: https://expense-tracker-py-jnxv.onrender.com, `/version` = SHA останнього коміту `main`, `make verify-staging` -> OK (`ae95a5c`).
- Автодеплой: Render у режимі "After CI Checks Pass"; після мерджу PR #8 стейдж віддав новий SHA через 143 с, без SSH, у CI немає секретів БД.
- Без простою: `make watch-deploy` під час деплою `cf4d5e2`: 112 опитувань, 0 без `200`, стара версія відповідала до перемикання і жодного разу після. Опитування раз на секунду не бачить простою коротшого за секунду.
- Аудит CI: 7 навмисних поломок, у кожному прогоні впав лише свій джоб, мердж PR #9 заблоковано (`docs/ci-audit.md`).
- Міграції: на старті з `lock_timeout`, тест на заблоковану таблицю падає з `55P03`; індекси (`CONCURRENTLY`) і дані окремими командами, seed лише локально.

закоммить, допиши в ai/log.md раздел про lab4 в том же формате, закоммить, запушь, открой PR, дождись зеленого CI и смержи. ai/ промпты не трогай. покажи ссылку на PR и git log --oneline -n 3 на main
````

## Гілка `ai-prompts-export`

### 8 · 2026-12-18 07:57

````text
сделай полный экспорт всех промтов и залей их в папку ai/ , потом закомить и запуш на гитхаб
````

Відповідь на уточнювальне запитання:

> Промпты написаны на русском, а по правилу проекта русского в репозитории быть не должно. В каком виде залить их в ai/?

````text
Дословно на русском (Recommended)
````

Відповідь на уточнювальне запитання:

> Как разложить экспорт? DEFENSE-файлы ссылаются на ai/lab1-prompts.md … ai/lab4-prompts.md, которых сейчас нет.

````text
По лабам: lab1–lab4 (Recommended)
````

Відповідь на уточнювальне запитання:

> main защищён: прямой push запрещён. Как довести до main?

````text
Ветка + PR + смержить после CI (Recommended)
````
