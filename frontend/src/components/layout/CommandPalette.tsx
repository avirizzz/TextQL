import { useEffect } from 'react'
import { ChatCircleText, Database, Moon, SignOut, Sun, TerminalWindow } from '@phosphor-icons/react'
import { useNavigate } from 'react-router'
import {
  CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator,
} from '@/components/ui/command'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { useWorkspaceStore } from '@/stores/workspace'
import { NAV_ITEMS, SETTINGS_NAV_ITEMS } from './nav-items'
import { useNewChat } from './useNewChat'

/** Global ⌘K palette: navigate, new chat, switch datasource, terminal, theme. */
export function CommandPalette() {
  const { paletteOpen, setPaletteOpen, theme, toggleTheme } = useUiStore()
  const isAdmin = useSessionStore((s) => s.user?.role === 'admin')
  const logout = useSessionStore((s) => s.logout)
  const { datasources, setActiveDatasource, setWorkbenchTab } = useWorkspaceStore()
  const navigate = useNavigate()
  const newChat = useNewChat()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        setPaletteOpen(!useUiStore.getState().paletteOpen)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [setPaletteOpen])

  const run = (fn: () => void) => () => {
    setPaletteOpen(false)
    fn()
  }

  return (
    <CommandDialog open={paletteOpen} onOpenChange={setPaletteOpen}>
      <CommandInput placeholder="Type a command or search..." />
      <CommandList>
        <CommandEmpty>No results.</CommandEmpty>
        <CommandGroup heading="Actions">
          <CommandItem onSelect={run(() => { navigate('/'); newChat() })}><ChatCircleText /> New chat</CommandItem>
          <CommandItem onSelect={run(() => { navigate('/#workbench'); setWorkbenchTab('terminal') })}>
            <TerminalWindow /> Open terminal
          </CommandItem>
          <CommandItem onSelect={run(toggleTheme)}>
            {theme === 'light' ? <Moon /> : <Sun />} Switch to {theme === 'light' ? 'dark' : 'white'} mode
          </CommandItem>
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Go to">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <CommandItem key={to} onSelect={run(() => navigate(to))}><Icon /> {label}</CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Settings &amp; Tools">
          {SETTINGS_NAV_ITEMS.filter((i) => !('admin' in i) || isAdmin).map(({ to, label, icon: Icon }) => (
            <CommandItem key={to} onSelect={run(() => navigate(to))}><Icon /> {label}</CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Datasource">
          {datasources.map((d) => (
            <CommandItem key={d.id} value={`datasource ${d.name}`} onSelect={run(() => setActiveDatasource(d.id))}>
              <Database /> {d.name}
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup>
          <CommandItem onSelect={run(async () => { await logout(); navigate('/login') })}><SignOut /> Log out</CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}
