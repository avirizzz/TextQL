// SQL tab: toolbar + Monaco + status bar, and the dialogs/sheets driven by useSqlActions.
import { lazy, Suspense, useCallback, useRef, useState } from 'react'
import { useWorkspaceStore } from '@/stores/workspace'
import type { CodeEditor } from './monacoSetup'
import type { CursorInfo } from './SqlEditor'
import { PlanStrip } from './PlanStrip'
import { SqlStatusBar } from './SqlStatusBar'
import { SqlToolbar } from './SqlToolbar'
import { useSqlActions, type SqlSource } from './useSqlActions'
import './sql.css'

const SqlEditor = lazy(() => import('./SqlEditor'))
const Dialogs = lazy(() => import('./SqlOverlays'))
const NO_TABLES: never[] = []

export function SqlTab() {
  const editorSql = useWorkspaceStore((s) => s.editorSql)
  const setEditorSql = useWorkspaceStore((s) => s.setEditorSql)
  const dsId = useWorkspaceStore((s) => s.activeDatasourceId)
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === dsId))
  const tables = useWorkspaceStore((s) => (dsId ? s.schemaByDs[dsId]?.tables : undefined)) ?? NO_TABLES
  const lastError = useWorkspaceStore((s) => s.lastError)
  const edRef = useRef<CodeEditor | null>(null)
  const [cursor, setCursor] = useState<CursorInfo>({ line: 1, col: 1, selected: 0 })

  // Selection if there is one, otherwise the whole buffer.
  const read = useCallback((): SqlSource => {
    const ed = edRef.current
    const sel = ed?.getSelection()
    if (ed && sel && !sel.isEmpty()) {
      return {
        sql: ed.getModel()?.getValueInRange(sel) ?? '',
        apply: (s) => void ed.executeEdits('textql-fix', [{ range: sel, text: s, forceMoveMarkers: true }]),
      }
    }
    return { sql: ed ? ed.getValue() : useWorkspaceStore.getState().editorSql, apply: setEditorSql }
  }, [setEditorSql])

  const a = useSqlActions(read)
  const clear = () => {
    setEditorSql('')
    a.clearAnalysis()
  }

  return (
    <div className="wb-sql">
      <SqlToolbar a={a} hasError={!!lastError} onClear={clear} />
      <PlanStrip plan={a.plan} validation={a.validation} onClose={a.clearAnalysis} />
      <div className="wb-editor">
        <Suspense fallback={<div className="wb-loading mono">loading editor…</div>}>
          <SqlEditor
            value={editorSql} tables={tables} validation={a.validation}
            onChange={(v) => { setEditorSql(v); if (a.validation) a.clearAnalysis() }}
            onRun={a.run} onMount={(ed) => (edRef.current = ed)} onCursor={setCursor}
          />
        </Suspense>
      </div>
      <SqlStatusBar ds={ds} cursor={cursor} validation={a.validation} />
      <Suspense fallback={null}><Dialogs a={a} /></Suspense>
    </div>
  )
}
