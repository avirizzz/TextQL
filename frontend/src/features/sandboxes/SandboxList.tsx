import { Cube, Plus } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/features/observability/Page'
import type { SandboxInfo, TemplateInfo } from '@/lib/types'
import { SandboxCard, type SandboxAction } from './SandboxCard'

interface Props {
  sandboxes: SandboxInfo[] | undefined
  templates: TemplateInfo[] | undefined
  loading: boolean
  error: boolean
  onAction: (a: SandboxAction, sb: SandboxInfo) => void
  onCreate: () => void
  onRetry: () => void
}

export function SandboxList({ sandboxes, templates, loading, error, onAction, onCreate, onRetry }: Props) {
  const nameOf = (id: string) => templates?.find((t) => t.id === id)?.name ?? id
  return (
    <section aria-labelledby="mine-title">
      <div className="section-head">
        <h2 id="mine-title" className="section-title">Your sandboxes</h2>
        <span className="eyebrow">{sandboxes?.length ?? 0} total</span>
      </div>
      {loading ? (
        <div className="sbx-grid">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-44 rounded-sm" />)}</div>
      ) : error ? (
        <EmptyState icon={Cube} title="Could not load sandboxes">
          <Button size="sm" variant="outline" className="mt-2" onClick={onRetry}>Try again</Button>
        </EmptyState>
      ) : !sandboxes?.length ? (
        <EmptyState icon={Cube} title="No sandboxes yet">
          Create one from a template above, clone a connected database, or import a file.
          <div className="mt-3"><Button size="sm" onClick={onCreate}><Plus /> New sandbox</Button></div>
        </EmptyState>
      ) : (
        <div className="sbx-grid">
          {sandboxes.map((sb, i) => (
            <SandboxCard key={sb.id} sandbox={sb} index={i} templateName={nameOf(sb.template)} onAction={onAction} />
          ))}
        </div>
      )}
    </section>
  )
}
