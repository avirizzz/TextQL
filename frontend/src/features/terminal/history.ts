// Per-user command history persisted in localStorage (last 200 lines).
const MAX = 200
const keyFor = (user: string) => `textql.term.history.${user}`

export function loadHistory(user: string): string[] {
  try {
    const raw = JSON.parse(localStorage.getItem(keyFor(user)) ?? '[]') as unknown
    return Array.isArray(raw) ? raw.filter((x): x is string => typeof x === 'string').slice(-MAX) : []
  } catch {
    return []
  }
}

export function saveHistory(user: string, lines: string[]) {
  try {
    localStorage.setItem(keyFor(user), JSON.stringify(lines.slice(-MAX)))
  } catch {
    /* storage unavailable */
  }
}
