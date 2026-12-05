import { useQuery } from '@tanstack/react-query'
import { http } from '@/shared/lib/http'
import { queryRoots } from './query-roots'
import type { Division, Page, SchoolClass, SchoolYear } from './types'

const REFERENCE_STALE_TIME = 10 * 60 * 1000
const ALL = { pageSize: 100 }

export const referenceKeys = {
  all: queryRoots.reference,
  classes: (filters: ClassFilters = {}) => [...referenceKeys.all, 'classes', filters] as const,
  schoolYears: () => [...referenceKeys.all, 'school-years'] as const,
}

export type ClassFilters = { schoolYearId?: string; isActive?: boolean; division?: Division }

export function useClassOptions(filters: ClassFilters = { isActive: true }) {
  return useQuery({
    queryKey: referenceKeys.classes(filters),
    queryFn: () => http.get<Page<SchoolClass>>('classes', { ...ALL, ...filters }),
    staleTime: REFERENCE_STALE_TIME,
    select: (page) => page.items,
  })
}

export function useSchoolYears() {
  return useQuery({
    queryKey: referenceKeys.schoolYears(),
    queryFn: () => http.get<Page<SchoolYear>>('school-years', ALL),
    staleTime: REFERENCE_STALE_TIME,
    select: (page) => page.items,
  })
}

export function useCurrentSchoolYear() {
  const query = useSchoolYears()
  return { ...query, data: query.data?.find((year) => year.isCurrent) ?? null }
}
