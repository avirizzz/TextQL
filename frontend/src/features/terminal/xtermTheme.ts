import type { ITerminalOptions, ITheme } from '@xterm/xterm'

// Terminal stays dark in both app themes: cyan/violet ANSI palette on near-black.
export const XTERM_THEME: ITheme = {
  background: '#05070a',
  foreground: '#d7dbe6',
  cursor: '#22d3ee',
  cursorAccent: '#05070a',
  selectionBackground: 'rgb(167 139 250 / 30%)',
  black: '#11141b',
  red: '#f87171',
  green: '#34d399',
  yellow: '#fbbf24',
  blue: '#60a5fa',
  magenta: '#a78bfa',
  cyan: '#22d3ee',
  white: '#d7dbe6',
  brightBlack: '#5b6478',
  brightRed: '#fca5a5',
  brightGreen: '#6ee7b7',
  brightYellow: '#fde68a',
  brightBlue: '#93c5fd',
  brightMagenta: '#c4b5fd',
  brightCyan: '#67e8f9',
  brightWhite: '#f2f4f8',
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
