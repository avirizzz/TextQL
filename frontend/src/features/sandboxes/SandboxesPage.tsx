import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { WorkspaceCatalog } from '@/features/enterprise/WorkspaceCatalog'
import { api } from '@/lib/api'
import { Page } from '@/features/observability/Page'
import type { SandboxInfo } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'
import { CloneDialog } from './CloneDialog'
import { CreateSandboxDialog } from './CreateSandboxDialog'
import { ImportDropzone } from './ImportDropzone'
import { type SandboxAction } from './SandboxCard'
import { DeleteDialog, RestoreDialog, SnapshotDialog } from './SandboxDialogs'
import { SandboxHero } from './SandboxHero'
import { SandboxList } from './SandboxList'
import { TemplateGallery } from './TemplateGallery'
import { useSandboxMutations, useSandboxQueries } from './useSandboxes'
import './sandboxes.css'

type Dialog =
  | { kind: 'create'; template?: string }
  | { kind: 'clone' }
  | { kind: 'snapshot' | 'restore' | 'delete'; sandbox: SandboxInfo }
  | null

export function SandboxesPage() {
  const navigate = useNavigate()
  const { templates, sandboxes } = useSandboxQueries()
  const health = useQuery({ queryKey: ['health'], queryFn: api.health })
  const mutations = useSandboxMutations()
  const [dialog, setDialog] = useState<Dialog>(null)
  const close = () => setDialog(null)

  const onAction = (a: SandboxAction, sb: SandboxInfo) => {
    if (a === 'open' || a === 'terminal') {
      const ws = useWorkspaceStore.getState()
      ws.setActiveDatasource(sb.id)
      if (a === 'terminal') ws.setWorkbenchTab('terminal')
      navigate('/')
    } else setDialog({ kind: a, sandbox: sb })
  }

  if (health.data?.enterprise) {
    return <WorkspaceCatalog entries={sandboxes.data} failed={sandboxes.isError} retry={() => void sandboxes.refetch()} />
  }
  return (
    <Page label="Sandboxes">
      <SandboxHero onCreate={() => setDialog({ kind: 'create' })} onClone={() => setDialog({ kind: 'clone' })} />
      <TemplateGallery
        templates={templates.data}
        loading={templates.isLoading}
        onPick={(id) => setDialog({ kind: 'create', template: id })}
      />
      <SandboxList
        sandboxes={sandboxes.data}
        templates={templates.data}
        loading={sandboxes.isLoading}
        error={sandboxes.isError}
        onAction={onAction}
        onCreate={() => setDialog({ kind: 'create' })}
        onRetry={() => void sandboxes.refetch()}
      />
      <ImportDropzone mutations={mutations} />

      {dialog?.kind === 'create' && (
        <CreateSandboxDialog open onOpenChange={(o) => !o && close()} templates={templates.data ?? []}
          initialTemplate={dialog.template} mutations={mutations} />
      )}
      {dialog?.kind === 'clone' && <CloneDialog open onOpenChange={(o) => !o && close()} mutations={mutations} />}
      {dialog?.kind === 'snapshot' && <SnapshotDialog sandbox={dialog.sandbox} mutations={mutations} onClose={close} />}
      {dialog?.kind === 'restore' && <RestoreDialog sandbox={dialog.sandbox} mutations={mutations} onClose={close} />}
      {dialog?.kind === 'delete' && <DeleteDialog sandbox={dialog.sandbox} mutations={mutations} onClose={close} />}
    </Page>
  )
}
