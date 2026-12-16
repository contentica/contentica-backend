from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Generic, TypeVar

from fastapi import Path
from pydantic import BaseModel, ConfigDict, EmailStr, Field, PositiveInt, StringConstraints

from .models import ActivityKind, MaterialFormat, MaterialLevel

T = TypeVar("T")
TEXT_PATTERN = r"^[^\x00]*$"
Id = Annotated[int, Path(ge=1, le=2_147_483_647)]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=TEXT_PATTERN)
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=TEXT_PATTERN)]


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: Sequence[T]
    total: int
    limit: int
    offset: int


class Pagination(BaseModel):
    limit: int = Field(default=30, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=2_147_483_647)


class RegisterRequest(BaseModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    username: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=TEXT_PATTERN)
    ]
    password: Annotated[str, StringConstraints(min_length=6, max_length=256)]


class UserOut(Output):
    id: int
    email: str
    username: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DirectionOut(Output):
    id: int
    slug: str
    name: str
    description: str


class MaterialOut(Output):
    id: int
    slug: str
    title: str
    description: str
    url: str
    format: MaterialFormat
    level: MaterialLevel
    tags: list[str]
    direction: DirectionOut


class ProgramOut(Output):
    total_items: int
    level: MaterialLevel
    tags: list[str]
    id: int
    slug: str
    title: str
    description: str
    direction: DirectionOut


class ProgramItemOut(Output):
    position: int
    material: MaterialOut


class ProgramDetail(ProgramOut):
    items: list[ProgramItemOut]


class TrajectoryWrite(BaseModel):
    title: Title
    description: Description = ""


class TrajectoryCreate(TrajectoryWrite):
    material_ids: list[Annotated[int, Field(gt=0, le=2_147_483_647)]] = Field(
        default_factory=list, max_length=500
    )


class TrajectoryOrder(BaseModel):
    material_ids: list[PositiveInt] = Field(max_length=500)


class CompletionUpdate(BaseModel):
    completed: bool


class TrajectoryItemOut(Output):
    position: int
    material: MaterialOut
    completed_at: datetime | None


class TrajectoryOut(Output):
    id: int
    source_program_id: int | None
    title: str
    description: str
    created_at: datetime
    total_items: int
    completed_items: int
    progress_percent: int


class TrajectoryDetail(TrajectoryOut):
    items: list[TrajectoryItemOut]


class CollectionWrite(BaseModel):
    title: Title
    description: Description = ""


class CollectionOut(Output):
    id: int
    title: str
    description: str
    created_at: datetime


class ActivityOut(Output):
    id: int
    kind: ActivityKind
    created_at: datetime
    material_id: int | None
    collection_id: int | None
    trajectory_id: int | None
