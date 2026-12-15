from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from .activity import record_activity
from .db import Db
from .models import ActivityKind, Collection, CollectionItem
from .peers import CurrentAccount, PeerServices
from .schemas import CollectionOut, CollectionWrite, Id, MaterialOut, Page, Pagination

router = APIRouter(prefix="/collections", tags=["collections"])


def owned_collection(db: Db, user_id: int, collection_id: int, *, for_update: bool = False) -> Collection:
    statement = select(Collection).where(Collection.user_id == user_id, Collection.id == collection_id)
    if for_update:
        statement = statement.with_for_update()
    collection = db.scalar(statement)
    if collection is None:
        raise HTTPException(404, "Коллекция не найдена")
    return collection


@router.get("")
def collections(db: Db, user: CurrentAccount, pagination: Annotated[Pagination, Query()]) -> Page[CollectionOut]:
    owner = Collection.user_id == user.id
    entries = db.scalars(
        select(Collection).where(owner).order_by(Collection.id.desc())
        .limit(pagination.limit).offset(pagination.offset)
    )
    return Page[CollectionOut](
        items=[CollectionOut.model_validate(entry) for entry in entries],
        total=db.scalar(select(func.count()).select_from(Collection).where(owner)),
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post("", status_code=201)
def create_collection(data: CollectionWrite, db: Db, user: CurrentAccount) -> CollectionOut:
    collection = Collection(user_id=user.id, title=data.title, description=data.description)
    db.add(collection)
    db.flush()
    record_activity(db, user.id, ActivityKind.COLLECTION_CREATED, collection_id=collection.id)
    db.commit()
    return CollectionOut.model_validate(collection)


@router.get("/{collection_id}")
def get_collection(collection_id: Id, db: Db, user: CurrentAccount) -> CollectionOut:
    return CollectionOut.model_validate(owned_collection(db, user.id, collection_id))


@router.put("/{collection_id}")
def edit_collection(collection_id: Id, data: CollectionWrite, db: Db, user: CurrentAccount) -> CollectionOut:
    collection = owned_collection(db, user.id, collection_id, for_update=True)
    collection.title = data.title
    collection.description = data.description
    db.commit()
    return CollectionOut.model_validate(collection)


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: Id, db: Db, user: CurrentAccount) -> Response:
    collection = owned_collection(db, user.id, collection_id, for_update=True)
    db.delete(collection)
    db.commit()
    return Response(status_code=204)


@router.get("/{collection_id}/items")
def collection_items(
    collection_id: Id, db: Db, user: CurrentAccount, peers: PeerServices,
    pagination: Annotated[Pagination, Query()],
) -> Page[MaterialOut]:
    owned_collection(db, user.id, collection_id)
    membership = CollectionItem.collection_id == collection_id
    ids = list(db.scalars(
        select(CollectionItem.material_id).where(membership)
        .order_by(CollectionItem.created_at.desc(), CollectionItem.material_id)
        .limit(pagination.limit).offset(pagination.offset)
    ))
    return Page[MaterialOut](
        items=peers.ordered_materials(ids),
        total=db.scalar(select(func.count()).select_from(CollectionItem).where(membership)),
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.put("/{collection_id}/items/{material_id}", status_code=204)
def add_collection_item(
    collection_id: Id, material_id: Id, db: Db, user: CurrentAccount, peers: PeerServices,
) -> Response:
    owned_collection(db, user.id, collection_id, for_update=True)
    if material_id not in peers.materials([material_id]):
        raise HTTPException(404, "Материал не найден")
    statement = insert(CollectionItem).values(collection_id=collection_id, material_id=material_id)
    added = db.scalar(statement.on_conflict_do_nothing().returning(CollectionItem.material_id))
    if added is not None:
        record_activity(
            db, user.id, ActivityKind.COLLECTION_MATERIAL_ADDED,
            collection_id=collection_id, material_id=material_id,
        )
    db.commit()
    return Response(status_code=204)


@router.delete("/{collection_id}/items/{material_id}", status_code=204)
def remove_collection_item(collection_id: Id, material_id: Id, db: Db, user: CurrentAccount) -> Response:
    owned_collection(db, user.id, collection_id, for_update=True)
    db.execute(delete(CollectionItem).where(
        CollectionItem.collection_id == collection_id, CollectionItem.material_id == material_id,
    ))
    db.commit()
    return Response(status_code=204)
