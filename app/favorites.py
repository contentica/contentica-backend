from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from .activity import record_activity
from .db import Db
from .models import ActivityKind, Favorite
from .peers import CurrentAccount, PeerServices
from .schemas import Id, MaterialOut, Page, Pagination

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("")
def favorites(
    db: Db, user: CurrentAccount, peers: PeerServices, pagination: Annotated[Pagination, Query()],
) -> Page[MaterialOut]:
    owner = Favorite.user_id == user.id
    ids = list(db.scalars(
        select(Favorite.material_id)
        .where(owner)
        .order_by(Favorite.created_at.desc(), Favorite.material_id)
        .limit(pagination.limit)
        .offset(pagination.offset)
    ))
    total = db.scalar(select(func.count()).select_from(Favorite).where(owner))
    return Page[MaterialOut](
        items=peers.ordered_materials(ids),
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.put("/{material_id}", status_code=204)
def add_favorite(material_id: Id, db: Db, user: CurrentAccount, peers: PeerServices) -> Response:
    if material_id not in peers.materials([material_id]):
        raise HTTPException(404, "Материал не найден")
    statement = insert(Favorite).values(user_id=user.id, material_id=material_id)
    added = db.scalar(statement.on_conflict_do_nothing().returning(Favorite.material_id))
    if added is not None:
        record_activity(db, user.id, ActivityKind.FAVORITE_ADDED, material_id=material_id)
    db.commit()
    return Response(status_code=204)


@router.delete("/{material_id}", status_code=204)
def remove_favorite(material_id: Id, db: Db, user: CurrentAccount) -> Response:
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.material_id == material_id))
    db.commit()
    return Response(status_code=204)
