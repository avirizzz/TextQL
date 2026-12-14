// The run the trace panel shows: the live run if it has events, else the latest archived run of the thread.
import type { ChatMessage } from '@/lib/types'
import { useActiveRun, useChatStore } from '@/stores/chat'
import type { LiveRun } from '@/stores/chat-events'
import { useWorkspaceStore } from '@/stores/workspace'

const EMPTY: ChatMessage[] = []

export function useDisplayRun(): LiveRun | null {
  const run = useActiveRun()
  const tid = useWorkspaceStore((s) => s.activeThreadId)
  const messages = useChatStore((s) => s.messagesByThread[tid ?? ''] ?? EMPTY)
  const archive = useChatStore((s) => s.archive)
  if (run.events.length) return run
  for (let i = messages.length - 1; i >= 0; i--) {
    const id = messages[i].meta?.run_id
    if (typeof id === 'string' && archive[id]) return archive[id]
  }
  return null
}
