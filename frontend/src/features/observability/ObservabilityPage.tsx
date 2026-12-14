import { useState } from 'react'
import { Activity } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useSessionStore } from '@/stores/session'
import { AuditPanel } from './AuditPanel'
import { BreakdownCards } from './BreakdownCards'
import { KpiGrid } from './KpiGrid'
import { EmptyState, Page, PageHeader, Reveal } from './Page'
import { RunsTable } from './RunsTable'
import { TimelineChart } from './TimelineChart'
import { useMetrics, useRuns, WINDOWS, type WindowValue } from './useObservability'
import './observability.css'

export function ObservabilityPage() {
  const isAdmin = useSessionStore((s) => s.user?.role === 'admin')
  const [win, setWin] = useState<WindowValue>('24h')
  const [auditAction, setAuditAction] = useState<string | null>(null)
  const hours = WINDOWS.find((w) => w.value === win)?.hours ?? 24
  const metrics = useMetrics(hours)
  const runs = useRuns()
  const m = metrics.data

  return (
    <Page label="Observability">
      <PageHeader
        icon={Activity}
        eyebrow="live telemetry"
        title="Observability"
        description="Latency, cost, success rate and every agent run, refreshed every 15 seconds."
        actions={
          <ToggleGroup type="single" variant="outline" value={win} aria-label="Time window"
            onValueChange={(v) => v && setWin(v as WindowValue)}>
            {WINDOWS.map((w) => <ToggleGroupItem key={w.value} value={w.value} className="px-3">{w.label}</ToggleGroupItem>)}
          </ToggleGroup>
        }
      />
      <Tabs defaultValue="overview" className="gap-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="runs">Recent runs</TabsTrigger>
          {isAdmin && <TabsTrigger value="audit">Audit log</TabsTrigger>}
        </TabsList>
        <TabsContent value="overview" className="flex flex-col gap-6">
          {metrics.isError ? (
            <EmptyState icon={Activity} title="Metrics unavailable">The backend did not return a summary. Retrying automatically.</EmptyState>
          ) : (
            <>
              <KpiGrid m={m} loading={metrics.isLoading} />
              <Reveal i={2}>
                {m ? <TimelineChart timeline={m.timeline} hours={hours} /> : <Skeleton className="h-72 rounded-xl" />}
              </Reveal>
              {m && <BreakdownCards m={m} />}
            </>
          )}
        </TabsContent>
        <TabsContent value="runs"><RunsTable runs={runs.data} loading={runs.isLoading} /></TabsContent>
        {isAdmin && (
          <TabsContent value="audit"><AuditPanel action={auditAction} onAction={setAuditAction} /></TabsContent>
        )}
      </Tabs>
    </Page>
  )
}
