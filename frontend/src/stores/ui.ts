// UI-only state: theme, sidebar, command palette. Persisted per-viewer in localStorage.
import { create } from 'zustand'

export type Theme = 'dark' | 'light'
const KEY = 'textql.ui'

function load(): { theme: Theme; sidebarOpen: boolean } {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? '{}') as { theme?: Theme; sidebarOpen?: boolean }
    return { theme: raw.theme === 'light' ? 'light' : 'dark', sidebarOpen: raw.sidebarOpen ?? true }
  } catch {
    return { theme: 'dark', sidebarOpen: true }
  }
}

export function applyTheme(theme: Theme) {
  const root = document.documentElement
  root.classList.toggle('dark', theme === 'dark')
  root.classList.toggle('light', theme === 'light')
}

interface UiState {
  theme: Theme
  sidebarOpen: boolean
  paletteOpen: boolean
  setTheme: (t: Theme) => void
  toggleTheme: () => void
  setSidebarOpen: (v: boolean) => void
  setPaletteOpen: (v: boolean) => void
}

const initial = load()
applyTheme(initial.theme)

export const useUiStore = create<UiState>((set, get) => {
  const persist = () => {
    try {
      const { theme, sidebarOpen } = get()
      localStorage.setItem(KEY, JSON.stringify({ theme, sidebarOpen }))
    } catch {
      /* storage unavailable */
    }
  }
  return {
    ...initial,
    paletteOpen: false,
    setTheme: (theme) => {
      applyTheme(theme)
      set({ theme })
      persist()
    },
    toggleTheme: () => get().setTheme(get().theme === 'dark' ? 'light' : 'dark'),
    setSidebarOpen: (sidebarOpen) => {
      set({ sidebarOpen })
      persist()
    },
    setPaletteOpen: (paletteOpen) => set({ paletteOpen }),
  }
})
