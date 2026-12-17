# DEFENSE

## Намір і критерії

Намір, сутності, сценарії та критерії приймання описані в [spec.md](spec.md).

## Топ-3 розбіжності першої версії зі spec/стандартами

| # | Розбіжність у першій версії | Стандарт | Коміт |
|---|-----------------------------|----------|-------|
| 1 | У `spec.md` не було розділу Out of scope | [standards/spec-format.md](standards/spec-format.md) | `c013faf` |
| 2 | Не було тестів, `make check` падав з кодом 5 | [standards/checks.md](standards/checks.md) | `c013faf` |
| 3 | У коміт потрапив `__pycache__`, не було `.gitignore` | [standards/definition-of-done.md](standards/definition-of-done.md) | `111e736` |

## Ключове рішення

Стек: Python 3.12 + FastAPI — [adr/0001-python-fastapi-stack.md](adr/0001-python-fastapi-stack.md).
Альтернатива: Node.js + Fastify.

## Перевірка

`make check` — результат: `5 passed`.
