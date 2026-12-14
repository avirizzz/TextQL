// Scrolling message list: history, archived turns, the live turn; auto-scroll that yields to the user.
import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { ArrowDown } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { errorMessage } from '@/lib/http'
import type { ChatMessage } from '@/lib/types'
import { useActiveRun, useChatStore } from '@/stores/chat'
import { useWorkspaceStore } from '@/stores/workspace'
import { EmptyState } from './EmptyState'
import { InterruptCard } from './interrupts/InterruptCard'
import { Markdown } from './Markdown'
import { MessageBubble } from './MessageBubble'
import { AssistantFrame } from './run/AssistantFrame'
import { AssistantTurn } from './run/AssistantTurn'
import { Feedback } from './run/Feedback'

const NEAR = 80
const EMPTY: ChatMessage[] = []

export function MessageList() {
  const tid = useWorkspaceStore((s) => s.activeThreadId)
  const messages = useChatStore((s) => s.messagesByThread[tid ?? ''] ?? EMPTY)
  const archive = useChatStore((s) => s.archive)
  const { send, cancel } = useChatStore()
  const run = useActiveRun()
  const box = useRef<HTMLDivElement>(null)
  const stuck = useRef(true)
  const [away, setAway] = useState(false)

  const ask = useCallback(async (q: string) => {
    try {
      if (useChatStore.getState().runs[tid ?? '']?.status === 'streaming') await cancel()
      await send(q)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }, [send, cancel, tid])
  const lastUser = [...messages].reverse().find((m) => m.role === 'user')
  const retry = lastUser ? () => void ask(lastUser.content) : undefined

  const streaming = run.status === 'streaming'
  const hasMsg = !!run.runId && messages.some((m) => m.meta?.run_id === run.runId)
  const showLive = streaming || (!hasMsg && (run.events.length > 0 || !!run.error || !!run.pendingInterrupt))

  const toBottom = useCallback((smooth = false) => {
    box.current?.scrollTo({ top: box.current.scrollHeight, behavior: smooth ? 'smooth' : 'auto' })
  }, [])
  const onScroll = () => {
    const el = box.current
    if (!el) return
    const near = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR
    stuck.current = near
    setAway(!near)
  }

  useLayoutEffect(() => {
    stuck.current = true
    toBottom()
  }, [tid, toBottom])
  useLayoutEffect(() => {
    if (stuck.current) toBottom()
  }, [messages.length, run.events.length, run.answerText, run.pendingInterrupt, toBottom])

  if (!messages.length && !showLive) return <div className="chat-scroll"><EmptyState onAsk={(q) => void ask(q)} /></div>

  return (
    <div className="chat-scroll-wrap">
      <div ref={box} className="chat-scroll" onScroll={onScroll} role="log" aria-live="polite" aria-label="Conversation">
        <div className="chat-col">
          {messages.map((m, i) => {
            if (m.role !== 'assistant') return <MessageBubble key={i} m={m} />
            const runId = typeof m.meta?.run_id === 'string' ? m.meta.run_id : null
            const arch = runId ? archive[runId] : undefined
            if (!arch) {
              return (
                <AssistantFrame key={i}>
                  <div className="turn-answer"><Markdown text={m.content} /></div>
                  {runId && <div className="turn-foot"><span className="grow" /><Feedback runId={runId} /></div>}
                </AssistantFrame>
              )
            }
            return <AssistantTurn key={i} events={arch.events} text={m.content} live={false} runId={runId} onAsk={ask} onRetry={retry} />
          })}
          {showLive && (
            <AssistantTurn
              events={run.events} text={run.answerText} live={streaming} runId={run.runId}
              interrupt={run.pendingInterrupt} error={run.error} onAsk={ask} onRetry={retry}
            />
          )}
          {!showLive && run.status === 'interrupted' && run.pendingInterrupt && (
            <AssistantFrame status={run.pendingInterrupt.kind === 'clarify' ? 'clarification' : 'approval'}>
              <InterruptCard data={run.pendingInterrupt} />
            </AssistantFrame>
          )}
        </div>
      </div>
      {away && (
        <button type="button" className="jump-latest" onClick={() => { stuck.current = true; setAway(false); toBottom(true) }}>
          <ArrowDown className="size-3.5" /> Jump to latest
        </button>
      )}
    </div>
  )
}
