"""Period reports and spreadsheet export."""

import csv
import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apan.modules.audit.models import AuditLog
from tests.factories.registries import Seed

REPORTS = "/api/v1/reports/attendance"
PERIOD = {"from": "2026-11-01", "to": "2026-11-30"}
# Mon..Fri of the week of 2026-11-16, plus Monday 23.
LESSON_DAYS = ["2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-23"]
TRIP = "Viagem para competição"


@dataclass
class World:
    year: dict[str, Any]
    class_a: dict[str, Any]
    class_b: dict[str, Any]
    teacher_a: dict[str, str]
    students: dict[str, dict[str, Any]]


async def _take(
    api: AsyncClient,
    seed: Seed,
    school_class: dict[str, Any],
    day: str,
    absent: set[str],
    students: dict[str, dict[str, Any]],
    notes: str | None = None,
    excused: set[str] | frozenset[str] = frozenset(),
) -> None:
    members = [s for s in students.values() if s["currentClassId"] == school_class["id"]]

    def mark(student: dict[str, Any]) -> dict[str, Any]:
        if student["fullName"] in excused:
            return {"studentId": student["id"], "status": "excused", "justification": TRIP}
        status = "absent" if student["fullName"] in absent else "present"
        return {"studentId": student["id"], "status": status}

    response = await api.put(
        "/api/v1/roll-calls",
        json={
            "classId": school_class["id"],
            "lessonDate": day,
            "notes": notes,
            "attendances": [mark(s) for s in members],
        },
        headers=seed.headers,
    )
    assert response.status_code == 200, response.text


async def _world(api: AsyncClient, seed: Seed) -> World:
    year = await seed.year()
    class_a = await seed.school_class(year["id"], name="Goalball A", modality="Goalball")
    class_b = await seed.school_class(year["id"], name="Corrida B", modality="Corrida")
    _, teacher_a = await seed.teacher_in_class(class_a["id"])
    await seed.teacher_in_class(class_b["id"])
    students = {}
    # Goalball A is a mixed class (Ana paralympic, Bia olympic); Corrida B has only Caio (olympic).
    for name, school_class, division in [
        ("Ana", class_a, "paralympic"),
        ("=1+1 Bia", class_a, "olympic"),
        ("Caio", class_b, "olympic"),
    ]:
        students[name] = await seed.student(
            school_class["id"], full_name=name, division=division, enrolled_on="2026-03-02"
        )

    # Ana: always present (5/5). Bia: absent 2 of 5 (60%).
    # Caio: absent 1 of 4 counted lessons (75%); the excused 5th lesson does not count.
    for index, day in enumerate(LESSON_DAYS):
        absent_a = {"=1+1 Bia"} if index in (1, 3) else set()
        await _take(api, seed, class_a, day, absent_a, students, notes=f"Aula {index + 1}")
    for index, day in enumerate(LESSON_DAYS):
        await _take(
            api,
            seed,
            class_b,
            day,
            {"Caio"} if index == 0 else set(),
            students,
            excused={"Caio"} if index == 4 else set(),
        )
    return World(year, class_a, class_b, teacher_a, students)


async def test_report_by_student(api: AsyncClient, seed: Seed) -> None:
    await _world(api, seed)

    response = await api.get(f"{REPORTS}/students", params=PERIOD, headers=seed.headers)

    rows = {r["fullName"]: r for r in response.json()["items"]}
    assert [r["fullName"] for r in response.json()["items"]] == ["Caio", "=1+1 Bia", "Ana"]
    assert (rows["Ana"]["present"], rows["Ana"]["absent"], rows["Ana"]["attendanceRate"]) == (
        5,
        0,
        100.0,
    )
    assert rows["Ana"]["division"] == "paralympic"
    assert (rows["=1+1 Bia"]["attendanceRate"], rows["=1+1 Bia"]["atRisk"]) == (60.0, True)
    assert rows["=1+1 Bia"]["division"] == "olympic"
    assert (rows["Caio"]["attendanceRate"], rows["Caio"]["atRisk"]) == (75.0, False)
    assert rows["Caio"]["division"] == "olympic"
    caio = rows["Caio"]
    assert (caio["present"], caio["absent"], caio["excused"], caio["total"]) == (3, 1, 1, 4)
    assert rows["Caio"]["className"] == "Corrida B"


async def test_period_filter(api: AsyncClient, seed: Seed) -> None:
    await _world(api, seed)

    response = await api.get(
        f"{REPORTS}/students",
        params={"from": "2026-11-19", "to": "2026-11-23"},
        headers=seed.headers,
    )

    rows = {
        r["fullName"]: (r["present"], r["absent"], r["excused"]) for r in response.json()["items"]
    }
    assert rows == {"Ana": (2, 0, 0), "=1+1 Bia": (1, 1, 0), "Caio": (1, 0, 1)}


