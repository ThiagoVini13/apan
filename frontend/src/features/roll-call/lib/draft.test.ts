import { describe, expect, it } from 'vitest'
import type { RollCallSheet } from '@/shared/api/types'
import {
  countMarks,
  draftReducer,
  firstPending,
  firstUnjustified,
  initialDraft,
  toAttendances,
} from './draft'

const ORDER = ['a', 'b', 'c']

const sheet: RollCallSheet = {
  classId: 'c',
  lessonDate: '2026-11-24',
  rollCallId: null,
  notes: null,
  isSchoolDay: true,
  editable: true,
  students: [
    {
      studentId: 'a',
      fullName: 'A',
      enrollmentNumber: '1',
      status: 'present',
      justification: null,
    },
    { studentId: 'b', fullName: 'B', enrollmentNumber: '2', status: null, justification: null },
    { studentId: 'c', fullName: 'C', enrollmentNumber: '3', status: null, justification: null },
  ],
}

describe('roll call draft', () => {
  it('starts from the saved marks and is not dirty', () => {
    const draft = initialDraft(sheet)

    expect(draft.isDirty).toBe(false)
    expect(countMarks(draft.marks)).toEqual({ present: 1, absent: 0, excused: 0, pending: 2 })
    expect(firstPending(ORDER, draft.marks)).toBe('b')
  })

  it('marks students, marks everyone present and keeps notes', () => {
    let draft = draftReducer(initialDraft(sheet), {
      type: 'mark',
      studentId: 'b',
      status: 'absent',
    })
    draft = draftReducer(draft, { type: 'notes', value: 'Fundamentos' })

    expect(draft.isDirty).toBe(true)
    expect(countMarks(draft.marks)).toEqual({ present: 1, absent: 1, excused: 0, pending: 1 })

    draft = draftReducer(draft, { type: 'markAllPresent' })
    expect(countMarks(draft.marks)).toEqual({ present: 3, absent: 0, excused: 0, pending: 0 })
    expect(draft.notes).toBe('Fundamentos')
  })

  it('keeps excused absences when marking everyone present', () => {
    let draft = draftReducer(initialDraft(sheet), {
      type: 'mark',
      studentId: 'c',
      status: 'excused',
    })
    draft = draftReducer(draft, { type: 'markAllPresent' })

    expect(countMarks(draft.marks)).toEqual({ present: 2, absent: 0, excused: 1, pending: 0 })
  })

  it('requires a justification for excused absences and sends it trimmed', () => {
    let draft = draftReducer(initialDraft(sheet), { type: 'markAllPresent' })
    draft = draftReducer(draft, { type: 'mark', studentId: 'b', status: 'excused' })

    expect(firstUnjustified(ORDER, draft)).toBe('b')

    draft = draftReducer(draft, { type: 'justify', studentId: 'b', value: '  Competição  ' })
    draft = draftReducer(draft, { type: 'justify', studentId: 'c', value: 'ignorado' })

    expect(firstUnjustified(ORDER, draft)).toBeUndefined()
    expect(toAttendances(ORDER, draft)).toEqual([
      { studentId: 'a', status: 'present' },
      { studentId: 'b', status: 'excused', justification: 'Competição' },
      { studentId: 'c', status: 'present' },
    ])
  })
})
