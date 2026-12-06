# C24 «Ігрові турніри»

Спільний проєкт двох курсів. «Обмін даними у Web-застосунках» реалізовано в `web/`, «Технології розподілених систем та паралельних обчислень» — у `dpc/`.

Команда ІТІНФ-23-1: Литвинов Ю. О., Константінов О. К., Алєксандрова Л. А., Богдан Ю. В.

## Що це

**Web.** Гравці реєструються на турніри, де кількість місць обмежена, а організатор записує, хто виграв матч. Місць ніколи не може стати більше, ніж заявлено, а результат матчу записується лише один раз.

**DPC.** Сервіс приймає результати матчів, ставить їх у чергу й перераховує рейтинги гравців за Ело. За першу перемогу в сезоні гравець отримує сезонну нагороду, і вона видається рівно один раз. Окремо сервіс рахує, скільки гравце-годин набирається за тиждень (інтеграл із картки теми).

Частини діляться ідентифікаторами: гравець `u-player1` у Web — той самий `u-player1` у DPC. Результат матчу з Web передається в DPC запитом `POST /v1/match-results`. Робити це автоматично Web поки не вміє.

## Запуск

Потрібен Docker Desktop. Для скриптів у `tools/` потрібен Python 3.14, сторонні пакети їм не потрібні. Усі команди виконуються з кореня репозиторію.

```bash
docker compose up -d --build
```

Після запуску доступні:
- Web API — http://localhost:8080;
- DPC API — http://localhost:8000, із заголовком `Authorization: Bearer dev-token`;
- панель Ray — http://localhost:8265.

Клієнт Web запускається окремо й відкривається на http://localhost:8081:

```bash
py -m http.server 8081 --bind 127.0.0.1 --directory web/client
```

Облікові записи для перевірки:
- гравці `player1`, `player2`, `player3` з паролем `player-pass`;
- організатор `organizer` з паролем `organizer-pass`.

Почати з чистої бази:

```bash
docker compose down -v
```

## Як влаштовано

Обидва сервіси побудовано на каркасах курсів і мають однакові шари:
- `routers/` приймають HTTP-запити;
- `services/` містять правила й транзакції;
- `repositories/` містять SQL;
- `core/` — модулі каркаса: налаштування, пул БД, помилки у форматі Problem Details, журнал.

| Де | Що там |
| --- | --- |
| `web/server/app/` | Web API, за запитами стоять nginx і два екземпляри `app-a`, `app-b` |
| `web/migrations/`, `dpc/migrations/` | схеми й тестові дані |
| `web/client/` | вебклієнт |
| `dpc/api/app/` | сервіс DPC: черга, рейтинги, розрахунок, `tasks.py` для Ray |
| `*/openapi.yaml`, `checks.yaml` | контракти й налаштування перевірки викладача |
| `web/tools/`, `dpc/tools/` | перевірки ЛР і засоби навантаження з каркасів |

## Лабораторні роботи

### Web

- **ЛР1.** Реєстрація на турнір (`POST /v1/registrations`), коди 201, 400, 404, 409, 422, вебклієнт.
- **О1.6.** Одна команда `docker compose up -d --build` запускає nginx, `app-a`, `app-b` і postgres. `GET /health` є на кожному екземплярі. Кожна відповідь має `X-Request-ID`, кожен запит дає рядок журналу JSON із часом, екземпляром, шаблоном маршруту, статусом і тривалістю. Паролі й токени в журнал не потрапляють.
- **ЛР2.**
  - Місце списується одним умовним `UPDATE … WHERE available > 0`, тому одночасні запити через два екземпляри не перевищують кількість місць.
  - Повтор запиту з тим самим `Idempotency-Key` повертає ту саму відповідь і не створює другу реєстрацію.
- **ЛР3.**
  - Вхід видає токен, який діє на обох екземплярах.
  - Чужу реєстрацію не видно: сервер відповідає 404, як і для відсутньої.
  - Результат матчу може записати лише організатор. Для гравця це 403, а повторний запис — 409.

Перевірка — кожен скрипт друкує `OK` для кожного пункту:

```bash
bash web/tools/check-lab1.sh
bash web/tools/check-lab2.sh
bash web/tools/check-lab3.sh
```

### DPC

- **ЛР1.** Запит потрапляє в обмежену чергу й отримує 202. Якщо черга повна — 429 і `Retry-After`. Рейтинги двох гравців блокуються на час зміни (`FOR UPDATE`).
- **ЛР2.** Інтеграл рахується в кількох процесах. Режими спільної суми: `none` (без синхронізації), `lock` і `local`.
- **ЛР3.** Результат обробляє задача Ray. Ефект записує окремий приймач, і повторна доставка нічого не змінює вдруге.

