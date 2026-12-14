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


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    username: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))


class Direction(Base):
    __tablename__ = "directions"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)


class Material(Base):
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


class Favorite(Base):
    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Program(Base):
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


class ProgramItem(Base):
    __tablename__ = "program_items"
    __table_args__ = (
        UniqueConstraint("program_id", "position", name="uq_program_item_position"),
        CheckConstraint("position >= 1", name="ck_program_item_position"),
    )

    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    material: Mapped[Material] = relationship(lazy="joined")


class Trajectory(Base):
    __tablename__ = "trajectories"
    __table_args__ = (Index("ix_trajectories_user_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    items: Mapped[list["TrajectoryItem"]] = relationship(
        order_by="TrajectoryItem.position", passive_deletes=True, lazy="raise"
    )


class TrajectoryItem(Base):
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
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    material: Mapped[Material] = relationship(lazy="joined")
