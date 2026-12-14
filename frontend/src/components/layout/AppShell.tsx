import { useEffect } from 'react'
import { Outlet } from 'react-router'
import { toast } from 'sonner'
import { errorMessage } from '@/lib/http'
import { useChatStore } from '@/stores/chat'
import { useWorkspaceStore } from '@/stores/workspace'
import { CommandPalette } from './CommandPalette'
import { ErrorBoundary } from './ErrorBoundary'
import { WorkspaceMenu } from './WorkspaceMenu'
import './layout.css'

export function AppShell() {
  useEffect(() => {
    const { loadDatasources } = useWorkspaceStore.getState()
    const { loadThreads } = useChatStore.getState()
    Promise.all([loadDatasources(), loadThreads()]).catch((e) => toast.error(errorMessage(e)))
  }, [])

  return (
    <div className="app-shell">
      <header className="app-top"><WorkspaceMenu /></header>
      <main className="app-main">
        <ErrorBoundary>
          <Outlet />
        </ErrorBoundary>
      </main>
      <CommandPalette />
    </div>
  )
}