## Досліди

**200 гравців на 64 місця (Web, О2.1).** Обнуляємо турнір і запускаємо сценарій засобу `workload` з каркаса:

```bash
docker compose exec -T postgres psql -U app -c "DELETE FROM registration WHERE tournament_id = 't-race'; UPDATE tournament SET available = slots WHERE id = 't-race'"
py web/tools/workload/run.py web/tools/workload/race.py --base a=http://localhost:8001 --base b=http://localhost:8002 --runs 200 --concurrency 200 --rate 1000 --out runs/race-01
```

Вийшло 64 відповіді 201 і 136 відповідей 409, вільних місць — 0. Обидва екземпляри видавали 201.

**Повна черга (DPC, О1.2).** Засобом `load.py` з каркаса надсилаємо 3000 результатів, а в іншому терміналі тим самим засобом опитуємо `/health`:

```bash
py dpc/tools/load.py http://localhost:8000/v1/match-results dpc/tools/match.json --requests 3000 --concurrency 100
py dpc/tools/load.py http://localhost:8000/health --method GET --requests 3000 --concurrency 4
```

Прийнято 69 запитів, решта отримала 429. `/health` при цьому відповідав за 27 мс (p95).

**Втрачене оновлення (DPC, О1.4).** Дослід іде на окремій базі. Запускаємо без захисту, а потім ще раз із `RESOURCE_MODE=locked`:

```bash
RESOURCE_MODE=unprotected EXECUTION=local WORKERS=8 QUEUE_CAPACITY=1000 API_PORT=8010 DPC_POSTGRES_PORT=5434 docker compose -p c24-exp -f dpc/compose.yaml up -d --build api
py dpc/tools/load.py http://localhost:8010/v1/match-results dpc/tools/match.json --requests 500 --concurrency 50
curl -s localhost:8010/v1/player-rating/u-player3 -H "Authorization: Bearer dev-token"
docker compose -p c24-exp -f dpc/compose.yaml down -v
```

Без захисту сума рейтингів стала 4603 замість 4500, і сервіс показує `invariant_ok: false`. Із захистом сума лишилася 4500.

**Прискорення (DPC, О2.3).** Скрипт заміряє розрахунок для 1, 2 і 4 процесів, а `bench_table.py` з каркаса будує таблицю:

```bash
sh dpc/tools/speedup.sh > dpc/results/speedup-fresh.csv
py dpc/tools/bench_table.py dpc/results/speedup-fresh.csv
```

| Процесів | Час, с | Прискорення | Ефективність |
| --- | --- | --- | --- |
| 1 | 1,75 | 1,00 | 1,00 |
| 2 | 0,91 | 1,93 | 0,96 |
| 4 | 0,52 | 3,38 | 0,84 |

Профіль ([dpc/results/profile-cprofile.txt](dpc/results/profile-cprofile.txt)) показав, що на кожен запит близько 10 мс іде на запуск процесів. Ми перевірили, чи це гальмує, і створили пул заздалегідь (`POOL=warm`). Накладні витрати майже зникли, але прискорення на 4 процесах зросло лише з 3,38 до 3,40. Отже, справа не в запуску: обмежує сам розрахунок.

**Аварія після запису ефекту (DPC, О3.4).** Вмикаємо відмову за [інструкцією каркаса](https://github.com/a-kovt/distributed-parallel-computing-course/blob/main/docs/FAULTS.md) і надсилаємо результат:

```bash
docker compose exec api touch /faults/after_effect_before_ack
curl -s -X POST localhost:8000/v1/match-results -H "Authorization: Bearer dev-token" -H "Content-Type: application/json" -d '{"match_id":"m-fault-1","winner_id":"u-player1","loser_id":"u-player3"}'
docker compose logs api ray-head ray-worker | grep -E "fault.hit|effect.received"
```

Виконавець Ray падає одразу після запису ефекту, Ray повторює задачу, і приймач отримує ефект удруге з позначкою `repeat: true`. У базі рейтинг змінено один раз, інваріант виконано.

Середовище дослідів: Ryzen 7 9800X3D, 31 ГБ ОЗП, Docker Desktop, Windows 11.

## Хто що робив

| Учасник | Web | DPC |
| --- | --- | --- |
| Литвинов Ю. О. | модель, ідемпотентність | паралельний розрахунок; об'єднання проєктів в один репозиторій |
| Константінов О. К. | схема БД, дослід гонки | черга й обробники, прискорення; перенесення DPC на каркас |
| Богдан Ю. В. | реєстрація, вхід, шари Web | задачі Ray, приймач ефектів |
| Алєксандрова Л. А. | контракт, клієнт, доступ і функція організатора | захист рейтингу, керована відмова |
