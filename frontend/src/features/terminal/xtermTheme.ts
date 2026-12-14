import type { ITerminalOptions, ITheme } from '@xterm/xterm'

// Terminal stays dark in both app themes: Red/Black/White ANSI palette on deep carbon black.
export const XTERM_THEME: ITheme = {
  background: '#060607',
  foreground: '#e4e4e7',
  cursor: '#ef233c',
  cursorAccent: '#060607',
  selectionBackground: 'rgb(239 35 60 / 32%)',
  black: '#141417',
  red: '#ef233c',
  green: '#22c55e',
  yellow: '#f59e0b',
  blue: '#94a3b8',
  magenta: '#ff6b7a',
  cyan: '#f4f4f5',
  white: '#e4e4e7',
  brightBlack: '#6b6b76',
  brightRed: '#ff4d61',
  brightGreen: '#4ade80',
  brightYellow: '#fbbf24',
  brightBlue: '#cbd5e1',
  brightMagenta: '#fda4af',
  brightCyan: '#ffffff',
  brightWhite: '#ffffff',
}

export const FONT_FAMILY = '"JetBrains Mono Variable", ui-monospace, "SF Mono", Menlo, monospace'
export const FONT_KEY = 'textql.term.fontSize'
export const MIN_FONT = 10
export const MAX_FONT = 20

export function loadFontSize(): number {
  try {
    const n = Number(localStorage.getItem(FONT_KEY))
    return n >= MIN_FONT && n <= MAX_FONT ? n : 13
  } catch {
    return 13
  }
}

export function saveFontSize(n: number) {
  try {
    localStorage.setItem(FONT_KEY, String(n))
  } catch {
    /* ignore */
  }
}

export function termOptions(fontSize: number): ITerminalOptions {
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  return {
    theme: XTERM_THEME,
    fontFamily: FONT_FAMILY,
    fontSize,
    lineHeight: 1.25,
    cursorStyle: 'bar',
    cursorBlink: !reduce,
    cursorWidth: 2,
    scrollback: 5000,
    allowProposedApi: true,
    convertEol: false,
  }
}
