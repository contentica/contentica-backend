# Контентика API

Backend базы учебных материалов и персональных траекторий состоит из трёх HTTP-микросервисов на FastAPI. API-шлюз сохраняет единый адрес и контракт фронтенда.

| Процесс | Зона ответственности | Хранилище |
|---|---|---|
| `identity` | Регистрация, вход, профиль и проверка JWT | `contentica_identity` |
| `catalog` | Направления, материалы, поиск и программы | `contentica_catalog` |
| `learning` | Избранное, коллекции, личные траектории, прогресс и история | `contentica_learning` |
| `gateway` | Маршрутизация, CORS, Swagger и общая проверка состояния | — |

Три базы работают на одном экземпляре PostgreSQL 17+. У каждого сервиса свой пользователь БД и своя история миграций Alembic. `learning` проверяет токен в `identity` по HTTP и получает карточки из `catalog` одним запросом на список. Внутренние сервисы доступны по сети Compose. На хост опубликован только порт шлюза.

## Запуск через Docker Compose

На Windows запустите Docker Desktop в режиме Linux-контейнеров. Из корня проекта выполните:

```powershell
powershell -NoProfile -File .\scripts\start.ps1
```

Скрипт на первом запуске создаёт `.env` со случайными секретами, собирает один образ и запускает пять контейнеров. Существующий `.env` используется повторно. Храните его вместе с томом PostgreSQL, чтобы сохранить доступ к базе между запусками.

Для ручного запуска скопируйте `.env.example` в `.env`. Задайте пять разных случайных значений для `POSTGRES_PASSWORD`, `IDENTITY_DB_PASSWORD`, `CATALOG_DB_PASSWORD`, `LEARNING_DB_PASSWORD` и `JWT_SECRET`. Например, выполните для каждого поля `python -c "import secrets; print(secrets.token_hex(32))"`. Затем:

```bash
docker compose build gateway
docker compose up --wait --wait-timeout 180 --no-build
```

Шлюз доступен на `http://localhost:8000`, Swagger UI на `http://localhost:8000/docs`, схема OpenAPI на `http://localhost:8000/openapi.json`. При занятом порте задайте `CONTENTICA_PORT` в `.env`. `GET /health` показывает состояние трёх сервисов и возвращает 503, если один из них недоступен. При старте каждый сервис применяет миграции своей БД. Пустой каталог автоматически заполняется восемью материалами и тремя программами. Для пустого каталога при первом запуске задайте `CONTENTICA_DEMO_DATA=false`. Для ручной загрузки или обновления демоданных выполните `docker compose exec catalog python -m app.seed`.

Для диагностики используйте `docker compose ps` и `docker compose logs --tail 100`. Команда `docker compose down` остановит контейнеры с сохранением баз в томе.

Сквозная проверка на тестовом стенде с демоданными запускается командой `python scripts/smoke.py` из окружения с установленными зависимостями. Она создаёт две тестовые учётные записи, проверяет права доступа и результат в 50%. Параметр `--recreate` пересоздаёт контейнеры текущего проекта и проверяет сохранность записей.

Если есть подготовленный архив образа приложения для Linux x86-64, распакуйте исходники и загрузите образ в Docker. Docker скачает зафиксированный образ PostgreSQL при необходимости.

```powershell
docker image load -i contentica-backend-linux-amd64.tar.gz
powershell -NoProfile -File .\scripts\start.ps1 -SkipBuild
```

У этой схемы отдельный том `services_postgres_data`. Данные из ранее запущенного одночастного MVP потребуют переноса в базы соответствующих сервисов. При чистом запуске достаточно выполнить команды выше.

## Запуск с существующей PostgreSQL

Подготовьте три пустые базы PostgreSQL 17+ с кодировкой UTF-8 и отдельными ролями-владельцами. Виртуальному окружению Python 3.11+ нужны зависимости из `requirements.txt`.

```bash
python -m pip install -r requirements.txt
```

Запускайте процессы в отдельных терминалах из корня проекта. Для первых трёх задайте свой `DATABASE_URL` в формате `postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/DATABASE`. Перед стартом выполните команду миграции в том же терминале. Для `identity` задайте также `JWT_SECRET`.

| Процесс | Миграция | Запуск |
|---|---|---|
| Identity | `python -m alembic -n identity upgrade head` | `python -m uvicorn app.identity_service:app --port 8001` |
| Catalog | `python -m alembic -n catalog upgrade head` | `python -m uvicorn app.catalog_service:app --port 8002` |
| Learning | `python -m alembic -n learning upgrade head` | `python -m uvicorn app.learning_service:app --port 8003` |
| Gateway | — | `python -m uvicorn app.main:app --port 8000` |

Запустите `python -m app.seed` с адресом БД каталога. При других портах задайте переменные `IDENTITY_URL`, `CATALOG_URL` и `LEARNING_URL` для процессов, которым нужны эти адреса.

Фронтенд на стандартном порту Vite подключается к API с `http://localhost:5173` или `http://127.0.0.1:5173`. Для другого адреса настройте `CORS_ORIGINS` как JSON-массив адресов с протоколом и портом.

## Контракт для фронтенда

### Авторизация

