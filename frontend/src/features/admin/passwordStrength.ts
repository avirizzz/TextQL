export const MIN_PASSWORD = 10
export const STRENGTH_LABELS = ['too short', 'weak', 'fair', 'good', 'strong'] as const

/** 0 = below policy, 1-4 = increasing strength. */
export function passwordScore(pw: string): number {
  if (pw.length < MIN_PASSWORD) return 0
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length
  const pts = classes + (pw.length >= 14 ? 1 : 0) + (pw.length >= 20 ? 1 : 0)
  return pts <= 2 ? 1 : pts === 3 ? 2 : pts === 4 ? 3 : 4
}

export const USERNAME_RE = /^[a-zA-Z0-9_.-]{3,32}$/
