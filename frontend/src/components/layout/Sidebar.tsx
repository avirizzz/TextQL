import { Plus, SidebarSimple } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Kbd } from '@/components/ui/kbd'
import { useUiStore } from '@/stores/ui'
import { DatasourceSwitcher } from './DatasourceSwitcher'
import { HealthBadge } from './HealthBadge'
import { Wordmark } from './Logo'
import { ThreadList } from './ThreadList'
import { useNewChat } from './useNewChat'
import { UserMenu } from './UserMenu'

export function Sidebar() {
  const setOpen = useUiStore((s) => s.setSidebarOpen)
  const setPaletteOpen = useUiStore((s) => s.setPaletteOpen)
  const newChat = useNewChat()
  return (
    <aside className="app-sidebar" aria-label="Conversations sidebar">
      <div className="flex items-center justify-between px-3 pt-3">
        <Wordmark />
        <Button variant="ghost" size="icon-sm" aria-label="Collapse sidebar" onClick={() => setOpen(false)}>
          <SidebarSimple />
        </Button>
      </div>
      <div className="flex flex-col gap-3 p-3">
        <DatasourceSwitcher />
        <Button className="accent-gradient-bg justify-start" onClick={newChat}>
          <Plus /> New chat
        </Button>
        <button type="button" className="palette-hint" onClick={() => setPaletteOpen(true)}>
          Search commands <Kbd>⌘K</Kbd>
        </button>
      </div>
      <Separator />
      <ScrollArea className="min-h-0 flex-1"><ThreadList /></ScrollArea>
      <Separator />
      <div className="flex items-center justify-between gap-2 p-3">
        <UserMenu />
        <HealthBadge />
      </div>
    </aside>
  )
}
