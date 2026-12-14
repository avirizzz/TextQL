// Panel header: inline-rename thread title, link to DB Workspace, concise agent status.
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Cpu, Cube, Database, Lock, PencilSimple, TerminalWindow } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { cn } from '@/lib/utils'
import { useChatStore } from '@/stores/chat'
import { useWorkspaceStore } from '@/stores/workspace'

function Title() {
  const tid = useWorkspaceStore((s) => s.activeThreadId)
  const thread = useChatStore((s) => s.threads.find((t) => t.id === tid))
  const rename = useChatStore((s) => s.renameThread)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const title = thread?.title ?? 'New chat'

  const commit = async () => {
    setEditing(false)
    const next = draft.trim()
    if (!tid || !next || next === title) return
    try {
      await rename(tid, next)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  if (editing && tid) {
    return (
      <input
        autoFocus className="chat-title-input" value={draft} maxLength={120} aria-label="Thread title"
        onChange={(e) => setDraft(e.target.value)} onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') void commit()
          if (e.key === 'Escape') setEditing(false)
        }}
      />
    )
  }
  return (
    <button
      type="button" className="chat-title" disabled={!tid} title={tid ? 'Rename thread' : undefined}
      onClick={() => { setDraft(title); setEditing(true) }}
    >
      <span className="truncate">{title}</span>
      {tid && <PencilSimple className="chat-title-pen size-3" />}
    </button>
  )
}

export function ChatHeader() {
  const dsId = useWorkspaceStore((s) => s.activeDatasourceId)
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === dsId))
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 60_000 })
  const sandbox = ds?.kind === 'sandbox'
  const llm = health.data?.llm

  return (
    <header className="chat-header">
      <Title />
      <span className="grow" />
      {ds && (
        <Link to="/workspace" className={cn('pill hover:border-foreground/50', sandbox ? 'pill-violet' : 'pill-cyan')} title="Inspect database workspace">
          {sandbox ? <Cube className="size-3" /> : <Database className="size-3" />}
          <span className="truncate">{ds.name}</span>
          {sandbox ? <span className="pill-tag">sandbox</span> : <Lock className="size-3" />}
        </Link>
      )}
      {health.data && (
        <span
          className={cn('pill', llm ? 'pill-ok' : 'pill-warn')}
          title={llm ? 'LLM connected' : 'No LLM: suggestions only. Write SQL in the editor.'}
        >
          {llm ? <Cpu className="size-3" /> : <TerminalWindow className="size-3" />}
          {llm ? 'AI' : 'Manual'}
        </span>
      )}
    </header>
  )
}
