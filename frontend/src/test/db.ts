import type {
  AttendanceStatus,
  Division,
  Me,
  RollCallUpsertInput,
  SchoolClass,
  SchoolClassCreateInput,
  SchoolYear,
  SheetStudent,
  Student,
} from '@/shared/api/types'

export const TODAY = new Date().toISOString().slice(0, 10)

export const admin: Me = {
  id: 'user-admin',
  email: 'diretoria@example.com',
  fullName: 'Diretoria APAN',
  role: 'admin',
  mustChangePassword: false,
  permissions: ['users:manage'],
}

export const teacher: Me = {
  id: 'user-teacher',
  email: 'professora@example.com',
  fullName: 'Ana Professora',
  role: 'teacher',
  mustChangePassword: false,
  permissions: ['roll_calls:write_own'],
}

const year: SchoolYear = {
  id: 'year-2026',
  name: '2026',
  startsOn: '2000-01-01',
  endsOn: '2099-12-31',
  isCurrent: true,
}

const schoolClass: SchoolClass = {
  id: 'class-5a',
  schoolYearId: year.id,
  name: 'Goalball A',
  modality: 'Goalball',
  teacherId: teacher.id,
  teacherName: teacher.fullName,
  shift: 'morning',
  room: 'Quadra 1',
  capacity: 30,
  isActive: true,
  studentCount: 3,
}

function student(
  id: string,
  fullName: string,
  enrollmentNumber: string,
  division: Division = 'paralympic',
): Student {
  return {
    id,
    fullName,
    enrollmentNumber,
    birthDate: '2016-03-14',
    division,
    archivedAt: null,
    currentClassId: schoolClass.id,
    currentEnrollmentId: `enrollment-${id}`,
  }
}

type Db = {
  users: Record<string, Me>
  years: SchoolYear[]
  classes: SchoolClass[]
  students: Student[]
  marks: Record<string, AttendanceStatus>
  justifications: Record<string, string>
  notes: string | null
  rollCallId: string | null
  savedRollCalls: RollCallUpsertInput[]
  createdStudents: unknown[]
  savedClasses: SchoolClassCreateInput[]
  sheetEditable: boolean
}

function initialDb(): Db {
  return {
    users: { [admin.email]: admin, [teacher.email]: teacher },
    years: [year],
    classes: [schoolClass],
    students: [
      student('student-bruno', 'Bruno Martins', '202600002', 'olympic'),
      student('student-alice', 'Alice Souza', '202600001', 'paralympic'),
      student('student-carla', 'Carla Ferreira', '202600003', 'paralympic'),
    ],
    marks: {},
    justifications: {},
    notes: null,
    rollCallId: null,
    savedRollCalls: [],
    createdStudents: [],
    savedClasses: [],
    sheetEditable: true,
  }
}

export let db: Db = initialDb()

export function resetDb() {
  db = initialDb()
}

export function sheetStudents(): SheetStudent[] {
  return [...db.students]
    .sort((a, b) => a.fullName.localeCompare(b.fullName))
    .map((s) => ({
      studentId: s.id,
      fullName: s.fullName,
      enrollmentNumber: s.enrollmentNumber,
      status: db.marks[s.id] ?? null,
      justification: db.justifications[s.id] ?? null,
    }))
}
