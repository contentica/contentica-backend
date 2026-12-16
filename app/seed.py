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
]


def upsert_catalog_entry(session: Session, model, **values) -> int:
    statement = insert(model).values(**values)
    statement = statement.on_conflict_do_update(
        index_elements=[model.slug],
        set_={key: value for key, value in values.items() if key != "slug"},
    ).returning(model.id)
    return session.execute(statement).scalar_one()


def seed(*, if_empty: bool = False) -> None:
    engine = create_engine(DatabaseSettings().sqlalchemy_url())
    try:
        with Session(engine) as session, session.begin():
            if if_empty and session.scalar(select(exists().where(Material.id.is_not(None)))):
                return
            directions = {
                slug: upsert_catalog_entry(session, Direction, slug=slug, name=name, description=description)
                for slug, name, description in DIRECTIONS
            }
            materials = {}
            for entry in MATERIALS:
                data = entry.copy()
                direction = data.pop("direction")
                materials[data["slug"]] = upsert_catalog_entry(
                    session, Material, direction_id=directions[direction], **data
                )
            for slug, direction, title, description, item_slugs in PROGRAMS:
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
    seed(if_empty=parser.parse_args().if_empty)