async def test_summary_and_by_class(api: AsyncClient, seed: Seed) -> None:
    world = await _world(api, seed)
    await api.post(
        f"/api/v1/school-years/{world.year['id']}/calendar-days",
        json={"day": "2026-11-20", "kind": "holiday"},
        headers=seed.headers,
    )

    summary = (await api.get(f"{REPORTS}/summary", params=PERIOD, headers=seed.headers)).json()
    by_class = (await api.get(f"{REPORTS}/by-class", params=PERIOD, headers=seed.headers)).json()

    # November 2026 has 21 weekdays; the 20th is a holiday.
    assert summary["schoolDays"] == 20
    assert (summary["lessons"], summary["students"]) == (10, 3)
    assert (summary["present"], summary["absent"], summary["excused"]) == (11, 3, 1)
    assert summary["attendanceRate"] == round(11 / 14 * 100, 1)
    assert summary["atRiskStudents"] == 1
    assert summary["minAttendanceRate"] == 75.0
    assert [
        (c["className"], c["lessons"], c["students"], c["atRiskStudents"])
        for c in by_class["items"]
    ] == [
        ("Corrida B", 5, 1, 0),
        ("Goalball A", 5, 2, 1),
    ]
    assert [c["excused"] for c in by_class["items"]] == [1, 0]


async def test_low_attendance(api: AsyncClient, seed: Seed) -> None:
    await _world(api, seed)

    response = await api.get(f"{REPORTS}/low-attendance", params=PERIOD, headers=seed.headers)

    assert [r["fullName"] for r in response.json()["items"]] == ["=1+1 Bia"]


async def test_teacher_report_is_scoped(api: AsyncClient, seed: Seed) -> None:
    world = await _world(api, seed)

    own = await api.get(f"{REPORTS}/students", params=PERIOD, headers=world.teacher_a)
    other = await api.get(
        f"{REPORTS}/students",
        params={**PERIOD, "classId": world.class_b["id"]},
        headers=world.teacher_a,
    )

    assert {r["className"] for r in own.json()["items"]} == {"Goalball A"}
    assert other.status_code == 404


async def test_invalid_period(api: AsyncClient, seed: Seed) -> None:
    inverted = await api.get(
        f"{REPORTS}/summary",
        params={"from": "2026-11-30", "to": "2026-11-01"},
        headers=seed.headers,
    )
    too_long = await api.get(
        f"{REPORTS}/summary",
        params={"from": "2025-01-01", "to": "2026-11-30"},
        headers=seed.headers,
    )
    missing = await api.get(f"{REPORTS}/summary", headers=seed.headers)

    assert inverted.json()["code"] == "invalid_date_range"
    assert too_long.json()["code"] == "date_range_too_long"
    assert inverted.status_code == too_long.status_code == missing.status_code == 422


async def test_csv_export(api: AsyncClient, db_session: AsyncSession, seed: Seed) -> None:
    await _world(api, seed)

    response = await api.get(
        f"{REPORTS}/export", params={**PERIOD, "format": "csv"}, headers=seed.headers
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == (
        'attachment; filename="frequencia_2026-11-01_2026-11-30.csv"'
    )
    assert response.content.startswith("﻿".encode())
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
    assert rows[0] == [
        "Matrícula",
        "Aluno",
        "Divisão",
        "Turma",
        "Presenças",
        "Faltas",
        "Faltas justificadas",
        "Aulas computadas",
        "Frequência (%)",
        "Situação",
    ]
    by_name = {r[1]: r for r in rows[1:]}
    # Formula injection is neutralized; decimals use a comma.
    assert "'=1+1 Bia" in by_name
    assert by_name["'=1+1 Bia"][2] == "Olímpica"
    assert by_name["'=1+1 Bia"][8:] == ["60,0", "Abaixo de 75%"]
    assert by_name["Ana"][2:9] == ["Paralímpica", "Goalball A", "5", "0", "0", "5", "100,0"]
    assert by_name["Caio"][2:9] == ["Olímpica", "Corrida B", "3", "1", "1", "4", "75,0"]

    exported = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "reports.exported")
    )
    assert exported is not None
    assert exported.details["format"] == "csv"
    assert exported.details["division"] is None


def _xlsx_sheets(content: bytes) -> dict[str, list[list[str]]]:
    """Reads every worksheet of an xlsxwriter workbook into rows of display values."""
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))  # noqa: S314
            shared = ["".join(t.text or "" for t in si.findall(".//x:t", ns)) for si in root]
        wb = ET.fromstring(zf.read("xl/workbook.xml"))  # noqa: S314
        sheets: dict[str, list[list[str]]] = {}
        for index, sheet_el in enumerate(wb.findall(".//x:sheets/x:sheet", ns), start=1):
            name = sheet_el.attrib["name"]
            sheet_root = ET.fromstring(zf.read(f"xl/worksheets/sheet{index}.xml"))  # noqa: S314
            rows: list[list[str]] = []
            for row_el in sheet_root.findall(".//x:sheetData/x:row", ns):
                values: list[str] = []
                for cell in row_el.findall("x:c", ns):
                    val = cell.find("x:v", ns)
                    if val is None or val.text is None:
                        values.append("")
                    elif cell.attrib.get("t") == "s":
                        values.append(shared[int(val.text)])
                    else:
                        values.append(val.text)
                rows.append(values)
            sheets[name] = rows
    return sheets


