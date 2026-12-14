import { Lock, PencilSimple } from '@phosphor-icons/react'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import type { Datasource } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'

export function KindBadge({ ds }: { ds: Datasource }) {
  const sandbox = ds.kind === 'sandbox'
  return (
    <Badge variant="outline" className="mono gap-1 px-1.5 text-[10px] font-normal">
      {sandbox ? <PencilSimple className="size-3 text-success" /> : <Lock className="size-3 text-muted-foreground" />}
      {sandbox ? 'writable' : 'read-only'}
    </Badge>
  )
}

export function DatasourceSwitcher() {
  const { datasources, activeDatasourceId, setActiveDatasource } = useWorkspaceStore()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor="ds-switch" className="eyebrow">Datasource</label>
      <Select value={activeDatasourceId ?? ''} onValueChange={setActiveDatasource}>
        <SelectTrigger id="ds-switch" className="w-full" aria-label="Datasource">
          <SelectValue placeholder="Select datasource" />
        </SelectTrigger>
        <SelectContent>
          {datasources.map((d) => (
            <SelectItem key={d.id} value={d.id}>
              <span className="flex items-center gap-2">
                {d.name} <KindBadge ds={d} />
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  )
}
