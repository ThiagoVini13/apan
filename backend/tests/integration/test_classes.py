from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from apan.core.context import Role
from tests.factories.registries import Seed
from tests.factories.users import create_user

CLASSES = "/api/v1/classes"


async def test_admin_creates_class_with_modality_division_and_teacher(
    api: AsyncClient, db_session: AsyncSession, seed: Seed
) -> None:
    year = await seed.year()
    teacher = await create_user(db_session, role=Role.TEACHER, full_name="Prof. Ana")

    created = await seed.school_class(
        year["id"],
        name="Goalball Paralímpico",
        modality=" Goalball ",
        division="paralympic",
        teacher_id=teacher.id,
    )

    assert created["modality"] == "Goalball"
    assert created["division"] == "paralympic"
    assert created["teacherId"] == str(teacher.id)
    assert created["teacherName"] == "Prof. Ana"
    assert "grade" not in created


async def test_class_teacher_must_be_an_active_teacher(
    api: AsyncClient, db_session: AsyncSession, seed: Seed
) -> None:
    year = await seed.year()
    inactive = await create_user(db_session, role=Role.TEACHER, active=False)

    for teacher_id in (seed.admin.id, inactive.id):
        response = await api.post(
            CLASSES,
            json={
                "schoolYearId": year["id"],
                "name": "Corrida",
                "modality": "Corrida",
                "division": "olympic",
                "teacherId": str(teacher_id),
                "shift": "morning",
            },
            headers=seed.headers,
        )

        assert response.status_code == 422
        assert response.json()["fieldErrors"] == [
            {"field": "teacherId", "code": "teacher_not_found"}
        ]


async def test_division_must_be_olympic_or_paralympic(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()

    response = await api.post(
        CLASSES,
        json={
            "schoolYearId": year["id"],
            "name": "Judô",
            "modality": "Judô",
            "division": "regional",
            "shift": "morning",
        },
        headers=seed.headers,
    )

    assert response.status_code == 422


async def test_admin_changes_and_removes_the_teacher(
    api: AsyncClient, db_session: AsyncSession, seed: Seed
) -> None:
    year = await seed.year()
    first = await create_user(db_session, role=Role.TEACHER)
    second = await create_user(db_session, role=Role.TEACHER, full_name="Prof. Bia")
    school_class = await seed.school_class(year["id"], teacher_id=first.id)

    changed = await seed.assign_teacher(school_class["id"], second.id)
    renamed = await api.patch(
        f"{CLASSES}/{school_class['id']}",
        json={"modality": "Atletismo", "division": "olympic"},
        headers=seed.headers,
    )
    removed = await seed.assign_teacher(school_class["id"], None)

    assert (changed["teacherId"], changed["teacherName"]) == (str(second.id), "Prof. Bia")
    assert renamed.json()["teacherId"] == str(second.id)
    assert (renamed.json()["modality"], renamed.json()["division"]) == ("Atletismo", "olympic")
    assert (removed["teacherId"], removed["teacherName"]) == (None, None)


async def test_classes_filter_by_division_teacher_and_modality(
    api: AsyncClient, db_session: AsyncSession, seed: Seed
) -> None:
    year = await seed.year()
    teacher = await create_user(db_session, role=Role.TEACHER)
    await seed.school_class(year["id"], name="A", modality="Goalball", teacher_id=teacher.id)
    await seed.school_class(year["id"], name="B", modality="Corrida", division="olympic")

    paralympic = await api.get(CLASSES, params={"division": "paralympic"}, headers=seed.headers)
    by_teacher = await api.get(CLASSES, params={"teacherId": str(teacher.id)}, headers=seed.headers)
    by_modality = await api.get(CLASSES, params={"q": "corr"}, headers=seed.headers)

    assert [c["name"] for c in paralympic.json()["items"]] == ["A"]
    assert [c["name"] for c in by_teacher.json()["items"]] == ["A"]
    assert [c["name"] for c in by_modality.json()["items"]] == ["B"]


async def test_class_names_are_unique_per_year_and_shift(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    await seed.school_class(year["id"], name="Goalball A", shift="morning")
    afternoon = await seed.school_class(year["id"], name="Goalball A", shift="afternoon")

    duplicate = await api.post(
        CLASSES,
        json={
            "schoolYearId": year["id"],
            "name": "goalball a",
            "modality": "Goalball",
            "division": "paralympic",
            "shift": "morning",
        },
        headers=seed.headers,
    )

    assert afternoon["shift"] == "afternoon"
    assert duplicate.status_code == 409


async def test_class_requires_existing_year(api: AsyncClient, seed: Seed) -> None:
    response = await api.post(
        CLASSES,
        json={
            "schoolYearId": "00000000-0000-7000-8000-000000000000",
            "name": "X",
            "modality": "Goalball",
            "division": "paralympic",
            "shift": "morning",
        },
        headers=seed.headers,
    )

    assert response.status_code == 422
    assert response.json()["fieldErrors"] == [
        {"field": "schoolYearId", "code": "school_year_not_found"}
    ]


async def test_teacher_sees_only_own_classes(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    mine = await seed.school_class(year["id"], name="Minha")
    other = await seed.school_class(year["id"], name="Outra")
    _, teacher = await seed.teacher_in_class(mine["id"])

    listed = await api.get(CLASSES, headers=teacher)
    foreign = await api.get(f"{CLASSES}/{other['id']}", headers=teacher)
    foreign_students = await api.get(f"{CLASSES}/{other['id']}/students", headers=teacher)

    assert [c["name"] for c in listed.json()["items"]] == ["Minha"]
    assert foreign.status_code == 404
    assert foreign_students.status_code == 404


async def test_teacher_loses_access_when_replaced(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    school_class = await seed.school_class(year["id"])
    _, teacher = await seed.teacher_in_class(school_class["id"])

    await seed.assign_teacher(school_class["id"], None)

    assert (await api.get(f"{CLASSES}/{school_class['id']}", headers=teacher)).status_code == 404


async def test_capacity_cannot_drop_below_enrollments(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    school_class = await seed.school_class(year["id"], capacity=5)
    await seed.student(school_class["id"])
    await seed.student(school_class["id"])

    shrink = await api.patch(
        f"{CLASSES}/{school_class['id']}", json={"capacity": 1}, headers=seed.headers
    )
    read = await api.get(f"{CLASSES}/{school_class['id']}", headers=seed.headers)

    assert shrink.status_code == 409
    assert read.json()["studentCount"] == 2
