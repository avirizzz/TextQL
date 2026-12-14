// Threads, messages and live agent runs (SSE). Events also drive the workspace store.
import { create } from 'zustand'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { streamEvents } from '@/lib/sse'
import type { AttachmentRef, ChatMessage, ResumePayload, Thread } from '@/lib/types'
import { EMPTY_RUN, newRun, reduceRun, syncWorkspace, type LiveRun } from './chat-events'
import { useWorkspaceStore } from './workspace'

interface ChatState {
  threads: Thread[]
  threadsLoading: boolean
  messagesByThread: Record<string, ChatMessage[]>
  /** Live run per thread id (trace, streaming text, interrupt, abort controller). */
  runs: Record<string, LiveRun>
  /** Finished runs by run id (events + timings), so past turns keep their trace in the chat. */
  archive: Record<string, LiveRun>

  loadThreads: () => Promise<void>
  createThread: (title?: string) => Promise<Thread>
  openThread: (id: string | null) => Promise<void>
  renameThread: (id: string, title: string) => Promise<void>
  deleteThread: (id: string) => Promise<void>
  send: (message: string, attachments?: AttachmentRef[]) => Promise<void>
  resume: (payload: ResumePayload) => Promise<void>
  cancel: () => Promise<void>
}

export const useChatStore = create<ChatState>((set, get) => {
  let openRequest = 0
  const patchRun = (tid: string, fn: (r: LiveRun) => LiveRun) =>
    set((s) => ({ runs: { ...s.runs, [tid]: fn(s.runs[tid] ?? EMPTY_RUN) } }))
  const pushMessage = (tid: string, m: ChatMessage) =>
    set((s) => ({ messagesByThread: { ...s.messagesByThread, [tid]: [...(s.messagesByThread[tid] ?? []), m] } }))

  /** Shared by send() and resume(): open the stream and fold events into the run. */
  async function stream(tid: string, path: string, body: unknown) {
    const abort = new AbortController()
    patchRun(tid, (r) => {
      const keep = r.status === 'interrupted'
      return { ...newRun(abort), events: keep ? r.events : [], times: keep ? r.times : [] }
    })
    await streamEvents(path, body, {
      signal: abort.signal,
      onEvent: (ev) => {
        patchRun(tid, (r) => reduceRun(r, ev))
        syncWorkspace(tid, ev)
        if (ev.type === 'done' || ev.type === 'interrupt') finishTurn(tid)
      },
      onError: (e) =>
        patchRun(tid, (r) => ({
          ...r, status: 'error', abort: null, error: { message: errorMessage(e), recoverable: false },
        })),
      onClose: () => {
        finishTurn(tid)
        patchRun(tid, (r) => ({ ...r, abort: null, status: r.status === 'streaming' ? 'idle' : r.status }))
      },
    })
  }

  /** Move the streamed answer into message history once (idempotent per run). */
  function finishTurn(tid: string) {
    const r = get().runs[tid]
    if (r?.runId) set((s) => ({ archive: { ...s.archive, [r.runId!]: { ...r, abort: null } } }))
    const text = r?.finalAnswer ?? r?.answerText
    if (!r || !text) return
    const msgs = get().messagesByThread[tid] ?? []
    const last = msgs[msgs.length - 1]
    if (last?.role === 'assistant' && last.meta?.run_id === (r.runId ?? '')) return
    pushMessage(tid, { role: 'assistant', content: text, meta: { run_id: r.runId ?? '' } })
    patchRun(tid, (x) => ({ ...x, answerText: '', finalAnswer: null }))
  }

  /** A run that ended without an answer (error, cancel) still needs a slot in history before the next turn. */
  function settlePrev(tid: string) {
    const r = get().runs[tid]
    if (!r?.runId || !r.events.length || r.status === 'streaming') return
    const has = (get().messagesByThread[tid] ?? []).some((m) => m.meta?.run_id === r.runId)
    if (has) return
    set((s) => ({ archive: { ...s.archive, [r.runId!]: { ...r, abort: null } } }))
    pushMessage(tid, { role: 'assistant', content: '', meta: { run_id: r.runId } })
  }

  return {
    threads: [],
    threadsLoading: false,
    messagesByThread: {},
    runs: {},
    archive: {},

    async loadThreads() {
      set({ threadsLoading: true })
      try {
        set({ threads: await api.threads() })
      } finally {
        set({ threadsLoading: false })
      }
    },

    async createThread(title) {
      const { activeDatasourceId: ds, datasourceRevision, activeThreadId } = useWorkspaceStore.getState()
      if (!ds) throw new Error('Select a datasource first')
      const t = await api.createThread(ds, title)
      set((s) => ({ threads: [t, ...s.threads], messagesByThread: { ...s.messagesByThread, [t.id]: [] } }))
      const current = useWorkspaceStore.getState()
      if (current.datasourceRevision === datasourceRevision && current.activeThreadId === activeThreadId) {
        ++openRequest
        current.setActiveDatasource(t.datasource_id, t.id)
        current.resetOutputs()
      }
      return t
    },

    async openThread(id) {
      const request = ++openRequest
      const ws = useWorkspaceStore.getState()
      if (!id) {
        ws.setActiveThread(null)
        ws.resetOutputs()
        return
      }
      const thread = get().threads.find((t) => t.id === id)
      if (thread && get().runs[id]?.status === 'streaming') {
        ws.setActiveDatasource(thread.datasource_id, id)
        ws.resetOutputs()
        return
      }
      const detail = await api.thread(id)
      if (request !== openRequest || useWorkspaceStore.getState().datasourceRevision !== ws.datasourceRevision) return
      ws.setActiveDatasource(detail.thread.datasource_id, id)
      ws.resetOutputs()
      set((s) => ({ messagesByThread: { ...s.messagesByThread, [id]: detail.messages } }))
      patchRun(id, (r) => ({
        ...r, status: detail.interrupt ? 'interrupted' : 'idle', pendingInterrupt: detail.interrupt,
      }))
    },

    async renameThread(id, title) {
      const t = await api.renameThread(id, title)
      set((s) => ({ threads: s.threads.map((x) => (x.id === id ? { ...x, ...t, title } : x)) }))
    },

    async deleteThread(id) {
      await api.deleteThread(id)
      get().runs[id]?.abort?.abort()
      set((s) => ({ threads: s.threads.filter((t) => t.id !== id) }))
      if (useWorkspaceStore.getState().activeThreadId === id) await get().openThread(null)
    },

    async send(message, attachments = []) {
      let tid = useWorkspaceStore.getState().activeThreadId
      if (!tid) tid = (await get().createThread(message.slice(0, 60))).id
      if (get().runs[tid]?.status === 'streaming') return
      settlePrev(tid)
      pushMessage(tid, { role: 'user', content: message, meta: attachments.length ? { attachments: attachments as never } : null })
      await stream(tid, `/threads/${tid}/messages`, { message, attachments })
      void get().loadThreads()
    },

    async resume(payload) {
      const tid = useWorkspaceStore.getState().activeThreadId
      if (!tid) return
      await stream(tid, `/threads/${tid}/resume`, { payload })
      void get().loadThreads()
    },

    async cancel() {
      const tid = useWorkspaceStore.getState().activeThreadId
      if (!tid) return
      get().runs[tid]?.abort?.abort()
      patchRun(tid, (r) => ({ ...r, status: 'idle', abort: null }))
      try {
        await api.cancelThread(tid)
      } catch {
        /* run may already be finished */
      }
    },
  }
})

/** Live run (events, streaming text, interrupt, status) of the active thread. */
export function useActiveRun(): LiveRun {
  const tid = useWorkspaceStore((s) => s.activeThreadId)
  return useChatStore((s) => s.runs[tid ?? ''] ?? EMPTY_RUN)
}
