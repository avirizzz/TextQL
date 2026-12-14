// Monaco themes mirroring the design tokens (cyan/violet on near-black, and the light variant).
import type { Monaco } from './monacoSetup'

export const THEME_DARK = 'textql-dark'
export const THEME_LIGHT = 'textql-light'
export const EDITOR_FONT = '"JetBrains Mono Variable", ui-monospace, "SF Mono", Menlo, monospace'

export function defineThemes(monaco: Monaco) {
  monaco.editor.defineTheme(THEME_DARK, {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: '22d3ee', fontStyle: 'bold' },
      { token: 'keyword.sql', foreground: '22d3ee', fontStyle: 'bold' },
      { token: 'operator.sql', foreground: 'a78bfa' },
      { token: 'string.sql', foreground: '34d399' },
      { token: 'number', foreground: 'fbbf24' },
      { token: 'comment', foreground: '5b6478', fontStyle: 'italic' },
      { token: 'predefined.sql', foreground: 'c4b5fd' },
      { token: 'identifier', foreground: 'e7e9ef' },
      { token: 'delimiter', foreground: '8d96aa' },
    ],
    colors: {
      'editor.background': '#00000000',
      'editor.foreground': '#e7e9ef',
      'editorLineNumber.foreground': '#3a4254',
      'editorLineNumber.activeForeground': '#22d3ee',
      'editorCursor.foreground': '#22d3ee',
      'editor.lineHighlightBackground': '#ffffff08',
      'editor.lineHighlightBorder': '#00000000',
      'editor.selectionBackground': '#22d3ee30',
      'editor.inactiveSelectionBackground': '#a78bfa20',
      'editorIndentGuide.background1': '#ffffff10',
      'editorWidget.background': '#0f1218',
      'editorWidget.border': '#ffffff14',
      'editorSuggestWidget.background': '#0f1218',
      'editorSuggestWidget.border': '#ffffff14',
      'editorSuggestWidget.selectedBackground': '#22d3ee1c',
      'editorSuggestWidget.highlightForeground': '#22d3ee',
      'scrollbarSlider.background': '#ffffff12',
      'scrollbarSlider.hoverBackground': '#ffffff22',
      'editorError.foreground': '#f87171',
      'editorWarning.foreground': '#fbbf24',
    },
  })
  monaco.editor.defineTheme(THEME_LIGHT, {
    base: 'vs',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: '0e7490', fontStyle: 'bold' },
      { token: 'keyword.sql', foreground: '0e7490', fontStyle: 'bold' },
      { token: 'operator.sql', foreground: '7c3aed' },
      { token: 'string.sql', foreground: '047857' },
      { token: 'number', foreground: 'b45309' },
      { token: 'comment', foreground: '8a93a6', fontStyle: 'italic' },
      { token: 'predefined.sql', foreground: '6d28d9' },
      { token: 'identifier', foreground: '0b0d14' },
    ],
    colors: {
      'editor.background': '#00000000',
      'editor.foreground': '#0b0d14',
      'editorLineNumber.foreground': '#b4bccc',
      'editorLineNumber.activeForeground': '#0891b2',
      'editorCursor.foreground': '#0891b2',
      'editor.lineHighlightBackground': '#0b0d1406',
      'editor.lineHighlightBorder': '#00000000',
      'editor.selectionBackground': '#0891b230',
      'editorWidget.background': '#ffffff',
      'editorWidget.border': '#0b0d1418',
      'editorSuggestWidget.selectedBackground': '#0891b21a',
    },
  })
}
