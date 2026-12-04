import type { AttendanceInput, AttendanceStatus, RollCallSheet } from '@/shared/api/types'
import type { Justifications, Marks } from '../types'

export type Draft = {
  marks: Marks
  justifications: Justifications
  notes: string
  isDirty: boolean
}

export type DraftAction =
  | { type: 'mark'; studentId: string; status: AttendanceStatus }
  | { type: 'justify'; studentId: string; value: string }
  | { type: 'markAllPresent' }
  | { type: 'notes'; value: string }

export function initialDraft(sheet: RollCallSheet): Draft {
  return {
    marks: Object.fromEntries(sheet.students.map((s) => [s.studentId, s.status ?? null])),
    justifications: Object.fromEntries(
      sheet.students.map((s) => [s.studentId, s.justification ?? '']),
    ),
    notes: sheet.notes ?? '',
    isDirty: false,
  }
}

export function draftReducer(state: Draft, action: DraftAction): Draft {
  switch (action.type) {
    case 'mark':
      return {
        ...state,
        isDirty: true,
        marks: { ...state.marks, [action.studentId]: action.status },
      }
    case 'justify':
      return {
        ...state,
        isDirty: true,
        justifications: { ...state.justifications, [action.studentId]: action.value },
      }
    case 'markAllPresent':
      return {
        ...state,
        isDirty: true,
        marks: Object.fromEntries(
          Object.entries(state.marks).map(([id, status]) => [
            id,
            status === 'excused' ? status : 'present',
          ]),
        ),
      }
    case 'notes':
      return { ...state, isDirty: true, notes: action.value }
  }
}

export function countMarks(marks: Marks) {
  const values = Object.values(marks)
  return {
    present: values.filter((status) => status === 'present').length,
    absent: values.filter((status) => status === 'absent').length,
    excused: values.filter((status) => status === 'excused').length,
    pending: values.filter((status) => status === null).length,
  }
}

export function firstPending(order: string[], marks: Marks): string | undefined {
  return order.find((id) => marks[id] === null)
}

export function firstUnjustified(order: string[], draft: Draft): string | undefined {
  return order.find((id) => draft.marks[id] === 'excused' && !draft.justifications[id]?.trim())
}

export function toAttendances(order: string[], draft: Draft): AttendanceInput[] {
  return order.map((studentId) => {
    const status = draft.marks[studentId] ?? 'present'
    return status === 'excused'
      ? { studentId, status, justification: draft.justifications[studentId]?.trim() ?? '' }
      : { studentId, status }
  })
}
