// Auth/session state: current user, permissions and preferences.
import { create } from 'zustand'
import { api } from '@/lib/api'
import { ApiError, setUnauthorizedHandler } from '@/lib/http'
import { DEFAULT_PREFS, type Permission, type User, type UserPrefs } from '@/lib/types'

export type SessionStatus = 'unknown' | 'loading' | 'authed' | 'anon'

interface SessionState {
  user: User | null
  permissions: Permission[]
  status: SessionStatus
  prefs: UserPrefs
  fetchMe: () => Promise<void>
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
  loadPrefs: () => Promise<void>
  savePrefs: (p: Partial<UserPrefs>) => Promise<void>
  can: (p: Permission) => boolean
}

export const useSessionStore = create<SessionState>((set, get) => ({
  user: null,
  permissions: [],
  status: 'unknown',
  prefs: DEFAULT_PREFS,

  async fetchMe() {
    set({ status: 'loading' })
    try {
      const me = await api.me()
      set({ user: me.user, permissions: me.permissions, status: 'authed' })
      void get().loadPrefs()
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) set({ user: null, permissions: [], status: 'anon' })
      else {
        set({ status: 'anon' })
        throw e
      }
    }
  },

  async login(username, password) {
    await api.login(username, password)
    await get().fetchMe()
  },

  async logout() {
    try {
      await api.logout()
    } catch {
      /* cookie may already be gone */
    }
    set({ user: null, permissions: [], status: 'anon', prefs: DEFAULT_PREFS })
  },

  async loadPrefs() {
    try {
      set({ prefs: { ...DEFAULT_PREFS, ...(await api.prefs()) } })
    } catch {
      /* keep defaults */
    }
  },

  async savePrefs(patch) {
    const next = { ...get().prefs, ...patch }
    set({ prefs: next })
    set({ prefs: { ...next, ...(await api.savePrefs(next)) } })
  },

  can: (p) => get().permissions.includes(p),
}))

// 401 from any API call: drop the session and send the user to /login.
setUnauthorizedHandler(() => {
  if (useSessionStore.getState().status === 'anon') return
  useSessionStore.setState({ user: null, permissions: [], status: 'anon' })
  if (!location.pathname.startsWith('/login')) location.assign('/login')
})
