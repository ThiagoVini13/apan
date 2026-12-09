import { screen, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { expectNoA11yViolations } from '@/test/a11y'
import { db, teacher } from '@/test/db'
import { renderApp } from '@/test/render'

beforeAll(async () => {
  await import('./StudentsPage')
})

describe('students page', () => {
  it('lists students with their division, class and attendance and filters by division', async () => {
    const { user } = renderApp('/students', { as: teacher })

    expect(await screen.findByText('3 aluno(s) encontrado(s)')).toBeInTheDocument()
    const table = within(screen.getByRole('region', { name: 'Lista de alunos' }))
    expect(table.getByRole('columnheader', { name: 'Divisão' })).toBeInTheDocument()
    expect(table.getAllByText('Paralímpica').length).toBeGreaterThan(0)
    expect(table.getAllByText('Olímpica').length).toBeGreaterThan(0)
    expect(screen.getAllByRole('link', { name: 'Editar Alice Souza' }).length).toBeGreaterThan(0)
    await expectNoA11yViolations()

    await user.selectOptions(screen.getByLabelText('Divisão'), 'olympic')
    expect(await screen.findByText('1 aluno(s) encontrado(s)')).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Editar Bruno Martins' }).length).toBeGreaterThan(0)
    expect(screen.queryByRole('link', { name: 'Editar Alice Souza' })).not.toBeInTheDocument()
  })

  it('requires explicit division selection and a guardian when the student is a minor', async () => {
    const { user } = renderApp('/students/new', { as: teacher })
    const dialog = await screen.findByRole('dialog', { name: 'Novo aluno' })
    const form = within(dialog)

    await user.type(form.getByLabelText(/Nome completo/), 'Davi Lima')
    await user.type(form.getByLabelText(/Data de nascimento/), '2016-05-10')
    await user.selectOptions(form.getByLabelText(/^Turma/), 'class-5a')
    await user.click(form.getByRole('button', { name: 'Cadastrar aluno' }))

    expect(await form.findByText('Escolha a divisão.')).toBeInTheDocument()
    expect(form.getByLabelText(/^Divisão/)).toHaveAttribute('aria-invalid', 'true')
    expect(await form.findByText(/precisam de um responsável/)).toBeInTheDocument()
    expect(form.getByLabelText(/Nome do responsável/)).toHaveAttribute('aria-invalid', 'true')
    expect(db.createdStudents).toHaveLength(0)
    await expectNoA11yViolations(dialog)
  })

  it('registers a student with division and guardian', async () => {
    const { user, router } = renderApp('/students/new', { as: teacher })
    const form = within(await screen.findByRole('dialog', { name: 'Novo aluno' }))

    await user.type(form.getByLabelText(/Nome completo/), 'Davi Lima')
    await user.type(form.getByLabelText(/Data de nascimento/), '2016-05-10')
    await user.selectOptions(form.getByLabelText(/^Divisão/), 'olympic')
    await user.selectOptions(form.getByLabelText(/^Turma/), 'class-5a')
    await user.type(form.getByLabelText(/Nome do responsável/), 'Rita Lima')
    await user.type(form.getByLabelText(/Telefone/), '92988887777')
    expect(form.getByLabelText(/Telefone/)).toHaveValue('(92) 98888-7777')
    await user.selectOptions(form.getByLabelText(/Parentesco/), 'mother')
    await user.click(form.getByRole('button', { name: 'Cadastrar aluno' }))

    expect(
      await screen.findByText(/Davi Lima cadastrado\(a\)\. Matrícula 202600099\./),
    ).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/students')
    expect(db.createdStudents).toEqual([
      {
        fullName: 'Davi Lima',
        birthDate: '2016-05-10',
        division: 'olympic',
        classId: 'class-5a',
        guardians: [
          { fullName: 'Rita Lima', phone: '92988887777', relationship: 'mother', isPrimary: true },
        ],
      },
    ])
  })

  it('edits an existing student division', async () => {
    const { user } = renderApp('/students/student-bruno/edit', { as: teacher })
    const form = within(await screen.findByRole('dialog', { name: 'Bruno Martins' }))

    expect(form.getByLabelText(/^Divisão/)).toHaveValue('olympic')
    await user.selectOptions(form.getByLabelText(/^Divisão/), 'paralympic')
    await user.click(form.getByRole('button', { name: 'Salvar dados' }))

    expect(await screen.findByText('Dados do aluno atualizados.')).toBeInTheDocument()
    expect(db.students.find((s) => s.id === 'student-bruno')?.division).toBe('paralympic')
  })
})