async def test_xlsx_export(api: AsyncClient, seed: Seed) -> None:
    await _world(api, seed)

    response = await api.get(f"{REPORTS}/export", params=PERIOD, headers=seed.headers)

    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    sheets = _xlsx_sheets(response.content)
    assert list(sheets) == ["Resumo", "Por aluno", "Por turma", "Aulas", "Registros"]
    assert sheets["Por aluno"][0][:4] == ["Matrícula", "Aluno", "Divisão", "Turma"]
    assert sheets["Registros"][0] == [
        "Data",
        "Turma",
        "Matrícula",
        "Aluno",
        "Divisão",
        "Situação",
        "Justificativa",
    ]
    by_student = {row[1]: row for row in sheets["Por aluno"][1:]}
    assert by_student["Ana"][2] == "Paralímpica"
    assert by_student["=1+1 Bia"][2] == "Olímpica"  # stored as text, never as a formula
    assert by_student["Caio"][2] == "Olímpica"
    assert any("Aula 1" in row for row in sheets["Aulas"][1:])
    assert any(TRIP in row and "Falta justificada" in row for row in sheets["Registros"][1:])


async def test_reports_filter_mixed_class_by_division(
    api: AsyncClient, db_session: AsyncSession, seed: Seed
) -> None:
    await _world(api, seed)

    para_params = {**PERIOD, "division": "paralympic"}
    olympic_params = {**PERIOD, "division": "olympic"}

    para_summary = (
        await api.get(f"{REPORTS}/summary", params=para_params, headers=seed.headers)
    ).json()
    para_students = (
        await api.get(f"{REPORTS}/students", params=para_params, headers=seed.headers)
    ).json()
    para_by_class = (
        await api.get(f"{REPORTS}/by-class", params=para_params, headers=seed.headers)
    ).json()
    para_low = (
        await api.get(f"{REPORTS}/low-attendance", params=para_params, headers=seed.headers)
    ).json()

    olympic_summary = (
        await api.get(f"{REPORTS}/summary", params=olympic_params, headers=seed.headers)
    ).json()
    olympic_by_class = (
        await api.get(f"{REPORTS}/by-class", params=olympic_params, headers=seed.headers)
    ).json()
    olympic_low = (
        await api.get(f"{REPORTS}/low-attendance", params=olympic_params, headers=seed.headers)
    ).json()

    # Paralympic slice: only Ana from the mixed Goalball A class.
    assert (para_summary["lessons"], para_summary["students"]) == (5, 1)
    assert (para_summary["present"], para_summary["absent"], para_summary["excused"]) == (5, 0, 0)
    assert (para_summary["attendanceRate"], para_summary["atRiskStudents"]) == (100.0, 0)
    assert [(r["fullName"], r["division"]) for r in para_students["items"]] == [
        ("Ana", "paralympic")
    ]
    assert [
        (c["className"], c["lessons"], c["students"], c["present"], c["absent"])
        for c in para_by_class["items"]
    ] == [("Goalball A", 5, 1, 5, 0)]
    assert para_low["items"] == []

    # Olympic slice: Bia (Goalball A) and Caio (Corrida B).
    assert (olympic_summary["lessons"], olympic_summary["students"]) == (10, 2)
    assert (olympic_summary["present"], olympic_summary["absent"], olympic_summary["excused"]) == (
        6,
        3,
        1,
    )
    assert [
        (c["className"], c["lessons"], c["students"], c["present"], c["absent"])
        for c in olympic_by_class["items"]
    ] == [("Corrida B", 5, 1, 3, 1), ("Goalball A", 5, 1, 3, 2)]
    assert [r["fullName"] for r in olympic_low["items"]] == ["=1+1 Bia"]

    # Export filtered by paralympic: every sheet stays consistent with Ana's marks only.
    xlsx_resp = await api.get(f"{REPORTS}/export", params=para_params, headers=seed.headers)
    assert xlsx_resp.status_code == 200
    sheets = _xlsx_sheets(xlsx_resp.content)
    summary_map = {row[0]: row[1] for row in sheets["Resumo"]}
    assert summary_map["Divisão"] == "Paralímpica"
    assert summary_map["Alunos"] == "1"
    assert summary_map["Presenças"] == "5"
    assert summary_map["Faltas"] == "0"
    assert [row[1] for row in sheets["Por aluno"][1:]] == ["Ana"]
    assert [(row[0], row[2], row[3], row[4]) for row in sheets["Por turma"][1:]] == [
        ("Goalball A", "1", "5", "0")
    ]
    # Mixed-class lessons count only the paralympic student (1 present, 0 absent each day).
    assert len(sheets["Aulas"]) == 6
    assert all(row[4:7] == ["1", "0", "0"] for row in sheets["Aulas"][1:])
    assert len(sheets["Registros"]) == 6
    assert all(row[3:5] == ["Ana", "Paralímpica"] for row in sheets["Registros"][1:])

    exported = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "reports.exported")
    )
    assert exported is not None
    assert exported.details["division"] == "paralympic"
