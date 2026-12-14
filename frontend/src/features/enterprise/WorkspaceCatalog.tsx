import { useState } from 'react'
import { Buildings, Database, Plus, TerminalWindow } from '@phosphor-icons/react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { EmptyState, Page, PageHeader } from '@/features/observability/Page'
import { NewWorkspaceDialog } from './NewWorkspaceDialog'
import type { SandboxInfo } from '@/lib/types'
import { useWorkspaceStore, type WorkbenchTab } from '@/stores/workspace'
import './enterprise.css'

export function WorkspaceCatalog({ entries, failed, retry }: { entries?: SandboxInfo[]; failed: boolean; retry: () => void }) {
  const navigate = useNavigate()
  const [creating, setCreating] = useState(false)
  const open = (entry: SandboxInfo, tab?: WorkbenchTab) => {
    const ws = useWorkspaceStore.getState()
    ws.setActiveDatasource(entry.id)
    if (tab) ws.setWorkbenchTab(tab)
    navigate(tab ? '/#workbench' : '/')
  }
  return (
    <Page label="Enterprise workspaces">
      <PageHeader icon={Buildings} eyebrow="Workspaces" title="Enterprise workspaces"
        description="Choose an operating environment for your next conversation or terminal session."
        actions={<Button onClick={() => setCreating(true)}><Plus /> New workspace</Button>} />
      <NewWorkspaceDialog open={creating} onOpenChange={setCreating} />
      {failed ? <EmptyState icon={Database} title="Could not load workspaces">
        <Button size="sm" variant="outline" className="mt-2" onClick={retry}>Retry</Button>
      </EmptyState> : !entries?.length ? <EmptyState icon={Database} title="Preparing workspaces" /> : (
        <div className="enterprise-catalog">
          {entries.map((entry) => (
            <article className="enterprise-workspace-card panel" key={entry.id}>
              <span className="enterprise-icon"><Database /></span>
              <h2>{entry.name}</h2>
              <p>{entry.template === 'workforce'
                ? 'Manage access requests, employee cases, and company assets with dedicated employee agents.'
                : entry.template === 'client_ops'
                  ? 'Monitor client accounts, investigate service incidents, and assign open work orders.'
                  : 'Created from your project requirements. Query it, change it, or open it in the terminal.'}</p>
              <span className="chip mono w-fit">{entry.tables} tables</span>
              <div className="enterprise-keyline">
                <Button onClick={() => open(entry)}>Open workspace</Button>
                <Button variant="outline" onClick={() => open(entry, 'terminal')}><TerminalWindow /> Terminal</Button>
              </div>
            </article>
          ))}
        </div>
      )}
    </Page>
  )
}
