from argparse import ArgumentParser

from sqlalchemy import create_engine, delete, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .config import DatabaseSettings
from .models import Direction, Material, Program, ProgramItem

DIRECTIONS = [
    ("frontend", "Frontend", "Разработка интерфейсов для веба"),
    ("backend", "Backend", "Разработка серверной части и работа с данными"),
    ("design", "Дизайн", "Проектирование доступных интерфейсов"),
]

MATERIALS = [
    {
        "slug": "html-basics",
        "direction": "frontend",
        "title": "Введение в HTML",
        "description": "Научитесь размечать структуру веб-страницы.",
        "url": "https://developer.mozilla.org/ru/docs/Learn_web_development/Core/Structuring_content",
        "format": "article",
        "level": "beginner",
        "tags": ["html", "web"],
    },
    {
        "slug": "css-layout",
        "direction": "frontend",
        "title": "Вёрстка на CSS",
        "description": "Практика с сетками, Flexbox и адаптивной вёрсткой.",
        "url": "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/CSS_layout",
        "format": "article",
        "level": "intermediate",
        "tags": ["css", "web"],
    },
    {
        "slug": "javascript-guide",
        "direction": "frontend",
        "title": "Руководство по JavaScript",
        "description": "Типы, функции, объекты и другие основы JavaScript.",
        "url": "https://developer.mozilla.org/ru/docs/Web/JavaScript/Guide",
        "format": "article",
        "level": "beginner",
        "tags": ["javascript", "web"],
    },
    {
        "slug": "python-tutorial",
        "direction": "backend",
        "title": "Учебник Python",
        "description": "Изучите синтаксис Python, функции и основные структуры данных.",
        "url": "https://docs.python.org/3/tutorial/",
        "format": "book",
        "level": "beginner",
        "tags": ["python"],
    },
    {
        "slug": "fastapi-tutorial",
        "direction": "backend",
        "title": "Руководство FastAPI",
        "description": "Создайте HTTP-эндпоинты и опишите входные данные.",
        "url": "https://fastapi.tiangolo.com/tutorial/",
        "format": "course",
        "level": "intermediate",
        "tags": ["python", "api"],
    },
    {
        "slug": "postgresql-tutorial",
        "direction": "backend",
        "title": "Введение в PostgreSQL",
        "description": "Таблицы, соединения и транзакции на примерах SQL.",
        "url": "https://www.postgresql.org/docs/17/tutorial.html",
        "format": "book",
        "level": "beginner",
        "tags": ["sql", "database"],
    },
    {
        "slug": "accessibility-intro",
        "direction": "design",
        "title": "Введение в веб-доступность",
        "description": "Первые шаги в проектировании доступных интерфейсов.",
        "url": "https://www.w3.org/WAI/fundamentals/accessibility-intro/",
        "format": "article",
        "level": "beginner",
        "tags": ["accessibility", "ux"],
    },
    {
        "slug": "accessibility-perspectives",
        "direction": "design",
        "title": "Доступность в повседневных сценариях",
        "description": "Серия видеопримеров про контраст, клавиатуру и читаемость.",
        "url": "https://www.w3.org/WAI/perspective-videos/",
        "format": "video",
        "level": "beginner",
        "tags": ["accessibility", "ux"],
    },
    {
        "slug": "box-model",
        "direction": "frontend",
        "title": "Блочная модель CSS",
        "description": "Посчитайте, как отступы, границы и box-sizing влияют на ширину карточки.",
        "url": "https://doka.guide/css/box-model/",
        "format": "article",
        "level": "beginner",
        "tags": ["css", "вёрстка"],
    },
    {
        "slug": "flex",
        "direction": "frontend",
        "title": "Выравнивание элементов с Flexbox",
        "description": "Соберите панель навигации и разберитесь, как работают главная и поперечная оси.",
        "url": "https://doka.guide/css/flexbox-guide/",
        "format": "article",
        "level": "beginner",
        "tags": ["css", "flexbox"],
    },
    {
        "slug": "grid",
        "direction": "frontend",
        "title": "Двумерные сетки в CSS Grid",
        "description": "Постройте сетку карточек с гибкими колонками и именованными областями.",
        "url": "https://doka.guide/css/grid-guide/",
        "format": "article",
        "level": "intermediate",
        "tags": ["css", "grid"],
    },
    {
        "slug": "js-promises",
        "direction": "frontend",
        "title": "Промисы и цепочки запросов",
        "description": "Научитесь обрабатывать результат асинхронной операции и передавать ошибку по цепочке.",
        "url": "https://developer.mozilla.org/ru/docs/Web/JavaScript/Guide/Using_promises",
        "format": "article",
        "level": "intermediate",
        "tags": ["javascript", "promise"],
    },
    {
        "slug": "fetch",
        "direction": "frontend",
        "title": "Запросы к API через fetch",
        "description": "Запросите JSON, проверьте статус ответа и отправьте данные формы на сервер.",
        "url": "https://developer.mozilla.org/ru/docs/Web/API/Fetch_API/Using_Fetch",
        "format": "article",
        "level": "intermediate",
        "tags": ["javascript", "api"],
    },
    {
        "slug": "event-loop",
        "direction": "frontend",
        "title": "Цикл событий и микрозадачи",
        "description": "Предскажите порядок выполнения обработчиков, промисов и таймеров в браузере.",
        "url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model",
        "format": "article",
        "level": "advanced",
        "tags": ["javascript", "event loop"],
    },
    {
        "slug": "react-start",
        "direction": "frontend",
        "title": "React с нуля",
        "description": "Создайте первый компонент, выведите список и добавьте обработчик нажатия.",
        "url": "https://ru.react.dev/learn",
        "format": "course",
        "level": "beginner",
        "tags": ["react", "jsx"],
    },
    {
        "slug": "react-state",
        "direction": "frontend",
        "title": "Как устроено состояние компонента",
        "description": "Разберитесь, как React запоминает данные между рендерами и обновляет интерфейс.",
        "url": "https://ru.react.dev/learn/state-a-components-memory",
        "format": "article",
        "level": "intermediate",
        "tags": ["react", "state"],
    },
    {
        "slug": "react-effects",
        "direction": "frontend",
        "title": "Синхронизация через эффекты",
        "description": "Подключите внешний источник данных и освободите ресурсы при размонтировании компонента.",
        "url": "https://ru.react.dev/learn/synchronizing-with-effects",
        "format": "article",
        "level": "advanced",
        "tags": ["react", "useeffect"],
    },
    {
        "slug": "py-data",
        "direction": "backend",
        "title": "Списки, множества и словари Python",
        "description": "Выберите структуру для очереди, набора уникальных значений или словаря по ключу.",
        "url": "https://docs.python.org/3/tutorial/datastructures.html",
        "format": "article",
        "level": "beginner",
        "tags": ["python", "структуры данных"],
    },
    {
        "slug": "py-errors",
        "direction": "backend",
        "title": "Исключения в Python",
        "description": "Обработайте неверный ввод и научитесь освобождать ресурсы даже при ошибке.",
        "url": "https://docs.python.org/3/tutorial/errors.html",
        "format": "article",
        "level": "beginner",
        "tags": ["python", "ошибки"],
    },
    {
        "slug": "py-async",
        "direction": "backend",
        "title": "Корутины и задачи asyncio",
        "description": "Запустите несколько операций ввода-вывода параллельно и настройте отмену задачи.",
        "url": "https://docs.python.org/3/library/asyncio-task.html",
        "format": "article",
        "level": "advanced",
        "tags": ["python", "asyncio"],
    },
    {
        "slug": "api-body",
        "direction": "backend",
        "title": "Валидация тела запроса в FastAPI",
        "description": "Опишите поля модели Pydantic и посмотрите, как они отражаются в схеме API.",
        "url": "https://fastapi.tiangolo.com/ru/tutorial/body/",
        "format": "article",
        "level": "intermediate",
        "tags": ["python", "api", "pydantic"],
    },
    {
        "slug": "api-deps",
        "direction": "backend",
        "title": "Зависимости в FastAPI",
        "description": "Вынесите общие параметры нескольких маршрутов в одну зависимость.",
        "url": "https://fastapi.tiangolo.com/ru/tutorial/dependencies/",
        "format": "article",
        "level": "intermediate",
        "tags": ["fastapi", "api"],
    },
    {
        "slug": "api-test",
        "direction": "backend",
        "title": "Тестирование API с TestClient",
        "description": "Напишите тест маршрута, проверьте код ответа и содержимое JSON.",
        "url": "https://fastapi.tiangolo.com/ru/tutorial/testing/",
        "format": "article",
        "level": "intermediate",
        "tags": ["fastapi", "pytest"],
    },
    {
        "slug": "sql-joins",
        "direction": "backend",
        "title": "Соединение таблиц в SQL",
        "description": "Сравните внутреннее и левое соединения таблиц с неполными данными.",
        "url": "https://www.postgresql.org/docs/17/tutorial-join.html",
        "format": "article",
        "level": "beginner",
        "tags": ["postgresql", "sql"],
    },
    {
        "slug": "sql-transactions",
        "direction": "backend",
        "title": "Транзакции в PostgreSQL",
        "description": "Объедините связанные изменения в одну операцию и откатите неудачную попытку.",
        "url": "https://www.postgresql.org/docs/17/tutorial-transactions.html",
        "format": "article",
        "level": "intermediate",
        "tags": ["postgresql", "sql"],
    },
    {
        "slug": "sql-plans",
        "direction": "backend",
        "title": "Планы запросов и EXPLAIN",
        "description": "Научитесь читать стоимость операций и сравните сканирование таблицы с использованием индекса.",
        "url": "https://www.postgresql.org/docs/17/using-explain.html",
        "format": "article",
        "level": "advanced",
        "tags": ["postgresql", "оптимизация"],
    },
    {
        "slug": "ux-first",
        "direction": "design",
        "title": "Как спроектировать доступный интерфейс",
        "description": "Проверьте контраст текста, размер элементов, читаемость навигации и подсказки к полям.",
        "url": "https://www.w3.org/WAI/tips/designing/",
        "format": "article",
        "level": "beginner",
        "tags": ["ux", "ui"],
    },
    {
        "slug": "ux-structure",
        "direction": "design",
        "title": "Смысловая структура страницы",
        "description": "Разбейте длинную страницу на области и составьте понятную иерархию заголовков.",
        "url": "https://www.w3.org/WAI/tutorials/page-structure/",
        "format": "course",
        "level": "beginner",
        "tags": ["ux", "навигация"],
    },
    {
        "slug": "ux-menu",
        "direction": "design",
        "title": "Проектирование меню и навигации",
        "description": "Продумайте структуру меню и обозначьте текущий раздел для мыши и клавиатуры.",
        "url": "https://www.w3.org/WAI/tutorials/menus/",
        "format": "course",
        "level": "intermediate",
        "tags": ["ux", "навигация"],
    },
    {
        "slug": "ux-images",
        "direction": "design",
        "title": "Изображения и альтернативный текст",
        "description": "Различайте декоративные и содержательные иллюстрации и подбирайте к ним описания.",
        "url": "https://www.w3.org/WAI/tutorials/images/",
        "format": "course",
        "level": "beginner",
        "tags": ["контент", "accessibility"],
    },
    {
        "slug": "ux-forms",
        "direction": "design",
        "title": "Формы, которые легко заполнить",
        "description": "Спроектируйте подписи, группы полей и сообщения об ошибках для формы регистрации.",
        "url": "https://www.w3.org/WAI/tutorials/forms/",
        "format": "course",
        "level": "intermediate",
        "tags": ["ux", "формы"],
    },
    {
        "slug": "ux-notify",
        "direction": "design",
        "title": "Как сообщать об ошибках в форме",
        "description": "Помогите пользователю найти ошибку, исправить её и понять, что форма отправлена.",
        "url": "https://www.w3.org/WAI/tutorials/forms/notifications/",
        "format": "article",
        "level": "intermediate",
        "tags": ["формы", "микротекст"],
    },
    {
        "slug": "ux-contrast",
        "direction": "design",
        "title": "Контраст текста и фона",
        "description": "Разберитесь, как проверить сочетание цветов для мелкого и крупного текста по WCAG.",
        "url": "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html",
        "format": "article",
        "level": "intermediate",
        "tags": ["цвет", "wcag"],
    },
    {
        "slug": "ux-dialog",
        "direction": "design",
        "title": "Модальные окна и управление фокусом",
        "description": "Опишите поведение фокуса при открытии и закрытии диалога, а также работу клавиши Escape.",
        "url": "https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/",
        "format": "article",
        "level": "advanced",
        "tags": ["ui", "aria"],
    },
    {
        "slug": "ux-tabs",
        "direction": "design",
        "title": "Доступные вкладки для сложного интерфейса",
        "description": "Выберите автоматическую или ручную активацию и задайте переходы с клавиатуры.",
        "url": "https://www.w3.org/WAI/ARIA/apg/patterns/tabs/",
        "format": "article",
        "level": "advanced",
        "tags": ["ui", "aria"],
    },
    {
        "slug": "ux-check",
        "direction": "design",
        "title": "Первичная проверка доступности сайта",
        "description": "Пройдите по странице без мыши, увеличьте масштаб и проверьте подписи и заголовки.",
        "url": "https://www.w3.org/WAI/test-evaluate/preliminary/",
        "format": "article",
        "level": "beginner",
        "tags": ["аудит", "accessibility"],
    },
]

