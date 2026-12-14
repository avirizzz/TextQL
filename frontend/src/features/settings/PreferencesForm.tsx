import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowCounterClockwise, FloppyDisk, SpinnerGap } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { Dialect, UserPrefs } from '@/lib/types'
import { useSessionStore } from '@/stores/session'
import { useWorkspaceStore } from '@/stores/workspace'
import { Field } from './Field'

const MAX = 500
const NONE = '__none__'
const CHARTS: UserPrefs['chart_preference'][] = ['auto', 'bar', 'line', 'pie', 'table']
const DIALECTS: Dialect[] = ['sqlite', 'postgres', 'mysql']

/** Remount with `key` when the saved prefs change so the draft re-initialises. */
export function PreferencesForm({ initial }: { initial: UserPrefs }) {
  const qc = useQueryClient()
  const datasources = useWorkspaceStore((s) => s.datasources)
  const [draft, setDraft] = useState(initial)
  const dirty = JSON.stringify(draft) !== JSON.stringify(initial)
  const set = <K extends keyof UserPrefs>(k: K, v: UserPrefs[K]) => setDraft((d) => ({ ...d, [k]: v }))

  const save = useMutation({
    mutationFn: () => api.savePrefs(draft),
    onSuccess: (saved) => {
      qc.setQueryData(['prefs'], saved)
      useSessionStore.setState({ prefs: saved })
      toast.success('Preferences saved')
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  return (
    <form className="panel set-card" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
      <h2 className="section-title">Agent preferences</h2>
      <Field label="Answer detail" hint="How much explanation accompanies each answer.">
        {(id) => (
          <ToggleGroup id={id} type="single" variant="outline" value={draft.verbosity}
            onValueChange={(v) => v && set('verbosity', v as UserPrefs['verbosity'])} aria-label="Answer detail">
            {(['brief', 'normal', 'detailed'] as const).map((v) => <ToggleGroupItem key={v} value={v} className="px-3 capitalize">{v}</ToggleGroupItem>)}
          </ToggleGroup>
        )}
      </Field>
      <div className="set-row">
        <Field label="Chart preference">
          {(id) => (
            <Select value={draft.chart_preference} onValueChange={(v) => set('chart_preference', v as UserPrefs['chart_preference'])}>
              <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>{CHARTS.map((c) => <SelectItem key={c} value={c} className="capitalize">{c}</SelectItem>)}</SelectContent>
            </Select>
          )}
        </Field>
        <Field label="SQL dialect" hint="Used when transpiling queries.">
          {(id) => (
            <Select value={draft.dialect} onValueChange={(v) => set('dialect', v as Dialect)}>
              <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>{DIALECTS.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent>
            </Select>
          )}
        </Field>
      </div>
      <Field label="Default datasource" hint="Selected when you sign in.">
        {(id) => (
          <Select value={draft.default_datasource ?? NONE}
            onValueChange={(v) => set('default_datasource', v === NONE ? null : v)}>
            <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>No default</SelectItem>
              {datasources.map((d) => <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>)}
            </SelectContent>
          </Select>
        )}
      </Field>
      <div className="set-switch">
        <div>
          <p className="text-sm font-medium" id="trace-label">Show agent trace</p>
          <p className="set-hint">Display planning, retrieval and validation steps while the agent works.</p>
        </div>
        <Switch checked={draft.show_trace} onCheckedChange={(v) => set('show_trace', v)} aria-labelledby="trace-label" />
      </div>
      <Field label="Custom instructions" hint={<span className="num" data-over={draft.custom_instructions.length >= MAX}>{draft.custom_instructions.length}/{MAX}</span>}>
        {(id) => (
          <Textarea id={id} rows={4} maxLength={MAX} value={draft.custom_instructions}
            placeholder="e.g. Always use fiscal quarters and show revenue in EUR."
            onChange={(e) => set('custom_instructions', e.target.value.slice(0, MAX))} />
        )}
      </Field>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" disabled={!dirty} onClick={() => setDraft(initial)}><ArrowCounterClockwise /> Reset</Button>
        <Button type="submit" disabled={!dirty || save.isPending}>
          {save.isPending ? <SpinnerGap className="animate-spin" /> : <FloppyDisk />} Save changes
        </Button>
      </div>
    </form>
  )
}
