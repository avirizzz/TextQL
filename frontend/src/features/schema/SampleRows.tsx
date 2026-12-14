// Popover body: bounded sample of a table via GET /datasources/{id}/tables/{t}/sample.
import { useQuery } from '@tanstack/react-query'
import { SpinnerGap } from '@phosphor-icons/react'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import './schema.css'

export function SampleRows({ dsId, table, limit = 3 }: { dsId: string; table: string; limit?: number }) {
  const q = useQuery({ queryKey: ['sample', dsId, table], queryFn: () => api.sample(dsId, table), staleTime: 60_000 })
  if (q.isPending) return <p className="er-sample-msg"><SpinnerGap className="animate-spin" />Loading sample…</p>
  if (q.isError) return <p className="er-sample-msg" data-tone="error">{errorMessage(q.error)}</p>
  const r = q.data
  if (!r.rows.length) return <p className="er-sample-msg">No rows to preview.</p>
  return (
    <div className="er-sample" role="region" aria-label={`Sample rows from ${table}`} tabIndex={0}>
      <table>
        <thead><tr>{r.columns.map((c, i) => <th key={i} scope="col">{c}</th>)}</tr></thead>
        <tbody>
          {r.rows.slice(0, limit).map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td key={j} title={v == null ? undefined : String(v)} data-num={typeof v === 'number' || undefined}>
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
