import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from '@/components/ui/resizable'
import { ErrorBoundary } from '@/components/layout/ErrorBoundary'
import { ChatPanel } from '@/features/chat/ChatPanel'
import { WorkbenchPanel } from '@/features/workbench/WorkbenchPanel'

/** Chat in the center, workbench (SQL / results / chart / schema / terminal / trace) on the right. */
export default function WorkspacePage() {
  return (
    <ResizablePanelGroup orientation="horizontal" className="h-full gap-0 p-2">
      <ResizablePanel defaultSize="42%" minSize="28%" id="chat">
        <ErrorBoundary label="Chat crashed"><ChatPanel /></ErrorBoundary>
      </ResizablePanel>
      <ResizableHandle className="resize-handle mx-1 rounded-full" aria-label="Resize chat and workbench" />
      <ResizablePanel defaultSize="58%" minSize="30%" id="workbench">
        <ErrorBoundary label="Workbench crashed"><WorkbenchPanel /></ErrorBoundary>
      </ResizablePanel>
    </ResizablePanelGroup>
  )
}