| Метод | Путь | Вход и результат |
|---|---|---|
| POST | `/auth/register` | JSON `{"email":"demo@example.com","username":"Демо","password":"example-password"}`. Ответ 201 с `id`, `email` и `username`. Повторный email возвращает 400. |
| POST | `/auth/login` | `application/x-www-form-urlencoded`, поля `username` (email) и `password`. Ответ с `access_token` и `token_type: "bearer"`. |
| GET | `/users/me` | Текущий пользователь. Требуется токен. |

Для защищённых маршрутов передавайте заголовок `Authorization: Bearer <access_token>`. Истёкший или неверный токен возвращает 401. Регистрация сохраняет Argon2-хеш пароля. Переменная `TOKEN_TTL_MINUTES` задаёт срок действия токена от 1 до 1440 минут. Пользователи прежней версии существовали только в памяти, поэтому для них нужны новые регистрации.

### Каталог и избранное

| Метод | Путь | Результат |
|---|---|---|
| GET | `/directions`, `/directions/{slug}` | Список направлений или одно направление с `id`, `slug`, `name`, `description`. |
| GET | `/materials`, `/materials/{material_id}` | Страница каталога или материал. Поля материала: `id`, `slug`, `title`, `description`, `url`, `format`, `level`, `tags`, `direction`. |
| GET | `/programs`, `/programs/{program_id}` | Готовые программы. Список поддерживает `direction`. В деталях есть `items` с полями `position` и `material`. |
| GET | `/favorites` | Страница материалов из избранного текущего пользователя. Требуется токен. |
| PUT, DELETE | `/favorites/{material_id}` | Добавить или убрать материал. Требуется токен. Успешный ответ 204 без тела. Повторный запрос сохраняет тот же результат. |

Постраничные ответы содержат `items`, `total`, `limit`, `offset`. По умолчанию `limit=30`, допустимый диапазон от 1 до 100. У каталога есть `q` для поиска по названию и описанию без учёта регистра, `direction` для slug направления, `tag` для точного тега, `level` и `format`. Допустимые значения уровня: `beginner`, `intermediate`, `advanced`. Форматы: `article`, `video`, `course`, `book`.

### Персональные траектории и прогресс

Все маршруты в таблице требуют токен. Чужая или отсутствующая траектория возвращает 404. Позиции материалов начинают отсчёт с 1.

| Метод | Путь | Вход и результат |
|---|---|---|
| GET | `/trajectories` | Страница личных траекторий с количеством материалов, числом пройденных и процентом. |
| POST | `/trajectories` | JSON `{"title":"Основы веба","description":""}`. Ответ 201 с деталями пустой траектории. |
| GET, PUT, DELETE | `/trajectories/{trajectory_id}` | Просмотр, замена названия и описания тем же JSON или удаление. Удаление возвращает 204. |
| PUT, DELETE | `/trajectories/{trajectory_id}/items/{material_id}` | Добавить материал в конец или удалить его. Ответ с обновлённой траекторией. |
| PUT | `/trajectories/{trajectory_id}/items/order` | JSON `{"material_ids":[3,1,2]}` со всеми текущими ID в нужном порядке. Неполный список, лишний ID или повтор дают 409. |
| PUT | `/trajectories/{trajectory_id}/items/{material_id}/completion` | JSON `{"completed":true}` или `{"completed":false}`. Ответ с обновлённой траекторией. |

В деталях траектории `items` содержит `position`, вложенный `material` и `completed_at` (дата в ISO 8601 или `null`). В `progress_percent` возвращается целый процент с округлением вниз. У пустой траектории 0%. Лимит одной траектории — 500 материалов. Ошибки API возвращают объект с полем `detail`.

### Коллекции и история

Все маршруты требуют токен. Чужая или отсутствующая коллекция возвращает 404.

| Метод | Путь | Вход и результат |
|---|---|---|
| GET, POST | `/collections` | Страница личных коллекций или создание с JSON `{"title":"Веб","description":""}`. Создание возвращает 201 и данные коллекции. |
| GET, PUT, DELETE | `/collections/{collection_id}` | Просмотр, замена названия и описания тем же JSON или удаление с ответом 204. |
| GET | `/collections/{collection_id}/items` | Страница материалов коллекции. |
| PUT, DELETE | `/collections/{collection_id}/items/{material_id}` | Добавление или удаление материала. Ответ 204 без тела. Повторный запрос сохраняет тот же результат. |
| GET | `/activity` | Страница истории от новых событий к старым. Событие содержит `id`, `kind`, `created_at` и связанные идентификаторы материалов, коллекций или траекторий. |

История обновляется при первом сохранении в избранное, создании коллекции и добавлении в неё материала, создании траектории и изменении отметки о прохождении. Запись об изменении сохраняется в одной транзакции с действием.

## Устройство

- `app/main.py` — шлюз. Точки входа сервисов находятся в `app/*_service.py`.
- `app/models.py` — модели SQLAlchemy, сгруппированные по метаданным трёх баз. Отметка прохождения хранится у материала внутри конкретной траектории.
- `app/schemas.py` — входные и выходные модели Pydantic.
- `migrations/` содержит схему каждого сервиса. `app/seed.py` заполняет базу каталога.
