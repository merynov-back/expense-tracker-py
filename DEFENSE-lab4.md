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
