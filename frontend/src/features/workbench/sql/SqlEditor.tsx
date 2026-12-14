// Monaco wrapper: themes, schema-aware completion, validation markers, Ctrl/Cmd+Enter.
import { useEffect, useRef, useState } from 'react'
import Editor from '@monaco-editor/react'
import type { TableSchema, ValidationResult } from '@/lib/types'
import { useUiStore } from '@/stores/ui'
import { monaco, type CodeEditor, type Monaco } from './monacoSetup'
import { registerSqlCompletion } from './monacoCompletion'
import { defineThemes, EDITOR_FONT, THEME_DARK, THEME_LIGHT } from './monacoTheme'

export interface CursorInfo { line: number; col: number; selected: number }
interface Props {
  value: string
  tables: TableSchema[]
  validation: ValidationResult | null
  onChange: (v: string) => void
  onRun: () => void
  onMount: (ed: CodeEditor) => void
  onCursor: (c: CursorInfo) => void
}

const OPTIONS = {
  fontFamily: EDITOR_FONT,
  fontSize: 13.5,
  fontLigatures: true,
  lineHeight: 22,
  minimap: { enabled: false },
  scrollBeyondLastLine: false,
  automaticLayout: true,
  wordWrap: 'on',
  padding: { top: 14, bottom: 14 },
  renderLineHighlight: 'line',
  cursorBlinking: 'smooth',
  cursorSmoothCaretAnimation: 'on',
  smoothScrolling: true,
  lineNumbersMinChars: 3,
  glyphMargin: false,
  folding: false,
  overviewRulerLanes: 0,
  hideCursorInOverviewRuler: true,
  suggest: { showIcons: true, preview: true },
  quickSuggestions: { other: true, comments: false, strings: false },
  scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
} as const

/** Best-effort "line N" extraction from backend messages; defaults to line 1. */
function lineOf(msg: string): number {
  const m = msg.match(/line\s+(\d+)/i)
  return m ? Number(m[1]) : 1
}

export default function SqlEditor({ value, tables, validation, onChange, onRun, onMount, onCursor }: Props) {
  const theme = useUiStore((s) => s.theme)
  const [mon, setMon] = useState<Monaco | null>(null)
  const edRef = useRef<CodeEditor | null>(null)
  const runRef = useRef(onRun)
  useEffect(() => void (runRef.current = onRun), [onRun])

  // Schema-aware completion; re-registered (old one disposed) whenever the schema changes.
  useEffect(() => {
    if (!mon) return
    const d = registerSqlCompletion(mon, () => tables)
    return () => d.dispose()
  }, [mon, tables])

  // Validation result -> inline markers.
  useEffect(() => {
    const model = edRef.current?.getModel()
    if (!mon || !model) return
    const mk = (msg: string, severity: number) => {
      const line = Math.min(lineOf(msg), model.getLineCount())
      return {
        message: msg, severity, startLineNumber: line, startColumn: 1, endLineNumber: line,
        endColumn: model.getLineMaxColumn(line),
      }
    }
    const S = mon.MarkerSeverity
    const markers = validation
      ? [...validation.errors.map((m) => mk(m, S.Error)), ...validation.warnings.map((m) => mk(m, S.Warning))]
      : []
    mon.editor.setModelMarkers(model, 'textql', markers)
  }, [mon, validation])

  return (
    <Editor
      height="100%"
      language="sql"
      value={value}
      theme={theme === 'dark' ? THEME_DARK : THEME_LIGHT}
      options={OPTIONS}
      beforeMount={defineThemes}
      loading={<div className="wb-loading mono">loading editor…</div>}
      onChange={(v) => onChange(v ?? '')}
      onMount={(ed) => {
        edRef.current = ed
        setMon(monaco)
        onMount(ed)
        ed.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => runRef.current())
        const report = () => {
          const p = ed.getPosition()
          const sel = ed.getSelection()
          const n = sel && !sel.isEmpty() ? (ed.getModel()?.getValueInRange(sel).length ?? 0) : 0
          onCursor({ line: p?.lineNumber ?? 1, col: p?.column ?? 1, selected: n })
        }
        ed.onDidChangeCursorSelection(report)
        report()
      }}
    />
  )
}
