import { screen, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { expectNoA11yViolations } from '@/test/a11y'
import { admin, db } from '@/test/db'
import { renderApp } from '@/test/render'

beforeAll(async () => {
  await import('./ClassesPage')
})

describe('classes page', () => {
  it('lists classes with modality and teacher without division', async () => {
    renderApp('/admin/classes', { as: admin })

    const table = within(await screen.findByRole('region', { name: 'Lista de turmas' }))
    const row = within(table.getByRole('rowheader', { name: 'Goalball A' }).closest('tr')!)
    expect(row.getByText('Goalball')).toBeInTheDocument()
    expect(row.getByText('Ana Professora')).toBeInTheDocument()
    expect(
      table.queryByRole('columnheader', { name: /Série|Disciplina|Divisão/ }),
    ).not.toBeInTheDocument()
    expect(screen.queryByLabelText(/^Divisão/)).not.toBeInTheDocument()
    await expectNoA11yViolations()
  })

  it('creates a class for a modality and teacher', async () => {
    const { user } = renderApp('/admin/classes', { as: admin })
    await screen.findByRole('region', { name: 'Lista de turmas' })

    await user.click(screen.getByRole('button', { name: 'Nova turma' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Nova turma' }))
    expect(dialog.queryByLabelText(/^Divisão/)).not.toBeInTheDocument()
    await user.type(dialog.getByLabelText(/^Nome/), 'Corrida Tarde')
    await user.type(dialog.getByLabelText(/^Modalidade/), 'Corrida')
    await user.selectOptions(
      await dialog.findByLabelText(/^Professor\(a\)/),
      await dialog.findByRole('option', { name: 'Ana Professora' }),
    )
    await user.click(dialog.getByRole('button', { name: 'Salvar' }))

    expect(await screen.findByText('Turma cadastrada.')).toBeInTheDocument()
    expect(db.savedClasses).toEqual([
      expect.objectContaining({
        name: 'Corrida Tarde',
        modality: 'Corrida',
        teacherId: 'user-teacher',
      }),
    ])
    expect(db.savedClasses[0]).not.toHaveProperty('division')
  })

  it('asks for the modality', async () => {
    const { user } = renderApp('/admin/classes', { as: admin })
    await screen.findByRole('region', { name: 'Lista de turmas' })

    await user.click(screen.getByRole('button', { name: 'Nova turma' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Nova turma' }))
    await user.type(dialog.getByLabelText(/^Nome/), 'Sem modalidade')
    await user.click(dialog.getByRole('button', { name: 'Salvar' }))

    expect(
      await dialog.findByText('Informe a modalidade, por exemplo goalball ou corrida.'),
    ).toBeInTheDocument()
    expect(db.savedClasses).toHaveLength(0)
  })
})
