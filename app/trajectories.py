from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from .activity import record_activity
from .db import Db
from .models import ActivityKind, Trajectory, TrajectoryItem
from .peers import CurrentAccount, Peers, PeerServices
from .schemas import (
    CompletionUpdate,
    Id,
    MaterialOut,
    Page,
    Pagination,
    TrajectoryCreate,
    TrajectoryDetail,
    TrajectoryItemOut,
    TrajectoryOrder,
    TrajectoryOut,
    TrajectoryWrite,
)

router = APIRouter(prefix="/trajectories", tags=["trajectories"])
MAX_ITEMS = 500


def owned_trajectory(db: Db, user_id: int, trajectory_id: int, *, for_update: bool = False) -> Trajectory:
    statement = (
        select(Trajectory)
        .where(Trajectory.id == trajectory_id, Trajectory.user_id == user_id)
        .options(selectinload(Trajectory.items))
    )
    if for_update:
        # All mutations lock the parent before reading the ordered items.
        statement = statement.with_for_update(of=Trajectory)
    trajectory = db.scalar(statement)
    if trajectory is None:
        raise HTTPException(404, "Траектория не найдена")
    return trajectory


def get_item(trajectory: Trajectory, material_id: int) -> TrajectoryItem:
    for item in trajectory.items:
        if item.material_id == material_id:
            return item
    raise HTTPException(404, "Материал не найден в траектории")


def summary(trajectory: Trajectory, total: int, completed: int) -> TrajectoryOut:
    return TrajectoryOut(
        id=trajectory.id,
        source_program_id=trajectory.source_program_id,
        title=trajectory.title,
        description=trajectory.description,
        created_at=trajectory.created_at,
        total_items=total,
        completed_items=completed,
        progress_percent=100 * completed // total if total else 0,
    )


def detail(
    trajectory: Trajectory,
    peers: Peers,
    *,
    new_material_ids: Sequence[int] = (),
    materials: dict[int, MaterialOut] | None = None,
) -> TrajectoryDetail:
    items = sorted(trajectory.items, key=lambda item: item.position)
    if materials is None:
        materials = peers.materials([item.material_id for item in items])
    if any(material_id not in materials for material_id in new_material_ids):
        raise HTTPException(404, "Материал не найден")
    if any(item.material_id not in materials for item in items):
        raise HTTPException(502, "Каталог не вернул сохранённый материал")
    completed = sum(item.completed_at is not None for item in items)
    return TrajectoryDetail(
        **summary(trajectory, len(items), completed).model_dump(),
        items=[
            TrajectoryItemOut(
                position=item.position, material=materials[item.material_id], completed_at=item.completed_at
            )
            for item in items
        ],
    )