PROGRAMS = [
    (
        "frontend-start", "frontend", "Первые шаги во frontend",
        "Разметка, стили и основы JavaScript.",
        ["html-basics", "css-layout", "javascript-guide"],
    ),
    (
        "python-backend-start", "backend", "Введение в backend на Python",
        "От синтаксиса Python до API и реляционных данных.",
        ["python-tutorial", "fastapi-tutorial", "postgresql-tutorial"],
    ),
    (
        "accessible-design", "design", "Основы доступного дизайна",
        "Принципы доступности веб-интерфейсов.",
        ["accessibility-intro", "accessibility-perspectives"],
    ),
    (
        "layouts", "frontend", "Вёрстка интерфейсов на CSS",
        "От блочной модели до адаптивной сетки. Соберите меню, секцию карточек и макет целой страницы.",
        ["box-model", "flex", "grid", "css-layout"],
    ),
    (
        "react-data", "frontend", "От запросов JavaScript к приложению на React",
        "Разберитесь с асинхронными запросами и подключите данные к компонентам React.",
        ["js-promises", "fetch", "event-loop", "react-start", "react-state", "react-effects"],
    ),
    (
        "fastapi-practice", "backend", "Разработка и тестирование API",
        "Пройдите путь от обработки исключений до зависимостей, тестов и асинхронного кода.",
        ["py-data", "py-errors", "fastapi-tutorial", "api-body", "api-deps", "api-test", "py-async"],
    ),
    (
        "sql-practice", "backend", "Запросы и транзакции в PostgreSQL",
        "Научитесь объединять таблицы, сохранять согласованные изменения и читать планы запросов.",
        ["postgresql-tutorial", "sql-joins", "sql-transactions", "sql-plans"],
    ),
    (
        "ux-layout", "design", "Структура и навигация сайта",
        "Продумайте иерархию страницы, меню и иллюстрации. Проверьте макет на доступность.",
        ["ux-first", "ux-structure", "ux-menu", "ux-images", "ux-contrast", "ux-check"],
    ),
    (
        "ux-components", "design", "Проектирование интерактивных компонентов",
        "Составьте сценарии заполнения форм, обработки ошибок и управления с клавиатуры.",
        ["ux-forms", "ux-notify", "ux-dialog", "ux-tabs"],
    ),
]


