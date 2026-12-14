import { useState } from 'react'
import { Check, Copy, Key, ShieldCheck, X } from '@phosphor-icons/react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { SqlView } from '@/features/chat/CodeBlock'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { InterruptData } from '@/lib/types'
import { useChatStore } from '@/stores/chat'
import './enterprise.css'

export function ActionPasskeyCard({ data, id }: { data: InterruptData; id: string }) {
  const resume = useChatStore((s) => s.resume)
  const issue = useMutation({ mutationFn: () => api.actionPasskey(id) })
  const [key, setKey] = useState('')
  const [message, setMessage] = useState('')
  const [applying, setApplying] = useState(false)
  const submit = async (approved: boolean) => {
    if (applying) return
    setApplying(true)
    setKey('')
    try {
      await resume(approved ? { approved, passkey: key.trim() } : { approved })
    } catch (e) {
      setMessage(errorMessage(e))
    } finally {
      setApplying(false)
    }
  }
  return (
    <form className="intr-card enterprise-approval" aria-label="Approve operation"
      onSubmit={(e) => { e.preventDefault(); if (key.trim()) void submit(true) }}>
      <div className="enterprise-approval-top"><ShieldCheck /> <strong>{data.channel === 'terminal' ? 'Terminal operation' : 'Database change'}</strong>
        <span>Approval required</span>
      </div>
      {(data.message || data.reason) && <p>{data.message ?? data.reason}</p>}
      {data.changes?.length ? (
        <ul className="intr-changes" aria-label="What will change">
          {data.changes.map((c, i) => <li key={i} data-bad={c.destructive || undefined}>{c.summary}</li>)}
        </ul>
      ) : null}
      {data.sql && <SqlView sql={data.sql} />}
      <div className="enterprise-approval-key">
        <Button type="button" variant="outline" size="sm" disabled={issue.isPending}
          onClick={() => { setMessage(''); setKey(''); issue.mutate() }}><Key /> Issue one-time passkey</Button>
        {issue.data && <Button type="button" size="sm" variant="ghost" onClick={async () => {
          try { await navigator.clipboard.writeText(issue.data.passkey); setMessage('Passkey copied.') }
          catch { setMessage('Clipboard unavailable. Reveal to copy.') }
        }}><Copy /> Copy</Button>}
      </div>
      {issue.data && <details className="enterprise-once" key={issue.data.passkey}>
        <summary>Reveal passkey · expires in up to {Math.ceil(issue.data.expires_in / 60)} min</summary>
        <code className="enterprise-code">{issue.data.passkey}</code>
      </details>}
      <label className="enterprise-action-field">One-time passkey
        <Input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} />
      </label>
      {issue.error && <p role="alert" className="enterprise-error">{errorMessage(issue.error)}</p>}
      {message && <span role="status">{message}</span>}
      <div className="intr-actions">
        <Button type="button" size="sm" variant="ghost" disabled={applying} onClick={() => void submit(false)}><X /> Reject</Button>
        <Button type="submit" size="sm" disabled={applying || !key.trim()}><Check /> Approve and run</Button>
      </div>
    </form>
  )
}
