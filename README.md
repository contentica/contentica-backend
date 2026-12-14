# Контентика API

Сервер базы учебных материалов и персональных траекторий. API работает на FastAPI, данные хранятся в PostgreSQL 17+. Схема версионируется миграциями Alembic.

## Запуск через Docker Compose

1. Скопируйте `.env.example` в `.env`.
2. Заполните `POSTGRES_PASSWORD` и `JWT_SECRET` двумя разными случайными значениями. Для каждого значения можно выполнить `python -c "import secrets; print(secrets.token_hex(32))"`.
3. Выполните команды из корня проекта.

```bash
docker compose up --build -d --wait
docker compose exec api python -m app.seed
```

API доступен на `http://localhost:8000`. Swagger UI находится по адресу `http://localhost:8000/docs`, схема OpenAPI — по адресу `http://localhost:8000/openapi.json`. Compose применяет миграции перед запуском. Данные сохраняются в томе PostgreSQL. Скрипт демоданных добавляет восемь материалов и три готовые программы по трём направлениям. Повторный запуск обновляет эти записи и сохраняет их идентификаторы.

## Запуск с существующей PostgreSQL

Подготовьте пустую БД PostgreSQL 17+ с кодировкой UTF-8. Укажите в `.env` значения `JWT_SECRET` и `DATABASE_URL`, например `postgresql+psycopg://contentica:PASSWORD@127.0.0.1:5432/contentica`. Если пароль содержит спецсимволы URL, используйте процентное кодирование.

Создайте и активируйте виртуальное окружение Python 3.11+ и выполните:

```bash
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --reload
```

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

## Устройство

- `auth.py` — регистрация, токены и текущий пользователь.
- `catalog.py` — направления, материалы, готовые программы и избранное.
- `trajectories.py` — личные траектории, порядок материалов и прогресс.
- `models.py` — модели SQLAlchemy. Отметка прохождения хранится у материала внутри конкретной траектории.
- `schemas.py` — входные и выходные модели Pydantic.
- `migrations/` и `app/seed.py` — схема PostgreSQL и демонстрационный каталог.
