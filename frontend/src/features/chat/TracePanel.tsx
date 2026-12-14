import { GitBranch } from '@phosphor-icons/react'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useChatStore } from '@/stores/chat'
import { derive } from './derive'
import { fmtCost, fmtMs } from './format'
import { Checkpoints } from './trace/Checkpoints'
import { EventLog } from './trace/EventLog'
import { ModelCalls } from './trace/ModelCalls'
import { useDisplayRun } from './trace/useDisplayRun'
import { Waterfall } from './trace/Waterfall'
import './run/run.css'
import './trace/trace.css'

/** Workbench tab: waterfall, event log, model calls and checkpoints of the active run (read-only). */
export function TracePanel() {
  const run = useDisplayRun()
  const archiveSize = useChatStore((s) => Object.keys(s.archive).length)

  if (!run || !run.events.length) {
    return (
      <section className="trace panel" aria-label="Agent trace">
        <div className="trace-blank">
          <GitBranch className="size-8 text-primary" />
          <h2 className="accent-gradient-text text-lg font-semibold">Agent trace</h2>
          <p className="max-w-sm text-sm text-muted-foreground">
            Ask a question and every node, tool call and retry of the run appears here.
          </p>
          <div className="trace-blank-cp"><Checkpoints refreshKey={archiveSize} /></div>
        </div>
      </section>
    )
  }
  const d = derive(run.events)
  const live = run.status === 'streaming'
  return (
    <section className="trace panel" aria-label="Agent trace">
      <header className="trace-head">
        <GitBranch className="size-4 text-primary" />
        <span className="eyebrow">Run</span>
        <span className="mono trace-run">{run.runId ?? '…'}</span>
        {live && <span className="status-dot" data-status="ok" data-pulse="true" />}
        <span className="grow" />
        <span className="chip num">{run.events.length} events</span>
        <span className="chip num">{fmtMs(d.usage?.latency_ms)}</span>
        <span className="chip num">{fmtCost(d.usage?.cost_usd)}</span>
      </header>
      <Tabs defaultValue="timeline" className="trace-tabs">
        <TabsList className="trace-tablist">
          <TabsTrigger value="timeline">Timeline</TabsTrigger>
          <TabsTrigger value="models">Models</TabsTrigger>
          <TabsTrigger value="checkpoints">Checkpoints</TabsTrigger>
        </TabsList>
        <TabsContent value="timeline" className="trace-body">
          <h3 className="eyebrow">Node waterfall</h3>
          <Waterfall nodes={d.nodes} times={run.times} />
          <h3 className="eyebrow">Event log</h3>
          <EventLog events={run.events} times={run.times} />
        </TabsContent>
        <TabsContent value="models" className="trace-body"><ModelCalls usage={d.usage} /></TabsContent>
        <TabsContent value="checkpoints" className="trace-body"><Checkpoints refreshKey={archiveSize} /></TabsContent>
      </Tabs>
    </section>
  )
}
