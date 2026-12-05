import { z } from 'zod'

export const ClassSchema = z.object({
  schoolYearId: z.string().min(1, 'Escolha o ano letivo.'),
  name: z
    .string()
    .trim()
    .min(1, 'Informe o nome da turma, por exemplo Goalball Paralímpico.')
    .max(50, 'Use no máximo 50 caracteres.'),
  modality: z
    .string()
    .trim()
    .min(1, 'Informe a modalidade, por exemplo goalball ou corrida.')
    .max(60, 'Use no máximo 60 caracteres.'),
  division: z.enum(['olympic', 'paralympic'], {
    message: 'Escolha se a turma é olímpica ou paralímpica.',
  }),
  teacherId: z.string(),
  shift: z.enum(['morning', 'afternoon', 'evening'], { message: 'Escolha o turno.' }),
  room: z.string().trim().max(50, 'Use no máximo 50 caracteres.'),
  capacity: z
    .string()
    .trim()
    .refine(
      (value) =>
        value === '' || (/^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= 500),
      {
        message: 'Informe um número entre 1 e 500, ou deixe em branco.',
      },
    ),
})
export type ClassForm = z.infer<typeof ClassSchema>
