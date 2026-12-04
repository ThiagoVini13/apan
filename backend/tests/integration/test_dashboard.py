from httpx import AsyncClient

from tests.factories.registries import Seed

DASHBOARD = "/api/v1/dashboard/today"
TODAY = "2026-11-24"


async def test_dashboard_without_school_year(api: AsyncClient, seed: Seed) -> None:
    response = await api.get(DASHBOARD, headers=seed.headers)

    assert response.status_code == 200
    assert response.json()["schoolYearId"] is None
    assert response.json()["pendingRollCalls"] == []


async def test_teacher_dashboard_shows_own_pending_roll_calls(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    mine = await seed.school_class(year["id"], name="Goalball A", modality="Goalball")
    second = await seed.school_class(year["id"], name="Goalball B", modality="Goalball")
    other = await seed.school_class(year["id"], name="Corrida", division="olympic")
    teacher, headers = await seed.teacher_in_class(mine["id"])
    await seed.assign_teacher(second["id"], teacher.id)
    await seed.teacher_in_class(other["id"])
    ana = await seed.student(mine["id"], full_name="Ana", enrolled_on="2026-03-02")
    await seed.student(second["id"], enrolled_on="2026-03-02")
    await seed.student(other["id"], enrolled_on="2026-03-02")

    before = (await api.get(DASHBOARD, headers=headers)).json()
    await api.put(
        "/api/v1/roll-calls",
        json={
            "classId": mine["id"],
            "lessonDate": TODAY,
            "attendances": [{"studentId": ana["id"], "status": "absent"}],
        },
        headers=headers,
    )
    after = (await api.get(DASHBOARD, headers=headers)).json()
    admin = (await api.get(DASHBOARD, headers=seed.headers)).json()

    assert before["isSchoolDay"] is True
    assert (before["totalClasses"], before["totalStudents"]) == (2, 2)
    assert before["rollCallsExpected"] == 2
    assert [p["className"] for p in before["pendingRollCalls"]] == ["Goalball A", "Goalball B"]
    assert [p["className"] for p in after["pendingRollCalls"]] == ["Goalball B"]
    assert after["pendingRollCalls"][0]["modality"] == "Goalball"
    assert after["pendingRollCalls"][0]["teacherId"] == str(teacher.id)
    assert after["rollCallsDone"] == 1
    assert after["presenceRateToday"] == 0.0
    assert [s["fullName"] for s in after["lowAttendanceStudents"]] == ["Ana"]
    assert (admin["totalClasses"], admin["totalStudents"], admin["rollCallsExpected"]) == (3, 3, 3)


async def test_class_without_teacher_is_pending_for_admin(api: AsyncClient, seed: Seed) -> None:
    year = await seed.year()
    await seed.school_class(year["id"], name="Natação", modality="Natação")

    dashboard = (await api.get(DASHBOARD, headers=seed.headers)).json()

    assert dashboard["pendingRollCalls"] == [
        {
            "classId": dashboard["pendingRollCalls"][0]["classId"],
            "className": "Natação",
            "modality": "Natação",
            "teacherId": None,
            "teacherName": None,
        }
    ]