def upsert_catalog_entry(session: Session, model, **values) -> int:
    statement = insert(model).values(**values)
    statement = statement.on_conflict_do_update(
        index_elements=[model.slug],
        set_={key: value for key, value in values.items() if key != "slug"},
    ).returning(model.id)
    return session.execute(statement).scalar_one()


def seed(*, if_empty: bool = False, missing_only: bool = False) -> None:
    engine = create_engine(DatabaseSettings().sqlalchemy_url())
    try:
        with Session(engine) as session, session.begin():
            if if_empty and session.scalar(select(exists().where(Material.id.is_not(None)))):
                return
            # Keep custom edits and all external references when updating an existing volume.
            existing = {
                model: dict(session.execute(select(model.slug, model.id)).all()) if missing_only else {}
                for model in (Direction, Material, Program)
            }
            directions = {
                slug: existing[Direction].get(slug) or upsert_catalog_entry(session, Direction, slug=slug, name=name, description=description)
                for slug, name, description in DIRECTIONS
            }
            materials = {}
            for entry in MATERIALS:
                data = entry.copy()
                direction = data.pop("direction")
                materials[data["slug"]] = existing[Material].get(data["slug"]) or upsert_catalog_entry(
                    session, Material, direction_id=directions[direction], **data
                )
            for slug, direction, title, description, item_slugs in PROGRAMS:
                if slug in existing[Program]:
                    continue
                program_id = upsert_catalog_entry(
                    session, Program, slug=slug, title=title, description=description,
                    direction_id=directions[direction],
                )
                session.execute(delete(ProgramItem).where(ProgramItem.program_id == program_id))
                session.execute(
                    insert(ProgramItem),
                    [
                        {"program_id": program_id, "material_id": materials[item_slug], "position": position}
                        for position, item_slug in enumerate(item_slugs, start=1)
                    ],
                )
    finally:
        engine.dispose()
    print(f"Демоданные готовы: {len(DIRECTIONS)} направления, {len(MATERIALS)} материалов, {len(PROGRAMS)} программы.")


if __name__ == "__main__":
    parser = ArgumentParser(description="Load the demonstration catalog")
    parser.add_argument("--if-empty", action="store_true", help="skip if the catalog already has materials")
    parser.add_argument("--missing-only", action="store_true", help="add new slugs without changing existing entries")
    args = parser.parse_args()
    seed(if_empty=args.if_empty, missing_only=args.missing_only)
