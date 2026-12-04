import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from apan.core.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SchoolClass(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A training group: one sport (modality), an Olympic or Paralympic division and its teacher.

    The teacher drives the teacher's access scope.
    """

    __tablename__ = "school_classes"

    school_year_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("school_years.id"))
    name: Mapped[str] = mapped_column(String(50))
    modality: Mapped[str] = mapped_column(String(60))
    division: Mapped[str] = mapped_column(String(20))
    teacher_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    shift: Mapped[str] = mapped_column(String(20))
    room: Mapped[str | None] = mapped_column(String(50))
    capacity: Mapped[int | None]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    __table_args__ = (
        UniqueConstraint("school_year_id", "name", "shift"),
        CheckConstraint("shift IN ('morning', 'afternoon', 'evening')", name="shift_valid"),
        CheckConstraint("division IN ('olympic', 'paralympic')", name="division_valid"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="capacity_positive"),
        Index("ix_school_classes_school_year_id", "school_year_id"),
        Index("ix_school_classes_teacher_id", "teacher_id"),
    )
