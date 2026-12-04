import { useId } from 'react'
import type { AttendanceStatus, SheetStudent } from '@/shared/api/types'
import { cn } from '@/shared/lib/cn'
import { MAX_JUSTIFICATION_LENGTH } from '@/shared/lib/constants'
import { attendanceLabels } from '@/shared/lib/labels'
import { Input } from '@/shared/ui/Field'
import { AlertIcon, CheckIcon, FileCheckIcon, XIcon } from '@/shared/ui/icons'

type StudentMarkRowProps = {
  student: SheetStudent
  status: AttendanceStatus | null
  justification: string
  showJustificationError: boolean
  disabled: boolean
  onMark: (status: AttendanceStatus) => void
  onJustify: (value: string) => void
}

const OPTIONS: { value: AttendanceStatus; icon: typeof CheckIcon; activeClass: string }[] = [
  { value: 'present', icon: CheckIcon, activeClass: 'border-success bg-success-bg text-success' },
  { value: 'absent', icon: XIcon, activeClass: 'border-danger bg-danger-bg text-danger' },
  {
    value: 'excused',
    icon: FileCheckIcon,
    activeClass: 'border-primary-text bg-primary-bg text-primary-text',
  },
]

export function StudentMarkRow({
  student,
  status,
  justification,
  showJustificationError,
  disabled,
  onMark,
  onJustify,
}: StudentMarkRowProps) {
  const justificationId = useId()
  const groupLabel = `Situação de ${student.fullName}`
  const isMissingJustification = showJustificationError && !justification.trim()
  return (
    <li
      data-student-id={student.studentId}
      className={cn(
        'flex flex-col gap-3 border-b border-line px-4 py-3 last:border-0',
        status === null && !disabled && 'bg-warning-bg/40',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium text-fg">{student.fullName}</p>
          <p className="text-sm text-fg-muted tabular-nums">Matrícula {student.enrollmentNumber}</p>
          {status === null && !disabled && (
            <p className="mt-0.5 flex items-center gap-1 text-sm font-medium text-warning">
              <AlertIcon className="size-4" />
              Sem marcação
            </p>
          )}
        </div>
        <div role="group" aria-label={groupLabel} className="flex flex-wrap gap-2">
          {OPTIONS.map(({ value, icon: Icon, activeClass }) => {
            const isActive = status === value
            return (
              <button
                key={value}
                type="button"
                aria-pressed={isActive}
                disabled={disabled}
                onClick={() => onMark(value)}
                className={cn(
                  'flex min-h-11 min-w-28 items-center justify-center gap-1.5 rounded-lg border-2 px-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-60',
                  isActive
                    ? activeClass
                    : 'border-line-strong bg-surface text-fg hover:bg-surface-muted',
                )}
              >
                <Icon className="size-4" />
                {attendanceLabels[value]}
              </button>
            )
          })}
        </div>
      </div>
      {status === 'excused' && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={justificationId} className="text-sm font-medium text-fg">
            Motivo da falta justificada
            <span className="sr-only"> de {student.fullName}</span>
            <span className="text-danger" aria-hidden="true">
              {' '}
              *
            </span>
          </label>
          <Input
            id={justificationId}
            value={justification}
            maxLength={MAX_JUSTIFICATION_LENGTH}
            disabled={disabled}
            required
            aria-invalid={isMissingJustification || undefined}
            aria-describedby={isMissingJustification ? `${justificationId}-error` : undefined}
            placeholder="Ex.: viagem para competição"
            onChange={(event) => onJustify(event.target.value)}
          />
          {isMissingJustification && (
            <p
              id={`${justificationId}-error`}
              className="flex items-start gap-1.5 text-sm font-medium text-danger"
            >
              <AlertIcon className="mt-0.5 size-4" />
              <span>Escreva o motivo da falta justificada.</span>
            </p>
          )}
        </div>
      )}
    </li>
  )
}
