import { useState } from 'react'
import { ArrowUpRight, CaretDown, MagnifyingGlass, Plus, TerminalWindow, X } from '@phosphor-icons/react'
import { Dialog } from 'radix-ui'
import { NavLink, useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { Kbd } from '@/components/ui/kbd'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { useWorkspaceStore } from '@/stores/workspace'
import { DatasourceSwitcher } from './DatasourceSwitcher'
import { HealthBadge } from './HealthBadge'
import { Wordmark } from './Logo'
import { NAV_ITEMS } from './nav-items'
import { ThreadList } from './ThreadList'
import { useNewChat } from './useNewChat'
import { UserMenu } from './UserMenu'
import './workspace-menu.css'

export function WorkspaceMenu() {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const newChat = useNewChat()
  const terminalAllowed = useSessionStore((s) => s.permissions.includes('terminal'))
  const setPaletteOpen = useUiStore((s) => s.setPaletteOpen)
  const setWorkbenchTab = useWorkspaceStore((s) => s.setWorkbenchTab)

  function openConversation() {
    setOpen(false)
    navigate('/')
  }

  function openTerminal() {
    setOpen(false)
    setWorkbenchTab('terminal')
    navigate('/#workbench')
  }

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger className="workspace-menu-trigger" type="button" aria-label="Open TextQL menu">
        <Wordmark loop />
        <CaretDown className="menu-caret size-3.5" weight="bold" aria-hidden />
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="workspace-menu-backdrop" />
        <Dialog.Content
          className="workspace-menu"
          aria-describedby={undefined}
          onKeyDownCapture={(e) => {
            if (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey)) setOpen(false)
          }}
          onCloseAutoFocus={(e) => {
            if (useUiStore.getState().paletteOpen) e.preventDefault()
          }}
        >
          <header className="workspace-menu-head">
            <Dialog.Title className="workspace-menu-title">Workspace menu</Dialog.Title>
            <Dialog.Close asChild>
              <Button size="icon-sm" variant="ghost" aria-label="Close menu"><X /></Button>
            </Dialog.Close>
          </header>
          <div className="workspace-menu-scroll">
            <nav className="workspace-menu-nav" aria-label="Main">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  className="workspace-menu-link"
                  onClick={() => setOpen(false)}
                >
                  <Icon className="menu-link-icon" weight="duotone" aria-hidden />
                  <span>{label}</span>
                  <ArrowUpRight className="menu-link-arrow" aria-hidden />
                </NavLink>
              ))}
            </nav>
            <div className="workspace-menu-section">
              <DatasourceSwitcher />
              <div className="workspace-menu-actions">
                <Button onClick={() => { void newChat().then(openConversation) }}><Plus /> New chat</Button>
                {terminalAllowed && <Button variant="outline" onClick={openTerminal}><TerminalWindow /> Terminal</Button>}
              </div>
            </div>
            <div className="workspace-menu-section menu-conversations">
              <h2 className="workspace-menu-label">Recent conversations</h2>
              <ThreadList onOpen={openConversation} />
            </div>
          </div>
          <footer className="workspace-menu-foot">
            <UserMenu />
            <HealthBadge />
            <Button
              variant="ghost"
              size="sm"
              className="menu-search"
              onClick={() => { setOpen(false); setPaletteOpen(true) }}
            >
              <MagnifyingGlass /> <span>Search</span> <Kbd>⌘K</Kbd>
            </Button>
          </footer>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
