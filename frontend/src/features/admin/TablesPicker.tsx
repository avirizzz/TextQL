import { useState } from 'react'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'

interface Props {
  tables: string[]
  /** null means unrestricted. */
  value: string[] | null
  onChange: (v: string[] | null) => void
  loading?: boolean
}

export function TablesPicker({ tables, value, onChange, loading }: Props) {
  const [q, setQ] = useState('')
  const all = value === null
  const toggle = (t: string) => onChange(value!.includes(t) ? value!.filter((x) => x !== t) : [...value!, t])
  const shown = tables.filter((t) => t.toLowerCase().includes(q.toLowerCase()))
  return (
    <div className="adm-field">
      <div className="flex items-center justify-between gap-3">
        <Label htmlFor="adm-all">Allowed tables</Label>
        <label className="flex items-center gap-2 text-xs text-muted-foreground">
          All tables
          <Switch id="adm-all" checked={all} onCheckedChange={(v) => onChange(v ? null : [])} />
        </label>
      </div>
      {all ? (
        <p className="text-xs text-muted-foreground">This user can query every table the role permits.</p>
      ) : (
        <>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter tables" aria-label="Filter tables" />
          <div className="adm-tables" role="group" aria-label="Allowed tables">
            {loading && <span className="text-xs text-muted-foreground">Loading schema...</span>}
            {shown.map((t) => (
              <button key={t} type="button" className="adm-table-chip" aria-pressed={value.includes(t)} onClick={() => toggle(t)}>
                {t}
              </button>
            ))}
            {!loading && !shown.length && <span className="text-xs text-muted-foreground">No tables match.</span>}
          </div>
          <p className="text-xs text-muted-foreground">{value.length} selected</p>
        </>
      )}
    </div>
  )
}
