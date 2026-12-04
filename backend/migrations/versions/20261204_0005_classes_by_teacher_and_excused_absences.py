"""classes by teacher, modality and division; excused absences; drop subjects

Subjects are gone: a class now has one teacher, a modality and an Olympic or
Paralympic division, and there is a single roll call per class and date.

Data kept on upgrade:
- ``grade`` becomes ``modality`` (the admin renames it afterwards);
- the teacher is the earliest subject assignment of the class;
- when a class had more than one roll call on the same date (one per subject),
  only the most recently updated one is kept.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-04 12:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LEGACY_SUBJECT_CODE = "LEGACY"


def upgrade() -> None:
    op.alter_column(
        "school_classes",
        "grade",
        new_column_name="modality",
        type_=sa.String(length=60),
        existing_type=sa.String(length=20),
        existing_nullable=False,
    )
    op.add_column(
        "school_classes",
        sa.Column("division", sa.String(length=20), nullable=False, server_default="olympic"),
    )
    op.alter_column("school_classes", "division", server_default=None)
    op.create_check_constraint(
        op.f("ck_school_classes_division_valid"),
        "school_classes",
        "division IN ('olympic', 'paralympic')",
    )
    op.add_column("school_classes", sa.Column("teacher_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_school_classes_teacher_id_users"),
        "school_classes",
        "users",
        ["teacher_id"],
        ["id"],
    )
    op.create_index("ix_school_classes_teacher_id", "school_classes", ["teacher_id"], unique=False)
    op.execute(
        """
        UPDATE school_classes AS c
        SET teacher_id = (
            SELECT a.teacher_id FROM class_subject_teachers AS a
            WHERE a.class_id = c.id
            ORDER BY a.created_at, a.id
            LIMIT 1
        )
        """
    )

    op.execute(
        """
        DELETE FROM roll_calls AS r
        USING roll_calls AS newer
        WHERE newer.class_id = r.class_id
          AND newer.lesson_date = r.lesson_date
          AND (newer.updated_at, newer.id) > (r.updated_at, r.id)
        """
    )
    op.drop_constraint(
        op.f("uq_roll_calls_class_id_subject_id_lesson_date"), "roll_calls", type_="unique"
    )
    op.drop_index("ix_roll_calls_subject_id", table_name="roll_calls")
    op.drop_constraint(op.f("fk_roll_calls_subject_id_subjects"), "roll_calls", type_="foreignkey")
    op.drop_column("roll_calls", "subject_id")
    op.create_unique_constraint(
        op.f("uq_roll_calls_class_id_lesson_date"), "roll_calls", ["class_id", "lesson_date"]
    )

    op.add_column("attendance_records", sa.Column("justification", sa.Text(), nullable=True))
    op.drop_constraint(
        op.f("ck_attendance_records_status_valid"), "attendance_records", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_attendance_records_status_valid"),
        "attendance_records",
        "status IN ('present', 'absent', 'excused')",
    )
    op.create_check_constraint(
        op.f("ck_attendance_records_justification_matches_status"),
        "attendance_records",
        "(status = 'excused') = (justification IS NOT NULL)",
    )
    op.create_check_constraint(
        op.f("ck_attendance_records_justification_length"),
        "attendance_records",
        "char_length(justification) <= 300",
    )

    op.drop_index("ix_class_subject_teachers_teacher_id", table_name="class_subject_teachers")
    op.drop_index("ix_class_subject_teachers_subject_id", table_name="class_subject_teachers")
    op.drop_table("class_subject_teachers")
    op.drop_table("subjects")


def downgrade() -> None:
    """Restores the subject tables with one legacy subject holding every lesson and teacher.

    Excused absences go back to plain absences and their reasons are lost.
    """
    op.create_table(
        "subjects",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subjects")),
        sa.UniqueConstraint("code", name=op.f("uq_subjects_code")),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO subjects (id, name, code)
            SELECT gen_random_uuid(), 'Legacy', :code
            WHERE EXISTS (SELECT 1 FROM roll_calls)
               OR EXISTS (SELECT 1 FROM school_classes WHERE teacher_id IS NOT NULL)
            """
        ).bindparams(code=LEGACY_SUBJECT_CODE)
    )

    op.create_table(
        "class_subject_teachers",
        sa.Column("class_id", sa.Uuid(), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("teacher_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["class_id"],
            ["school_classes.id"],
            name=op.f("fk_class_subject_teachers_class_id_school_classes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"],
            ["subjects.id"],
            name=op.f("fk_class_subject_teachers_subject_id_subjects"),
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"], ["users.id"], name=op.f("fk_class_subject_teachers_teacher_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_class_subject_teachers")),
        sa.UniqueConstraint(
            "class_id", "subject_id", name=op.f("uq_class_subject_teachers_class_id_subject_id")
        ),
    )
    op.create_index(
        "ix_class_subject_teachers_subject_id",
        "class_subject_teachers",
        ["subject_id"],
        unique=False,
    )
    op.create_index(
        "ix_class_subject_teachers_teacher_id",
        "class_subject_teachers",
        ["teacher_id"],
        unique=False,
    )
    op.execute(
        sa.text(
            """
            INSERT INTO class_subject_teachers (id, class_id, subject_id, teacher_id)
            SELECT gen_random_uuid(), c.id, s.id, c.teacher_id
            FROM school_classes AS c CROSS JOIN subjects AS s
            WHERE c.teacher_id IS NOT NULL AND s.code = :code
            """
        ).bindparams(code=LEGACY_SUBJECT_CODE)
    )

    op.drop_constraint(
        op.f("ck_attendance_records_justification_length"), "attendance_records", type_="check"
    )
    op.drop_constraint(
        op.f("ck_attendance_records_justification_matches_status"),
        "attendance_records",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_attendance_records_status_valid"), "attendance_records", type_="check"
    )
    op.execute("UPDATE attendance_records SET status = 'absent' WHERE status = 'excused'")
    op.create_check_constraint(
        op.f("ck_attendance_records_status_valid"),
        "attendance_records",
        "status IN ('present', 'absent')",
    )
    op.drop_column("attendance_records", "justification")

    op.drop_constraint(op.f("uq_roll_calls_class_id_lesson_date"), "roll_calls", type_="unique")
    op.add_column("roll_calls", sa.Column("subject_id", sa.Uuid(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE roll_calls SET subject_id = (SELECT id FROM subjects WHERE code = :code)"
        ).bindparams(code=LEGACY_SUBJECT_CODE)
    )
    op.alter_column("roll_calls", "subject_id", nullable=False)
    op.create_foreign_key(
        op.f("fk_roll_calls_subject_id_subjects"), "roll_calls", "subjects", ["subject_id"], ["id"]
    )
    op.create_index("ix_roll_calls_subject_id", "roll_calls", ["subject_id"], unique=False)
    op.create_unique_constraint(
        op.f("uq_roll_calls_class_id_subject_id_lesson_date"),
        "roll_calls",
        ["class_id", "subject_id", "lesson_date"],
    )

    op.drop_index("ix_school_classes_teacher_id", table_name="school_classes")
    op.drop_constraint(
        op.f("fk_school_classes_teacher_id_users"), "school_classes", type_="foreignkey"
    )
    op.drop_column("school_classes", "teacher_id")
    op.drop_constraint(op.f("ck_school_classes_division_valid"), "school_classes", type_="check")
    op.drop_column("school_classes", "division")
    op.execute("UPDATE school_classes SET modality = left(modality, 20)")
    op.alter_column(
        "school_classes",
        "modality",
        new_column_name="grade",
        type_=sa.String(length=20),
        existing_type=sa.String(length=60),
        existing_nullable=False,
    )
