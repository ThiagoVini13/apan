from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from apan.core.schemas import ApiInput, ApiModel

ClassName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Modality = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Room = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]
Capacity = Annotated[int, Field(ge=1, le=500)]


class Shift(StrEnum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"


class Division(StrEnum):
    OLYMPIC = "olympic"
    PARALYMPIC = "paralympic"


class SchoolClassRead(ApiModel):
    id: UUID
    school_year_id: UUID
    name: str
    modality: str
    division: Division
    teacher_id: UUID | None
    teacher_name: str | None
    shift: Shift
    room: str | None
    capacity: int | None
    is_active: bool
    student_count: int = 0


class SchoolClassCreate(ApiInput):
    school_year_id: UUID
    name: ClassName
    modality: Modality
    division: Division
    teacher_id: UUID | None = None
    shift: Shift
    room: Room | None = None
    capacity: Capacity | None = None


class SchoolClassUpdate(ApiInput):
    """``teacherId: null`` removes the teacher; leaving it out keeps the current one."""

    name: ClassName | None = None
    modality: Modality | None = None
    division: Division | None = None
    teacher_id: UUID | None = None
    shift: Shift | None = None
    room: Room | None = None
    capacity: Capacity | None = None


class ClassFilters(ApiModel):
    school_year_id: UUID | None = None
    shift: Shift | None = None
    division: Division | None = None
    teacher_id: UUID | None = None
    is_active: bool | None = None
    q: str | None = None


class ClassInfo(ApiModel):
    """What other modules need to know about a class."""

    id: UUID
    school_year_id: UUID
    name: str
    modality: str
    division: Division
    teacher_id: UUID | None
    is_active: bool
    capacity: int | None
