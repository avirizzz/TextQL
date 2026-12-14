// Tab completion for shell commands, SQL keywords and table names.
const COMMANDS = [
  'help', 'ls', 'ssh', 'clear', 'exit', 'ask', 'snapshot', 'restore', 'history',
  '.tables', '.schema', '.mode', '.timer', '.explain', '.transpile', '\\dt', '\\d',
]
const KEYWORDS = [
  'SELECT', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'LIMIT', 'JOIN', 'LEFT JOIN', 'INNER JOIN', 'ON',
  'HAVING', 'DISTINCT', 'COUNT(', 'SUM(', 'AVG(', 'MIN(', 'MAX(', 'WITH', 'AS', 'AND', 'OR', 'NOT', 'IN',
  'INSERT INTO', 'UPDATE', 'DELETE FROM', 'CREATE TABLE',
]

const STARTERS = new Set(['SELECT', 'WITH', 'INSERT INTO', 'UPDATE', 'DELETE FROM', 'CREATE TABLE'])

export interface Completion {
  /** Index in the buffer where the completed word starts. */
  start: number
  /** Text replacing buffer[start:cursor]. */
  text: string
  /** All candidates (shown on a repeated Tab). */
  options: string[]
}

function commonPrefix(words: string[]): string {
  let p = words[0] ?? ''
  for (const w of words) while (!w.toLowerCase().startsWith(p.toLowerCase())) p = p.slice(0, -1)
  return p
}

export function complete(buffer: string, cursor: number, tables: string[]): Completion | null {
  const head = buffer.slice(0, cursor)
  const start = head.search(/[^\s(,]*$/)
  const word = head.slice(start)
  const first = head.slice(0, start).trim() === ''
  const pool = first ? [...COMMANDS, ...KEYWORDS.filter((k) => STARTERS.has(k))] : [...tables, ...COMMANDS.filter((c) => c.startsWith('.')), ...KEYWORDS]
  const matches = pool.filter((c) => c.toLowerCase().startsWith(word.toLowerCase()) && c !== word)
  if (!matches.length) return null
  const uniq = [...new Set(matches)].sort()
  if (uniq.length === 1) {
    const only = uniq[0]
    return { start, text: only.endsWith('(') ? only : `${only} `, options: uniq }
  }
  const prefix = commonPrefix(uniq)
  return { start, text: prefix.length > word.length ? prefix : word, options: uniq }
}
