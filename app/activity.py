from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from .db import Db
from .models import ActivityEvent, ActivityKind
from .peers import CurrentAccount
from .schemas import ActivityOut, Page, Pagination

router = APIRouter(prefix="/activity", tags=["activity"])


def record_activity(
    db: Db, user_id: int, kind: ActivityKind, *,
    material_id: int | None = None,
    collection_id: int | None = None,
    trajectory_id: int | None = None,
) -> None:
    db.add(ActivityEvent(
        user_id=user_id, kind=kind.value, material_id=material_id,
        collection_id=collection_id, trajectory_id=trajectory_id,
    ))


@router.get("")
def activity(db: Db, user: CurrentAccount, pagination: Annotated[Pagination, Query()]) -> Page[ActivityOut]:
    owner = ActivityEvent.user_id == user.id
    events = db.scalars(
        select(ActivityEvent).where(owner).order_by(ActivityEvent.id.desc())
        .limit(pagination.limit).offset(pagination.offset)
    )
    return Page[ActivityOut](
        items=[ActivityOut.model_validate(event) for event in events],
        total=db.scalar(select(func.count()).select_from(ActivityEvent).where(owner)),
        limit=pagination.limit,
        offset=pagination.offset,
    )
