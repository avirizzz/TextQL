import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { ChatsCircle, Code } from '@phosphor-icons/react'
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from '@/components/ui/resizable'
import { Button } from '@/components/ui/button'
import { useCompactWorkspace } from '@/components/layout/useCompactWorkspace'
import { ErrorBoundary } from '@/components/layout/ErrorBoundary'
import { ChatPanel } from '@/features/chat/ChatPanel'
import { WorkforceGate } from '@/features/enterprise/WorkforceGate'
import { WorkbenchPanel } from '@/features/workbench/WorkbenchPanel'
import './workspace.css'

function CompactWorkspace() {
  const showWorkbench = useLocation().hash === '#workbench'
  const navigate = useNavigate()
  return (
    <div className="compact-workspace">
      <nav aria-label="Workspace view" className="compact-workspace-nav">
        <Button variant={showWorkbench ? 'ghost' : 'outline'} size="sm"
          aria-pressed={!showWorkbench} onClick={() => navigate('/', { replace: true })}>
          <ChatsCircle /> Chat
        </Button>
        <Button variant={showWorkbench ? 'outline' : 'ghost'} size="sm"
          aria-pressed={showWorkbench} onClick={() => navigate('/#workbench', { replace: true })}>
          <Code /> Workbench
        </Button>
      </nav>
      <div className="compact-workspace-pane" hidden={showWorkbench} inert={showWorkbench}>
        <ErrorBoundary label="Chat crashed"><WorkforceGate><ChatPanel /></WorkforceGate></ErrorBoundary>
      </div>
      <div className="compact-workspace-pane" hidden={!showWorkbench} inert={!showWorkbench}>
        <ErrorBoundary label="Workbench crashed"><WorkbenchPanel /></ErrorBoundary>
      </div>
    </div>
  )
}

/** Chat on the left, uncluttered Workbench (SQL / Results / Charts / Schema / Terminal / Trace) on the right. */
export default function WorkspacePage() {
  const [expanded, setExpanded] = useState(false)
  const compact = useCompactWorkspace()
  if (compact) return <CompactWorkspace />
  if (expanded) {
    return (
      <div className="h-full w-full">
        <ErrorBoundary label="Workbench crashed">
          <WorkbenchPanel expanded onToggleExpand={() => setExpanded(false)} />
        </ErrorBoundary>
      </div>
    )
  }
  return (
    <ResizablePanelGroup orientation="horizontal" className="h-full gap-0 p-0">
      <ResizablePanel defaultSize="44%" minSize="30%" id="chat">
        <ErrorBoundary label="Chat crashed"><WorkforceGate><ChatPanel /></WorkforceGate></ErrorBoundary>
      </ResizablePanel>
      <ResizableHandle className="resize-handle" aria-label="Resize chat and workbench" />
      <ResizablePanel defaultSize="56%" minSize="32%" id="workbench">
        <ErrorBoundary label="Workbench crashed">
          <WorkbenchPanel expanded={false} onToggleExpand={() => setExpanded(true)} />
        </ErrorBoundary>
      </ResizablePanel>
    </ResizablePanelGroup>
  )
}
