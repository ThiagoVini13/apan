import type { Division } from '@/shared/api/types'

export type ReportParams = {
  from: string
  to: string
  classId?: string
  division?: Division
}
