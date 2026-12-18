# Мутаційне тестування: `app/core/db.py`

Команда: `make mutation` (mutmut 3.10). Мутується лише `app/core/db.py`, проти мутантів запускаються unit-тести `tests/unit/` (без БД).

Класи вижилих мутантів:
- **реальна прогалина** — мутант змінює поведінку, а тести цього не помічають;
- **еквівалентний** — мутант не змінює поведінку;
- **прийнятний** — поведінка змінюється, але лише там, де перевірка не варта ціни (лог-округлення, недосяжний код).

## До посилення тестів

Усього 158 мутантів: убито 143, вижило 15. **Mutation score: 90,5%** (143/158).

| Мутант | Зміна | Клас | Чому |
|--------|-------|------|------|
| `x_check_database__mutmut_2` | `scalar(text("SELECT now()"))` → `scalar(None)` | реальна прогалина | фейкове з'єднання не перевіряє, який запит виконано |
| `x_check_database__mutmut_4` | `"SELECT now()"` → `"XXSELECT now()XX"` | реальна прогалина | те саме |
| `x_check_database__mutmut_5` | `"SELECT now()"` → `"select now()"` | еквівалентний | SQL нечутливий до регістру |
| `x_check_database__mutmut_6` | `"SELECT now()"` → `"SELECT NOW()"` | еквівалентний | SQL нечутливий до регістру |
| `x_check_database__mutmut_8` | у лог помилки замість `exc` передається `None` | реальна прогалина | лог помилки старту не перевіряється, причина губиться |
| `x_check_database__mutmut_9` | `logger.error(exc)` без тексту | реальна прогалина | те саме |
| `x_check_database__mutmut_10` | у лог не передано аргумент для `%s` | реальна прогалина | те саме: повідомлення не форматується |
| `x_check_database__mutmut_11` | текст логу `"XXdatabase is unavailable: %sXX"` | реальна прогалина | те саме |
| `x_check_database__mutmut_14` | `RuntimeError("XXDatabase is unavailableXX")` | реальна прогалина | `pytest.raises(match=...)` шукає підрядок, змінений текст проходить |
| `x_create_sessionmaker__mutmut_1` | `async_sessionmaker(None, ...)` | реальна прогалина | тест не перевіряє, що сесії прив'язані до engine |
| `x_create_sessionmaker__mutmut_3` | `async_sessionmaker(expire_on_commit=False)` без engine | реальна прогалина | те саме |
| `xǁTransactionRunnerǁrun__mutmut_1` | `retry: bool = False` → `True` | реальна прогалина | усі тести передають `retry` явно; значення за замовчуванням не перевіряється |
| `xǁTransactionRunnerǁrun__mutmut_28` | `work(session)` → `work(None)` | реальна прогалина | тести не перевіряють, що `work` отримує сесію своєї транзакції |
| `xǁTransactionRunnerǁrun__mutmut_94` | у лозі `delay * 1000` → `delay * 1001` | прийнятний | змінюється лише лог; при паузах до 150 мс різниця до 0,15 мс і здебільшого зникає при округленні до цілих мс |
| `xǁTransactionRunnerǁrun__mutmut_97` | `AssertionError("unreachable")` → `"XXunreachableXX"` | прийнятний | недосяжний рядок після циклу; текст не впливає на поведінку |

## Топ-3: тести зелені, але баг не ловлять

1. **`retry` за замовчуванням** (`run__mutmut_1`). Якщо за замовчуванням стане `True`, неідемпотентні операції (видалення категорії, автентифікація) почнуть тихо повторюватися. Жоден тест не викликає `run` без `retry`.
2. **Сесія, яку отримує `work`** (`run__mutmut_28`). Виконавець може передати в `work` не ту сесію, у якій відкрив транзакцію, а unit-тести цього не бачать.
3. **Перевірка БД на старті** (`check_database__mutmut_2, 4, 8, 9, 10, 11, 14`). Фейкове з'єднання ігнорує запит, текст логу помилки не перевіряється, а `match` у `pytest.raises` пропускає змінене повідомлення.

Посилення в `tests/unit/test_db_retry_unit.py`:
1. `test_run_without_retry_argument_makes_one_attempt`: `run` без `retry` при помилці `40P01` робить рівно одну спробу.
2. `test_deadlock_in_work_is_retried_after_backoff`: `work` отримує саме ті сесії, які відкрив виконавець (`calls == sessionmaker.sessions`).
3. `check_database`: фейкове з'єднання записує запити, тест перевіряє `["SELECT now()"]`, точний текст логу `database is unavailable: refused` і повне повідомлення `^Database is unavailable$`.
4. `test_create_engine_and_sessionmaker_do_not_connect`: sessionmaker прив'язаний до engine (`kw["bind"] is engine`).

## Після посилення тестів

Усього 158 мутантів: убито 156, вижило 2. **Mutation score: 98,7%** (156/158).

| | До | Після |
|--|----|-------|
| Убито | 143 | 156 |
| Вижило | 15 | 2 |
| Mutation score | 90,5% | 98,7% |

Мутанти `check_database__mutmut_5` і `_6` (регістр SQL), позначені вище як еквівалентні, теж тепер убиті: тест порівнює текст запиту точно. Мутанти `create_sessionmaker__mutmut_1` і `_3` убиті перевіркою прив'язки до engine.

Вижилі після посилення:

| Мутант | Клас | Чому |
|--------|------|------|
| `xǁTransactionRunnerǁrun__mutmut_94` | прийнятний | лише лог-округлення паузи |
| `xǁTransactionRunnerǁrun__mutmut_97` | прийнятний | недосяжний рядок |
