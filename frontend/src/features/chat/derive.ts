// Fold an ordered event list into render-ready structures (pure).
import type {
  AgentEvent, AnswerData, ChartSpec, DoneData, ErrorData, InterruptData, PlanData, ResultData, ShellData, SqlData,
  TablesData, UsageData, ValidationData,
} from '@/lib/types'
import { chartOf } from '@/stores/chat-events'
import { nodeLabel } from './format'

export interface NodeStep {
  node: string
  label: string
  status: 'running' | 'done'
  ms?: number
  /** Index into the run's events where the node started. */
  at: number
}
export interface Attempt {
  attempt: number
  sql: SqlData
  validation?: ValidationData
  result?: ResultData
}
export interface Derived {
  nodes: NodeStep[]
  plan: PlanData | null
  tables: TablesData | null
  attempts: Attempt[]
  result: ResultData | null
  chart: ChartSpec | null
  shells: ShellData[]
  answer: AnswerData | null
  usage: UsageData | null
  error: ErrorData | null
  interrupt: InterruptData | null
  done: DoneData | null
}

export function derive(events: AgentEvent[]): Derived {
  const d: Derived = {
    nodes: [], plan: null, tables: null, attempts: [], result: null, chart: null, shells: [],
    answer: null, usage: null, error: null, interrupt: null, done: null,
  }
  const lastAttempt = (): Attempt => {
    if (!d.attempts.length) d.attempts.push({ attempt: 1, sql: { sql: '' } })
    return d.attempts[d.attempts.length - 1]
  }
  events.forEach((ev, i) => {
    switch (ev.type) {
      case 'node': {
        const { node, status, label, ms } = ev.data
        if (status === 'start') {
          d.nodes.push({ node, label: nodeLabel(node, label), status: 'running', at: i })
          break
        }
        const open = [...d.nodes].reverse().find((n) => n.node === node && n.status === 'running')
        if (open) Object.assign(open, { status: 'done', ms })
        else d.nodes.push({ node, label: nodeLabel(node, label), status: 'done', ms, at: i })
        break
      }
      case 'plan': d.plan = ev.data; break
      case 'tables': d.tables = ev.data; break
      case 'sql': d.attempts.push({ attempt: ev.data.attempt ?? d.attempts.length + 1, sql: ev.data }); break
      case 'validation': {
        const a = ev.data.attempt != null ? d.attempts.find((x) => x.attempt === ev.data.attempt) : undefined
        ;(a ?? lastAttempt()).validation = ev.data
        break
      }
      case 'result': lastAttempt().result = ev.data; d.result = ev.data; break
      case 'chart': d.chart = chartOf(ev.data); break
      case 'shell': d.shells.push(ev.data); break
      case 'answer': d.answer = ev.data; break
      case 'usage': d.usage = ev.data; break
      case 'error': d.error = ev.data; break
      case 'interrupt': d.interrupt = ev.data; break
      case 'done': d.done = ev.data; break
    }
  })
  return d
}
