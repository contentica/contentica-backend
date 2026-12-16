from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class MaterialFormat(StrEnum):
    ARTICLE = "article"
    VIDEO = "video"
    COURSE = "course"
    BOOK = "book"


class MaterialLevel(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ActivityKind(StrEnum):
    FAVORITE_ADDED = "favorite_added"
    COLLECTION_CREATED = "collection_created"
    COLLECTION_MATERIAL_ADDED = "collection_material_added"
    TRAJECTORY_CREATED = "trajectory_created"
    MATERIAL_COMPLETED = "material_completed"
    COMPLETION_CLEARED = "completion_cleared"


class IdentityBase(DeclarativeBase):
    pass


class CatalogBase(DeclarativeBase):
    pass


class LearningBase(DeclarativeBase):
    pass


class User(IdentityBase):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    username: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))


class Direction(CatalogBase):
    __tablename__ = "directions"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)


class Material(CatalogBase):
    __tablename__ = "materials"
    __table_args__ = (
        CheckConstraint(
            "format IN ('article', 'video', 'course', 'book')", name="ck_material_format"
        ),
        CheckConstraint(
            "level IN ('beginner', 'intermediate', 'advanced')", name="ck_material_level"
        ),
        Index("ix_materials_direction_id", "direction_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    direction_id: Mapped[int] = mapped_column(ForeignKey("directions.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    format: Mapped[str] = mapped_column(String(20))
    level: Mapped[str] = mapped_column(String(20))
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(60)), default=list)
    direction: Mapped[Direction] = relationship(lazy="joined")


class Favorite(LearningBase):
    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Program(CatalogBase):
    __tablename__ = "programs"
    __table_args__ = (Index("ix_programs_direction_id", "direction_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    direction_id: Mapped[int] = mapped_column(ForeignKey("directions.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    direction: Mapped[Direction] = relationship(lazy="joined")
    items: Mapped[list["ProgramItem"]] = relationship(
        order_by="ProgramItem.position", passive_deletes=True, lazy="raise"
    )

    @property
    def total_items(self) -> int:
        return len(self.items)

    @property
    def level(self) -> str:
        levels = list(MaterialLevel)
        return max((item.material.level for item in self.items), key=levels.index, default="beginner")

    @property
    def tags(self) -> list[str]:
        return sorted({tag for item in self.items for tag in item.material.tags})


class ProgramItem(CatalogBase):
    __tablename__ = "program_items"
    __table_args__ = (
        UniqueConstraint("program_id", "position", name="uq_program_item_position"),
        CheckConstraint("position >= 1", name="ck_program_item_position"),
    )

    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    material: Mapped[Material] = relationship(lazy="joined")


class Trajectory(LearningBase):
    __tablename__ = "trajectories"
    __table_args__ = (
        Index("ix_trajectories_user_id", "user_id"),
        UniqueConstraint("user_id", "source_program_id", name="uq_user_program"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    source_program_id: Mapped[int | None]
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    items: Mapped[list["TrajectoryItem"]] = relationship(
        order_by="TrajectoryItem.position", passive_deletes=True, lazy="raise"
    )


class TrajectoryItem(LearningBase):
    __tablename__ = "trajectory_items"
    __table_args__ = (
        UniqueConstraint(
            "trajectory_id", "position", name="uq_trajectory_item_position",
            deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint("position >= 1", name="ck_trajectory_item_position"),
    )

    trajectory_id: Mapped[int] = mapped_column(
        ForeignKey("trajectories.id", ondelete="CASCADE"), primary_key=True
    )
    material_id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Collection(LearningBase):
    __tablename__ = "collections"
    __table_args__ = (Index("ix_collections_user_id_id", "user_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CollectionItem(LearningBase):
    __tablename__ = "collection_items"

    collection_id: Mapped[int] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    material_id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ActivityEvent(LearningBase):
    __tablename__ = "activity_events"
    __table_args__ = (Index("ix_activity_events_user_id_id", "user_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    kind: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    material_id: Mapped[int | None]
    collection_id: Mapped[int | None]
    trajectory_id: Mapped[int | None]
