// Monaco themes mirroring the Red/Black/White Minimalist Neobrutalist design tokens.
import type { Monaco } from './monacoSetup'

export const THEME_DARK = 'textql-dark'
export const THEME_LIGHT = 'textql-light'
export const EDITOR_FONT = '"JetBrains Mono Variable", ui-monospace, "SF Mono", Menlo, monospace'

export function defineThemes(monaco: Monaco) {
  monaco.editor.defineTheme(THEME_DARK, {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: 'ef233c', fontStyle: 'bold' },
      { token: 'keyword.sql', foreground: 'ef233c', fontStyle: 'bold' },
      { token: 'operator.sql', foreground: 'ff8593' },
      { token: 'string.sql', foreground: '4ade80' },
      { token: 'number', foreground: 'fbbf24' },
      { token: 'comment', foreground: '6b6b76', fontStyle: 'italic' },
      { token: 'predefined.sql', foreground: 'ffffff', fontStyle: 'bold' },
      { token: 'identifier', foreground: 'f4f4f5' },
      { token: 'delimiter', foreground: '90909a' },
    ],
    colors: {
      'editor.background': '#00000000',
      'editor.foreground': '#f4f4f5',
      'editorLineNumber.foreground': '#45454d',
      'editorLineNumber.activeForeground': '#ef233c',
      'editorCursor.foreground': '#ef233c',
      'editor.lineHighlightBackground': '#ffffff07',
      'editor.lineHighlightBorder': '#00000000',
      'editor.selectionBackground': '#ef233c38',
      'editor.inactiveSelectionBackground': '#ffffff1a',
      'editorIndentGuide.background1': '#ffffff12',
      'editorWidget.background': '#101012',
      'editorWidget.border': '#ffffff24',
      'editorSuggestWidget.background': '#101012',
      'editorSuggestWidget.border': '#ffffff24',
      'editorSuggestWidget.selectedBackground': '#ef233c24',
      'editorSuggestWidget.highlightForeground': '#ef233c',
      'scrollbarSlider.background': '#ffffff16',
      'scrollbarSlider.hoverBackground': '#ffffff2a',
      'editorError.foreground': '#ff3b4e',
      'editorWarning.foreground': '#f59e0b',
    },
  })
  monaco.editor.defineTheme(THEME_LIGHT, {
    base: 'vs',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: 'd90429', fontStyle: 'bold' },
      { token: 'keyword.sql', foreground: 'd90429', fontStyle: 'bold' },
      { token: 'operator.sql', foreground: '09090b', fontStyle: 'bold' },
      { token: 'string.sql', foreground: '15803d' },
      { token: 'number', foreground: 'b45309' },
      { token: 'comment', foreground: '71717a', fontStyle: 'italic' },
      { token: 'predefined.sql', foreground: '09090b', fontStyle: 'bold' },
      { token: 'identifier', foreground: '09090b' },
    ],
    colors: {
      'editor.background': '#00000000',
      'editor.foreground': '#09090b',
      'editorLineNumber.foreground': '#a1a1aa',
      'editorLineNumber.activeForeground': '#d90429',
      'editorCursor.foreground': '#d90429',
      'editor.lineHighlightBackground': '#09090b08',
      'editor.lineHighlightBorder': '#00000000',
      'editor.selectionBackground': '#d904292a',
      'editorWidget.background': '#ffffff',
      'editorWidget.border': '#09090b30',
      'editorSuggestWidget.selectedBackground': '#d904291a',
    },
  })
}
