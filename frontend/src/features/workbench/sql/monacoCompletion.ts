// Schema-aware SQL completion: keywords, functions, tables, and columns ("alias." or in query context).
import type { TableSchema } from '@/lib/types'
import type { Monaco } from './monacoSetup'
import { FUNCTIONS, KEYWORDS } from './sqlKeywords'

interface Ref { table: string; alias: string }

const NOT_ALIAS = new Set(['where', 'group', 'order', 'limit', 'join', 'inner', 'left', 'right', 'cross', 'on', 'union', 'having'])

/** Tables referenced after FROM/JOIN, with their alias (if any). */
export function findRefs(sql: string, tables: TableSchema[]): Ref[] {
  const known = new Set(tables.map((t) => t.name.toLowerCase()))
  const out: Ref[] = []
  const re = /\b(?:from|join)\s+["`]?(\w+)["`]?(?:\s+(?:as\s+)?(\w+))?/gi
  for (const m of sql.matchAll(re)) {
    if (!known.has(m[1].toLowerCase())) continue
    const alias = m[2] && !NOT_ALIAS.has(m[2].toLowerCase()) ? m[2] : m[1]
    out.push({ table: m[1], alias })
  }
  return out
}

export function registerSqlCompletion(monaco: Monaco, getTables: () => TableSchema[]) {
  return monaco.languages.registerCompletionItemProvider('sql', {
    triggerCharacters: ['.', ' '],
    provideCompletionItems(model, position) {
      const tables = getTables()
      const word = model.getWordUntilPosition(position)
      const range = new monaco.Range(position.lineNumber, word.startColumn, position.lineNumber, word.endColumn)
      const K = monaco.languages.CompletionItemKind
      const before = model.getValueInRange(new monaco.Range(position.lineNumber, 1, position.lineNumber, word.startColumn))
      const find = (n: string) => tables.find((t) => t.name.toLowerCase() === n.toLowerCase())
      const colItem = (t: TableSchema, c: TableSchema['columns'][number], sort: string, withTable = false) => ({
        label: withTable ? { label: c.name, description: t.name } : c.name,
        kind: c.primary_key ? K.Constant : K.Field,
        detail: `${c.type}${c.primary_key ? ' · PK' : ''}${c.pii ? ' · PII' : ''}`,
        documentation: c.description || undefined,
        insertText: c.name,
        sortText: sort + c.name,
        range,
      })

      const dot = before.match(/(\w+)\.$/)
      if (dot) {
        const refs = findRefs(model.getValue(), tables)
        const ref = refs.find((r) => r.alias.toLowerCase() === dot[1].toLowerCase())
        const t = find(ref?.table ?? dot[1])
        return { suggestions: t ? t.columns.map((c) => colItem(t, c, '0')) : [] }
      }

      const ctx = findRefs(model.getValue(), tables).map((r) => find(r.table)).filter((t): t is TableSchema => !!t)
      const suggestions = [
        ...ctx.flatMap((t) => t.columns.map((c) => colItem(t, c, '1', ctx.length > 1))),
        ...tables.map((t) => ({
          label: t.name,
          kind: K.Struct,
          detail: `table${t.row_count != null ? ` · ${t.row_count.toLocaleString()} rows` : ''}`,
          documentation: t.description || undefined,
          insertText: t.name,
          sortText: '2' + t.name,
          range,
        })),
        ...KEYWORDS.map((k) => ({ label: k, kind: K.Keyword, insertText: k, sortText: '3' + k, range })),
        ...FUNCTIONS.map((f) => ({
          label: f, kind: K.Function, insertText: `${f}($0)`, sortText: '4' + f, range,
          insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
        })),
      ]
      return { suggestions }
    },
  })
}
