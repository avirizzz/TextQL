import { z } from 'zod'

export const loginSchema = z.object({
  username: z.string().trim().min(1, 'Enter your username').max(64),
  password: z.string().min(1, 'Enter your password').max(256),
})
export type LoginValues = z.infer<typeof loginSchema>

export function fieldErrors(values: unknown): Partial<Record<keyof LoginValues, string>> {
  const r = loginSchema.safeParse(values)
  if (r.success) return {}
  const out: Partial<Record<keyof LoginValues, string>> = {}
  for (const i of r.error.issues) out[i.path[0] as keyof LoginValues] ??= i.message
  return out
}
