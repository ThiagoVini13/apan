import type { Division } from '@/shared/api/types'

export type StudentsFilters = {
  q?: string
  classId?: string
  division?: Division
  includeArchived?: boolean
  page?: number
}
