// Popover body: first 3 rows of a table via GET /datasources/{id}/tables/{t}/sample.
import { useQuery } from '@tanstack/react-query'
import { SpinnerGap } from '@phosphor-icons/react'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'

export function SampleRows({ dsId, table }: { dsId: string; table: string }) {
  const q = useQuery({ queryKey: ['sample', dsId, table], queryFn: () => api.sample(dsId, table), staleTime: 60_000 })
  if (q.isPending) return <p className="er-sample-msg"><SpinnerGap className="animate-spin" />Loading sample…</p>
  if (q.isError) return <p className="er-sample-msg" data-tone="error">{errorMessage(q.error)}</p>
  const r = q.data
  return (
    <div className="er-sample">
      <table>
        <thead><tr>{r.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {r.rows.slice(0, 3).map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td key={j} data-num={typeof v === 'number' || undefined}>
                  {v === null ? <i>NULL</i> : String(v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
