import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router'
import { toast } from 'sonner'
import { errorMessage } from '@/lib/http'
import { useChatStore } from '@/stores/chat'
import { useUiStore } from '@/stores/ui'
import { useWorkspaceStore } from '@/stores/workspace'
import { CommandPalette } from './CommandPalette'
import { ErrorBoundary } from './ErrorBoundary'
import { NavRail } from './NavRail'
import { Sidebar } from './Sidebar'
import './layout.css'

/** Authenticated layout: nav rail, collapsible sidebar (workspace only) and routed content. */
export function AppShell() {
  const onWorkspace = useLocation().pathname === '/'
  const sidebarOpen = useUiStore((s) => s.sidebarOpen)

  useEffect(() => {
    const { loadDatasources } = useWorkspaceStore.getState()
    const { loadThreads } = useChatStore.getState()
    Promise.all([loadDatasources(), loadThreads()]).catch((e) => toast.error(errorMessage(e)))
  }, [])

  return (
    <div className="app-shell">
      <NavRail />
      {onWorkspace && sidebarOpen && <Sidebar />}
      <main className="app-main">
        <ErrorBoundary>
          <Outlet />
        </ErrorBoundary>
      </main>
      <CommandPalette />
    </div>
  )
}
