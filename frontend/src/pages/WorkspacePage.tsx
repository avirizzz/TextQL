import { useState } from 'react'
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from '@/components/ui/resizable'
import { ErrorBoundary } from '@/components/layout/ErrorBoundary'
import { ChatPanel } from '@/features/chat/ChatPanel'
import { WorkbenchPanel } from '@/features/workbench/WorkbenchPanel'

/** Chat on the left, uncluttered Workbench (SQL / Results / Charts / Schema / Terminal / Trace) on the right. */
export default function WorkspacePage() {
  const [expanded, setExpanded] = useState(false)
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
        <ErrorBoundary label="Chat crashed"><ChatPanel /></ErrorBoundary>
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