@router.get("")
def list_trajectories(
    db: Db, user: CurrentAccount, pagination: Annotated[Pagination, Query()],
) -> Page[TrajectoryOut]:
    statement = (
        select(Trajectory, func.count(TrajectoryItem.material_id), func.count(TrajectoryItem.completed_at))
        .outerjoin(TrajectoryItem)
        .where(Trajectory.user_id == user.id)
        .group_by(Trajectory.id)
        .order_by(Trajectory.id.desc())
        .limit(pagination.limit)
        .offset(pagination.offset)
    )
    rows = db.execute(statement)
    total = db.scalar(select(func.count()).select_from(Trajectory).where(Trajectory.user_id == user.id))
    return Page[TrajectoryOut](
        items=[summary(trajectory, size, completed) for trajectory, size, completed in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post("", status_code=201)
def create_trajectory(data: TrajectoryCreate, db: Db, user: CurrentAccount, peers: PeerServices) -> TrajectoryDetail:
    if len(set(data.material_ids)) != len(data.material_ids):
        raise HTTPException(422, "Материалы в траектории не должны повторяться")
    materials = peers.materials(data.material_ids)
    if any(material_id not in materials for material_id in data.material_ids):
        raise HTTPException(404, "Материал не найден")
    trajectory = Trajectory(
        user_id=user.id,
        title=data.title,
        description=data.description,
        items=[
            TrajectoryItem(material_id=material_id, position=position)
            for position, material_id in enumerate(data.material_ids, start=1)
        ],
    )
    db.add(trajectory)
    db.flush()
    record_activity(db, user.id, ActivityKind.TRAJECTORY_CREATED, trajectory_id=trajectory.id)
    result = detail(trajectory, peers, materials=materials)
    db.commit()
    return result


@router.get("/programs")
def imported_programs(db: Db, user: CurrentAccount) -> dict[int, int]:
    return dict(db.execute(
        select(Trajectory.source_program_id, Trajectory.id)
        .where(Trajectory.user_id == user.id, Trajectory.source_program_id.is_not(None))
    ).all())


@router.put("/programs/{program_id}")
def import_program(program_id: Id, db: Db, user: CurrentAccount, peers: PeerServices) -> TrajectoryDetail:
    program = peers.program(program_id)
    if not 0 < len(program.items) <= MAX_ITEMS:
        raise HTTPException(422, "Недопустимое количество карточек в программе")
    # A unique key serializes concurrent clicks. Never replace the user's edits or progress.
    new_id = db.scalar(
        insert(Trajectory)
        .values(user_id=user.id, source_program_id=program.id,
                title=program.title[:120], description=program.description)
        .on_conflict_do_nothing(constraint="uq_user_program")
        .returning(Trajectory.id)
    )
    if new_id is None:
        existing = db.scalar(select(Trajectory.id).where(
            Trajectory.user_id == user.id, Trajectory.source_program_id == program_id,
        ))
        if existing is None:
            raise HTTPException(409, "Траектория удалена. Повторите добавление.")
        return detail(owned_trajectory(db, user.id, existing), peers)
    db.add_all([
        TrajectoryItem(trajectory_id=new_id, material_id=item.material.id, position=item.position)
        for item in program.items
    ])
    record_activity(db, user.id, ActivityKind.TRAJECTORY_CREATED, trajectory_id=new_id)
    db.flush()
    result = detail(owned_trajectory(db, user.id, new_id), peers,
                    materials={item.material.id: item.material for item in program.items})
    db.commit()
    return result


@router.get("/{trajectory_id}")
def trajectory_details(trajectory_id: Id, db: Db, user: CurrentAccount, peers: PeerServices) -> TrajectoryDetail:
    return detail(owned_trajectory(db, user.id, trajectory_id), peers)


@router.put("/{trajectory_id}")
def edit_trajectory(
    trajectory_id: Id, data: TrajectoryWrite, db: Db, user: CurrentAccount, peers: PeerServices,
) -> TrajectoryDetail:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    trajectory.title = data.title
    trajectory.description = data.description
    result = detail(trajectory, peers)
    db.commit()
    return result


@router.delete("/{trajectory_id}", status_code=204)
def delete_trajectory(trajectory_id: Id, db: Db, user: CurrentAccount) -> Response:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    # Cascade membership deletion in PostgreSQL, including completed entries.
    db.execute(delete(Trajectory).where(Trajectory.id == trajectory.id))
    db.commit()
    return Response(status_code=204)


@router.put("/{trajectory_id}/items/order")
def reorder_items(
    trajectory_id: Id, data: TrajectoryOrder, db: Db, user: CurrentAccount, peers: PeerServices,
) -> TrajectoryDetail:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    items_by_id = {item.material_id: item for item in trajectory.items}
    if len(data.material_ids) != len(items_by_id) or set(data.material_ids) != items_by_id.keys():
        raise HTTPException(409, "Передайте все текущие материалы траектории без повторов")
    for position, material_id in enumerate(data.material_ids, start=1):
        items_by_id[material_id].position = position
    result = detail(trajectory, peers)
    db.commit()
    return result


@router.put("/{trajectory_id}/items/{material_id}")
def add_item(
    trajectory_id: Id, material_id: Id, db: Db, user: CurrentAccount, peers: PeerServices,
) -> TrajectoryDetail:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    new_material = all(item.material_id != material_id for item in trajectory.items)
    if new_material:
        if len(trajectory.items) >= MAX_ITEMS:
            raise HTTPException(409, "Достигнут лимит материалов в траектории")
        trajectory.items.append(TrajectoryItem(material_id=material_id, position=len(trajectory.items) + 1))
    result = detail(trajectory, peers, new_material_ids=[material_id] if new_material else [])
    db.commit()
    return result


@router.delete("/{trajectory_id}/items/{material_id}")
def remove_item(
    trajectory_id: Id, material_id: Id, db: Db, user: CurrentAccount, peers: PeerServices,
) -> TrajectoryDetail:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    for item in trajectory.items:
        if item.material_id == material_id:
            db.delete(item)
            trajectory.items.remove(item)
            break
    for position, item in enumerate(trajectory.items, start=1):
        item.position = position
    result = detail(trajectory, peers)
    db.commit()
    return result


@router.put("/{trajectory_id}/items/{material_id}/completion")
def update_completion(
    trajectory_id: Id, material_id: Id, data: CompletionUpdate, db: Db, user: CurrentAccount, peers: PeerServices,
) -> TrajectoryDetail:
    trajectory = owned_trajectory(db, user.id, trajectory_id, for_update=True)
    item = get_item(trajectory, material_id)
    if data.completed != (item.completed_at is not None):
        item.completed_at = datetime.now(timezone.utc) if data.completed else None
        kind = ActivityKind.MATERIAL_COMPLETED if data.completed else ActivityKind.COMPLETION_CLEARED
        record_activity(db, user.id, kind, material_id=material_id, trajectory_id=trajectory.id)
    result = detail(trajectory, peers)
    db.commit()
    return result
