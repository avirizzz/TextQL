// Read-only Monaco views (single and diff) sharing the app themes.
import { DiffEditor, Editor } from '@monaco-editor/react'
import { useUiStore } from '@/stores/ui'
import './monacoSetup'
import { defineThemes, EDITOR_FONT, THEME_DARK, THEME_LIGHT } from './monacoTheme'

const OPTIONS = {
  readOnly: true,
  domReadOnly: true,
  fontFamily: EDITOR_FONT,
  fontSize: 12.5,
  minimap: { enabled: false },
  scrollBeyondLastLine: false,
  automaticLayout: true,
  wordWrap: 'on',
  lineNumbers: 'off',
  folding: false,
  overviewRulerLanes: 0,
  renderLineHighlight: 'none',
  padding: { top: 10, bottom: 10 },
  scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
} as const

const useTheme = () => (useUiStore((s) => s.theme) === 'dark' ? THEME_DARK : THEME_LIGHT)

export function ReadonlySql({ value }: { value: string }) {
  return <Editor height="100%" language="sql" value={value} theme={useTheme()} options={OPTIONS} beforeMount={defineThemes} />
}

export function SqlDiff({ before, after }: { before: string; after: string }) {
  return (
    <DiffEditor
      height="100%" language="sql" original={before} modified={after} theme={useTheme()}
      options={{ ...OPTIONS, renderSideBySide: true, renderOverviewRuler: false }} beforeMount={defineThemes}
    />
  )
}
