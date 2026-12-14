export type SocketStatus = 'connecting' | 'connected' | 'disconnected'
export interface ServerMsg {
  type: 'output' | 'prompt' | 'exit'
  data?: string
  datasource?: string | null
}
interface Callbacks {
  status: (s: SocketStatus) => void
  message: (m: ServerMsg) => void
  open: () => void
}

// Policy / auth failures: reconnecting would only repeat the rejection.
const FATAL = new Set([1008, 4401, 4403])
const PING_MS = 25_000
const MAX_BACKOFF_MS = 15_000
const MAX_RECONNECT_ATTEMPTS = 5

/** WebSocket to /ws/terminal with ping keep-alive and exponential-backoff reconnect. */
export class ShellSocket {
  private ws: WebSocket | null = null
  private ds: string | null = null
  private ping: number | undefined
  private retry: number | undefined
  private attempts = 0
  private stopped = true

  private cb: Callbacks

  constructor(cb: Callbacks) {
    this.cb = cb
  }

  connect(ds: string | null) {
    this.ds = ds
    this.attempts = 0
    this.stopped = false
    this.open()
  }

  reconnect() {
    this.connect(this.ds)
  }

  send(payload: object): boolean {
    if (this.ws?.readyState !== WebSocket.OPEN) return false
    this.ws.send(JSON.stringify(payload))
    return true
  }

  /** Stop auto-reconnect (server sent exit). */
  stop() {
    this.stopped = true
  }

  dispose() {
    this.stopped = true
    this.teardown()
  }

  private teardown() {
    window.clearInterval(this.ping)
    window.clearTimeout(this.retry)
    const ws = this.ws
    this.ws = null
    if (ws) {
      ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null
      ws.close()
    }
  }

  private open() {
    this.teardown()
    this.cb.status('connecting')
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const query = this.ds ? `?ds=${encodeURIComponent(this.ds)}` : ''
    const ws = new WebSocket(`${proto}://${location.host}/ws/terminal${query}`)
    this.ws = ws
    ws.onopen = () => {
      this.cb.status('connected')
      this.cb.open()
      this.ping = window.setInterval(() => this.send({ type: 'ping' }), PING_MS)
    }
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(String(ev.data)) as ServerMsg
        if (msg.type === 'prompt') this.attempts = 0
        this.cb.message(msg)
      } catch {
        /* ignore malformed frame */
      }
    }
    ws.onclose = (ev) => {
      if (this.ws !== ws) return
      window.clearInterval(this.ping)
      this.cb.status('disconnected')
      if (this.stopped) return
      if (FATAL.has(ev.code) || ev.code === 1003 || ev.code === 1009 || this.attempts >= MAX_RECONNECT_ATTEMPTS) {
        this.cb.message({ type: 'output', data: `\r\n${ev.reason || 'Cannot open the terminal. Use Reconnect to try again.'}\r\n` })
        return
      }
      const delay = Math.min(MAX_BACKOFF_MS, 1000 * 2 ** this.attempts++)
      this.retry = window.setTimeout(() => this.open(), delay)
    }
  }
}
