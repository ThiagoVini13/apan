"""move division from classes to students

The Olympic or Paralympic division belongs to the athlete, not to the training group:
a class may now mix both divisions.

Data kept on upgrade: each student takes the division of the class of its active
enrollment or, failing that, of its most recent enrollment. Students never enrolled
default to ``olympic``.

On downgrade each class takes the division of the student holding its earliest active
enrollment (``olympic`` when it has none): mixed classes cannot be represented anymore.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-09 12:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DIVISION_CHECK = "division IN ('olympic', 'paralympic')"


def upgrade() -> None:
    op.add_column(
        "students",
        sa.Column("division", sa.String(length=20), nullable=False, server_default="olympic"),
    )
    op.execute(
        """
        UPDATE students AS s
        SET division = picked.division
        FROM (
            SELECT DISTINCT ON (e.student_id) e.student_id, c.division
            FROM enrollments AS e
            JOIN school_classes AS c ON c.id = e.class_id
            ORDER BY e.student_id, (e.status = 'active') DESC, e.starts_on DESC,
                     e.created_at DESC, e.id DESC
        ) AS picked
        WHERE picked.student_id = s.id
        """
    )
    op.alter_column("students", "division", server_default=None)
    op.create_check_constraint(op.f("ck_students_division_valid"), "students", DIVISION_CHECK)
    op.create_index("ix_students_division", "students", ["division"], unique=False)

    op.drop_constraint(op.f("ck_school_classes_division_valid"), "school_classes", type_="check")
    op.drop_column("school_classes", "division")


def downgrade() -> None:
    op.add_column(
        "school_classes",
        sa.Column("division", sa.String(length=20), nullable=False, server_default="olympic"),
    )
    op.execute(
        """
        UPDATE school_classes AS c
        SET division = picked.division
        FROM (
            SELECT DISTINCT ON (e.class_id) e.class_id, s.division
            FROM enrollments AS e
            JOIN students AS s ON s.id = e.student_id
            WHERE e.status = 'active'
            ORDER BY e.class_id, e.starts_on, e.created_at, e.id
        ) AS picked
        WHERE picked.class_id = c.id
        """
    )
    op.alter_column("school_classes", "division", server_default=None)
    op.create_check_constraint(
        op.f("ck_school_classes_division_valid"), "school_classes", DIVISION_CHECK
    )

    op.drop_index("ix_students_division", table_name="students")
    op.drop_constraint(op.f("ck_students_division_valid"), "students", type_="check")
    op.drop_column("students", "division")
