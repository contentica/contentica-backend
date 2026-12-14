from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Response
from pydantic import Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import Select

from .auth import CurrentUser
from .db import Db
from .models import Direction, Favorite, Material, MaterialFormat, MaterialLevel, Program
from .schemas import TEXT_PATTERN, DirectionOut, Id, MaterialOut, Page, Pagination, ProgramDetail, ProgramOut

router = APIRouter()


class MaterialQuery(Pagination):
    q: str = Field(default="", max_length=120, pattern=TEXT_PATTERN)
    direction: str | None = Field(default=None, max_length=80, pattern=TEXT_PATTERN)
    level: MaterialLevel | None = None
    format: MaterialFormat | None = None
    tag: str | None = Field(default=None, max_length=60, pattern=TEXT_PATTERN)


def material_page(db: Db, statement: Select, pagination: Pagination) -> Page[MaterialOut]:
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    materials = db.scalars(statement.limit(pagination.limit).offset(pagination.offset)).all()
    return Page[MaterialOut](
        items=[MaterialOut.model_validate(material) for material in materials],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


def find_material(db: Db, material_id: int) -> Material:
    material = db.get(Material, material_id)
    if material is None:
        raise HTTPException(404, "Материал не найден")
    return material


@router.get("/directions", tags=["catalog"], response_model=list[DirectionOut])
def directions(db: Db):
    return db.scalars(select(Direction).order_by(Direction.id)).all()


@router.get("/directions/{slug}", tags=["catalog"], response_model=DirectionOut)
def direction(slug: Annotated[str, Path(max_length=80, pattern=TEXT_PATTERN)], db: Db):
    item = db.scalar(select(Direction).where(Direction.slug == slug))
    if item is None:
        raise HTTPException(404, "Направление не найдено")
    return item


@router.get("/materials", tags=["catalog"], response_model=Page[MaterialOut])
def list_materials(db: Db, filters: Annotated[MaterialQuery, Query()]):
    statement = select(Material).order_by(Material.id)
    query = filters.q.strip()
    if query:
        statement = statement.where(
            or_(
                Material.title.collate("pg_c_utf8").icontains(query, autoescape=True),
                Material.description.collate("pg_c_utf8").icontains(query, autoescape=True),
            )
        )
    if filters.direction:
        statement = statement.where(Material.direction.has(slug=filters.direction))
    if filters.level:
        statement = statement.where(Material.level == filters.level.value)
    if filters.format:
        statement = statement.where(Material.format == filters.format.value)
    if filters.tag:
        statement = statement.where(Material.tags.contains([filters.tag]))
    return material_page(db, statement, filters)


@router.get("/materials/{material_id}", tags=["catalog"], response_model=MaterialOut)
def material_details(material_id: Id, db: Db):
    return find_material(db, material_id)


@router.get("/programs", tags=["catalog"], response_model=list[ProgramOut])
def programs(db: Db, direction: Annotated[str | None, Query(max_length=80, pattern=TEXT_PATTERN)] = None):
    statement = select(Program).order_by(Program.id)
    if direction:
        statement = statement.where(Program.direction.has(slug=direction))
    return db.scalars(statement).all()


@router.get("/programs/{program_id}", tags=["catalog"], response_model=ProgramDetail)
def program_details(program_id: Id, db: Db):
    program = db.get(Program, program_id, options=[selectinload(Program.items)])
    if program is None:
        raise HTTPException(404, "Программа не найдена")
    return program


@router.get("/favorites", tags=["favorites"], response_model=Page[MaterialOut])
def favorites(db: Db, user: CurrentUser, pagination: Annotated[Pagination, Query()]):
    statement = (
        select(Material)
        .join(Favorite, Favorite.material_id == Material.id)
        .where(Favorite.user_id == user.id)
        .order_by(Favorite.created_at.desc(), Material.id)
    )
    return material_page(db, statement, pagination)


@router.put("/favorites/{material_id}", tags=["favorites"], status_code=204)
def add_favorite(material_id: Id, db: Db, user: CurrentUser) -> Response:
    find_material(db, material_id)
    statement = insert(Favorite).values(user_id=user.id, material_id=material_id)
    db.execute(statement.on_conflict_do_nothing())
    db.commit()
    return Response(status_code=204)


@router.delete("/favorites/{material_id}", tags=["favorites"], status_code=204)
def remove_favorite(material_id: Id, db: Db, user: CurrentUser) -> Response:
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.material_id == material_id))
    db.commit()
    return Response(status_code=204)
