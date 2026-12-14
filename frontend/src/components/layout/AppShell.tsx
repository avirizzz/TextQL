import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router'
import { toast } from 'sonner'
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { errorMessage } from '@/lib/http'
import { useChatStore } from '@/stores/chat'
import { useUiStore } from '@/stores/ui'
import { useWorkspaceStore } from '@/stores/workspace'
import { CommandPalette } from './CommandPalette'
import { ErrorBoundary } from './ErrorBoundary'
import { NavRail } from './NavRail'
import { Sidebar } from './Sidebar'
import { useCompactWorkspace } from './useCompactWorkspace'
import './layout.css'

/** Authenticated layout: nav rail, collapsible sidebar (workspace only) and routed content. */
export function AppShell() {
  const onWorkspace = useLocation().pathname === '/'
  const sidebarOpen = useUiStore((s) => s.sidebarOpen)
  const compact = useCompactWorkspace()
  const [compactSidebar, setCompactSidebar] = useState(false)

  useEffect(() => {
    const { loadDatasources } = useWorkspaceStore.getState()
    const { loadThreads } = useChatStore.getState()
    Promise.all([loadDatasources(), loadThreads()]).catch((e) => toast.error(errorMessage(e)))
  }, [])

  return (
    <div className="app-shell">
      <NavRail openCompactSidebar={compact && onWorkspace ? () => setCompactSidebar(true) : undefined} />
      {!compact && onWorkspace && sidebarOpen && <Sidebar />}
      {compact && <Sheet open={onWorkspace && compactSidebar} onOpenChange={setCompactSidebar}>
        <SheetContent side="left" className="app-sidebar-sheet" showCloseButton={false} aria-describedby={undefined}
          onCloseAutoFocus={(e) => {
            e.preventDefault()
            document.getElementById('open-compact-sidebar')?.focus()
          }}>
          <SheetTitle className="sr-only">Conversations</SheetTitle>
          <Sidebar onClose={() => setCompactSidebar(false)} />
        </SheetContent>
      </Sheet>}
      <main className="app-main">
        <ErrorBoundary>
          <Outlet />
        </ErrorBoundary>
      </main>
      <CommandPalette />
    </div>
  )
}
