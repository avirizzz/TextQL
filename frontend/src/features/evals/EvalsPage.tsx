import { FlaskConical, Loader2, Play, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, Page, PageHeader, Reveal } from '@/features/observability/Page'
import { useSessionStore } from '@/stores/session'
import { DifficultyChart } from './DifficultyChart'
import { EvalMetrics } from './EvalMetrics'
import { EvalQuestionsTable } from './EvalQuestionsTable'
import { useEvals } from './useEvals'
import './evals.css'
import '@/features/observability/observability.css'

export function EvalsPage() {
  const isAdmin = useSessionStore((s) => s.user?.role === 'admin')
  const { query, report, running, start } = useEvals()

  const runButton = isAdmin && (
    <Button onClick={start} disabled={running}>
      {running ? <Loader2 className="animate-spin" /> : <Play />} {running ? 'Running evals' : 'Run evals'}
    </Button>
  )

  return (
    <Page label="Evals">
      <PageHeader
        icon={FlaskConical}
        eyebrow="benchmark"
        title="Evals"
        description="Gold-SQL benchmark: does the agent return the same result set as the reference query, using the right tables, without inventing any?"
        actions={runButton}
      />
      {query.isLoading ? (
        <div className="stat-grid">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-24 rounded-xl" />)}</div>
      ) : query.isError ? (
        <EmptyState icon={FlaskConical} title="Could not load the eval report">
          <Button size="sm" variant="outline" className="mt-2" onClick={() => void query.refetch()}><RefreshCw /> Try again</Button>
        </EmptyState>
      ) : !report ? (
        <EmptyState icon={FlaskConical} title="No eval report yet">
          {isAdmin
            ? 'Press "Run evals" to score the agent against the benchmark questions.'
            : 'An administrator needs to run the benchmark first.'}
        </EmptyState>
      ) : (
        <>
          <EvalMetrics report={report} />
          <Reveal i={2}><DifficultyChart rows={report.difficulty} /></Reveal>
          {report.questions.length > 0 && <Reveal i={3}><EvalQuestionsTable questions={report.questions} /></Reveal>}
        </>
      )}
    </Page>
  )
}
