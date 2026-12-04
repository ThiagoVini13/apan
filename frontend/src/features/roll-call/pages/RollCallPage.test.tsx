import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { expectNoA11yViolations } from '@/test/a11y'
import { db, teacher } from '@/test/db'
import { renderApp } from '@/test/render'

const PATH = '/roll-call?classId=class-5a'

async function openSheet() {
  const utils = renderApp(PATH, { as: teacher })
  await screen.findByRole('heading', { name: /Goalball A · 3 alunos/ })
  return utils
}

function row(name: string) {
  return within(screen.getByRole('group', { name: `Situação de ${name}` }))
}

beforeAll(async () => {
  await import('./RollCallPage')
})

describe('roll call page', () => {
  it('lists the roster in alphabetical order with nothing marked', async () => {
    await openSheet()

    const names = screen
      .getAllByRole('group', { name: /^Situação de / })
      .map((g) => g.getAttribute('aria-label'))
    expect(names).toEqual([
      'Situação de Alice Souza',
      'Situação de Bruno Martins',
      'Situação de Carla Ferreira',
    ])
    expect(screen.getByText('3 sem marcação')).toBeInTheDocument()
    await expectNoA11yViolations()
  })

  it('does not save until every student is marked and focuses the first pending one', async () => {
    const { user } = await openSheet()

    await user.click(row('Alice Souza').getByRole('button', { name: 'Presente' }))
    await user.click(screen.getByRole('button', { name: 'Salvar frequência' }))

    expect(await screen.findByText('Faltam marcar 2 alunos antes de salvar.')).toBeInTheDocument()
    expect(row('Bruno Martins').getByRole('button', { name: 'Presente' })).toHaveFocus()
    expect(db.savedRollCalls).toHaveLength(0)
  })

  it('saves marks and notes', async () => {
    const { user } = await openSheet()

    await user.click(screen.getByRole('button', { name: 'Marcar todos como presentes' }))
    await user.click(row('Bruno Martins').getByRole('button', { name: 'Ausente' }))
    expect(row('Bruno Martins').getByRole('button', { name: 'Ausente' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await user.type(screen.getByLabelText('Anotações da aula'), 'Passes; Bruno sem material.')
    expect(screen.getByText('27 de 1000 caracteres')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Salvar frequência' }))

    expect(await screen.findByText(/Chamada de .* salva\./)).toBeInTheDocument()
    expect(db.savedRollCalls).toHaveLength(1)
    const saved = db.savedRollCalls[0]
    expect(saved.notes).toBe('Passes; Bruno sem material.')
    expect(saved.classId).toBe('class-5a')
    expect(saved).not.toHaveProperty('subjectId')
    expect(Object.fromEntries(saved.attendances.map((a) => [a.studentId, a.status]))).toEqual({
      'student-alice': 'present',
      'student-bruno': 'absent',
      'student-carla': 'present',
    })
  })

  it('saves an excused absence with its justification', async () => {
    const { user } = await openSheet()

    await user.click(screen.getByRole('button', { name: 'Marcar todos como presentes' }))
    await user.click(row('Carla Ferreira').getByRole('button', { name: 'Falta justificada' }))
    expect(screen.getByText('1 justificadas')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Salvar frequência' }))

    const reason = screen.getByLabelText(/Motivo da falta justificada de Carla Ferreira/)
    expect(
      await screen.findByText('Escreva o motivo de cada falta justificada antes de salvar.'),
    ).toBeInTheDocument()
    expect(reason).toHaveFocus()
    expect(reason).toHaveAttribute('aria-invalid', 'true')
    expect(db.savedRollCalls).toHaveLength(0)
    await expectNoA11yViolations()

    await user.type(reason, '  Viagem para competição ')
    await user.click(screen.getByRole('button', { name: 'Salvar frequência' }))

    await waitFor(() => expect(db.savedRollCalls).toHaveLength(1))
    expect(db.savedRollCalls[0].attendances).toContainEqual({
      studentId: 'student-carla',
      status: 'excused',
      justification: 'Viagem para competição',
    })
  })

  it('shows a saved justification when reopening the roll call', async () => {
    db.marks = {
      'student-alice': 'present',
      'student-bruno': 'present',
      'student-carla': 'excused',
    }
    db.justifications = { 'student-carla': 'Viagem para competição' }
    await openSheet()

    expect(
      row('Carla Ferreira').getByRole('button', { name: 'Falta justificada' }),
    ).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByLabelText(/Motivo da falta justificada de Carla Ferreira/)).toHaveValue(
      'Viagem para competição',
    )
  })

  it('shows a locked roll call as read only with the reason', async () => {
    db.sheetEditable = false
    db.marks = { 'student-alice': 'present', 'student-bruno': 'absent', 'student-carla': 'present' }
    await openSheet()

    expect(
      screen.getByText(/O prazo para registrar ou alterar esta chamada terminou/),
    ).toBeInTheDocument()
    expect(row('Bruno Martins').getByRole('button', { name: 'Ausente' })).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Salvar frequência' })).not.toBeInTheDocument()
  })

  it('asks for confirmation before leaving with unsaved marks', async () => {
    const { user } = await openSheet()

    await user.click(row('Alice Souza').getByRole('button', { name: 'Ausente' }))
    await user.click(screen.getAllByRole('link', { name: 'Alunos' })[0])

    expect(await screen.findByRole('dialog', { name: 'Sair sem salvar?' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByRole('heading', { name: 'Chamada', level: 1 })).toBeInTheDocument()
  })
})
