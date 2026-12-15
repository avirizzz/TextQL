import { Check, Copy, Key, Trash } from '@phosphor-icons/react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { useCopy } from '@/features/chat/useCopy'
import { fmtDateTime } from '@/features/observability/format'
import { EmptyState } from '@/features/observability/Page'
import { useMcpInfo, useMcpTokens, useTokenActions } from './useMcp'

const TONE: Record<string, string> = { active: 'ok', expired: 'warn', revoked: 'bad' }
const DAYS = [7, 30, 90]

function Secret({ token }: { token: string }) {
  const { done, copy } = useCopy(token)
  return (
    <div className="mcp-secret" role="status">
      <p className="text-sm font-medium">Copy this token now. It is shown once and cannot be recovered.</p>
      <div className="flex items-center gap-2">
        <code className="mcp-code flex-1 break-all">{token}</code>
        <Button size="sm" variant="outline" onClick={() => void copy()}>{done ? <Check /> : <Copy />} Copy</Button>
      </div>
    </div>
  )
}

export function TokensPanel() {
  const q = useMcpTokens()
  const info = useMcpInfo().data
  const [name, setName] = useState('')
  const [days, setDays] = useState(30)
  const [secret, setSecret] = useState<string | null>(null)
  const { create, revoke } = useTokenActions(setSecret)
  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (name.trim()) create.mutate({ name: name.trim(), days }, { onSuccess: () => setName('') })
  }
  return (
    <div className="flex flex-col gap-4">
      <section className="mcp-card">
        <div className="mcp-card-head"><Key className="size-4" /><h3 className="text-sm font-semibold">Web chat access</h3></div>
        <p className="text-sm text-muted-foreground">
          Run <code>{info?.http.command ?? 'python -m app.mcp.http'}</code>, then tunnel it over HTTPS and give the client
          the tunnel URL ending in <code>/mcp</code> plus a token as <code>Authorization: Bearer …</code>. Access stays
          read-only; changes still wait for your approval. Local URL: <code>{info?.http.url}</code>
        </p>
        <form className="flex flex-wrap items-center gap-2" onSubmit={submit}>
          <Input className="max-w-64" placeholder="Token name, e.g. ChatGPT" value={name} maxLength={80}
            aria-label="Token name" onChange={(e) => setName(e.target.value)} />
          {DAYS.map((d) => (
            <Button key={d} type="button" size="sm" variant={d === days ? 'default' : 'outline'} onClick={() => setDays(d)}>
              {d}d
            </Button>
          ))}
          <Button type="submit" size="sm" disabled={!name.trim() || create.isPending}>Create token</Button>
        </form>
        {secret && <Secret token={secret} />}
      </section>
      {q.isLoading ? <Skeleton className="h-32 rounded-sm" /> : !q.data?.length ? (
        <EmptyState icon={Key} title="No tokens">Create a token to let a web chat app reach TextQL.</EmptyState>
      ) : (
        <ul className="mcp-list">
          {q.data.map((t) => (
            <li key={t.id} className="mcp-proposal">
              <div className="flex flex-wrap items-center gap-2">
                <span className="chip" data-tone={TONE[t.status]}>{t.status}</span>
                <span className="text-sm font-medium">{t.name}</span>
                <code className="text-xs text-muted-foreground">{t.prefix}…</code>
              </div>
              <p className="text-xs text-muted-foreground">
                created {fmtDateTime(t.created_at)} by {t.created_by} · expires {fmtDateTime(t.expires_at)} ·{' '}
                {t.last_used_at ? `last used ${fmtDateTime(t.last_used_at)}` : 'never used'}
              </p>
              {t.status === 'active' && (
                <div>
                  <Button size="sm" variant="outline" disabled={revoke.isPending} onClick={() => revoke.mutate(t.id)}>
                    <Trash /> Revoke
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
