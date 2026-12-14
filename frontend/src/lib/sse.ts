// POST-based SSE using fetch-event-source; each frame is parsed into a typed AgentEvent.
import { fetchEventSource } from '@microsoft/fetch-event-source'
import { ApiError, csrfHeaders, detailOf, handleUnauthorized, buildUrl } from './http'
import type { AgentEvent, EventType } from './types'

const EVENT_TYPES = new Set<string>([
  'run_started', 'node', 'plan', 'token', 'tables', 'schema', 'sql', 'validation', 'result',
  'chart', 'shell', 'interrupt', 'answer', 'usage', 'error', 'done',
])

export interface StreamHandlers {
  onEvent: (e: AgentEvent) => void
  onError?: (e: Error) => void
  onClose?: () => void
  signal?: AbortSignal
}

class FatalStreamError extends Error {}

export function parseEvent(event: string, data: string): AgentEvent | null {
  if (!EVENT_TYPES.has(event)) return null
  let parsed: unknown = {}
  if (data) {
    try {
      parsed = JSON.parse(data)
    } catch {
      parsed = { text: data }
    }
  }
  return { type: event as EventType, data: (parsed ?? {}) as never } as AgentEvent
}

/** Resolves when the stream ends. Never retries; 4xx/5xx raise ApiError via onError. */
export async function streamEvents(path: string, body: unknown, h: StreamHandlers): Promise<void> {
  try {
    await fetchEventSource(buildUrl(path), {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream', ...csrfHeaders('POST') },
      body: JSON.stringify(body ?? {}),
      signal: h.signal,
      openWhenHidden: true,
      async onopen(res) {
        if (res.ok && res.headers.get('content-type')?.includes('text/event-stream')) return
        const data = await res.json().catch(() => undefined)
        handleUnauthorized(res.status)
        throw new ApiError(res.status, detailOf(data))
      },
      onmessage(msg) {
        const ev = parseEvent(msg.event, msg.data)
        if (ev) h.onEvent(ev)
      },
      onerror(err) {
        // rethrow to stop fetch-event-source's automatic retry
        throw err instanceof Error ? err : new FatalStreamError(String(err))
      },
    })
    h.onClose?.()
  } catch (e) {
    if (h.signal?.aborted) return h.onClose?.()
    h.onError?.(e instanceof Error ? e : new Error(String(e)))
  }
}
