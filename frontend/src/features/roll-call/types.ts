import type { AttendanceStatus } from '@/shared/api/types'

export type SheetParams = { classId: string; date: string }

export type Marks = Record<string, AttendanceStatus | null>

export type Justifications = Record<string, string>
