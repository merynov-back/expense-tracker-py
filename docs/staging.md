# Стейдж

Адреса: https://expense-tracker-py-jnxv.onrender.com

- `GET /version` — SHA задеплоєного коміту (`RENDER_GIT_COMMIT`).
- `GET /ready` — `200`, якщо `SELECT 1` до БД проходить, інакше `503`.

## Як працює деплой

1. PR мерджиться в `main` лише із зеленим CI (`lint`, `test`, `docker`, `commits`).
2. Push у `main` запускає CI; Render деплоїть `main` у режимі «After CI Checks Pass», тобто лише після зеленого CI. SSH не використовується, секретів БД у CI немає.
3. Render збирає образ із `Dockerfile`. На старті контейнера виконується `alembic upgrade head` (з `lock_timeout = '5s'`), потім uvicorn на `$PORT`. Індекси (`make indexes`) і міграції даних (`make data`) — окремими командами.
4. Health check Render — `/ready`: нова версія отримує трафік лише після того, як `/ready` повертає `200`; до цього відповідає попередня.
5. БД — PostgreSQL у Neon.

Render free засинає після 15 хвилин без запитів; перший запит після цього повільний.

## Команди

- `make verify-staging` — оновлює `origin/main`, чекає до 90 секунд, поки сервіс прокинеться, і порівнює `/version` з `git rev-parse origin/main`. Друкує `OK` або `FAIL` з обома SHA. Іншу адресу можна задати через `STAGING_URL`.
- `make watch-deploy` — раз на секунду опитує `/version` і `/ready`, пише час, коди відповідей і SHA в консоль і у файл (`WATCH_LOG`, за замовчуванням `watch-deploy.log`). Зупиняється, коли SHA змінився і `/ready` повернув `200` 10 разів поспіль, або через 10 хвилин. У кінці друкує підсумок: скільки опитувань були без `200` і скільки разів після нової версії відповіла стара.
