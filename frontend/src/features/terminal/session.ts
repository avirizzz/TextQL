import { FitAddon } from '@xterm/addon-fit'
import { WebLinksAddon } from '@xterm/addon-web-links'
import { Terminal } from '@xterm/xterm'
import '@xterm/xterm/css/xterm.css'
import { loadHistory, saveHistory } from './history'
import { LineEditor } from './lineEditor'
import { ShellSocket, type ServerMsg, type SocketStatus } from './shellSocket'
import { FONT_FAMILY, MAX_FONT, MIN_FONT, saveFontSize, termOptions } from './xtermTheme'

export interface SessionOptions {
  user: string
  fontSize: number
  tables: (ds: string | null) => string[]
  onDatasource: (ds: string | null) => void
  onStatus: (s: SocketStatus) => void
}

const DIM = '\x1b[2m'
const RESET = '\x1b[0m'

/** Owns xterm, the line editor and the socket; React only holds the container and status. */
export class TerminalSession {
  private term: Terminal
  private fitAddon = new FitAddon()
  private editor: LineEditor
  private socket: ShellSocket
  private observer: ResizeObserver
  private ds: string | null = null
  private shellDs: string | null = null
  private wasConnected = false

  private container: HTMLElement
  private opts: SessionOptions

  constructor(container: HTMLElement, opts: SessionOptions) {
    this.container = container
    this.opts = opts
    this.term = new Terminal(termOptions(opts.fontSize))
    this.term.loadAddon(this.fitAddon)
    this.term.loadAddon(new WebLinksAddon())
    this.term.open(container)
    this.term.attachCustomKeyEventHandler((e) => this.onKey(e))

    this.editor = new LineEditor(
      this.term,
      {
        submit: (line) => this.socket.send({ type: 'input', data: line }),
        interrupt: () => this.socket.send({ type: 'input', data: '\\r' }),
        tables: () => opts.tables(this.shellDs),
        historyChanged: (lines) => saveHistory(opts.user, lines),
      },
      loadHistory(opts.user),
    )
    this.socket = new ShellSocket({
      status: (s) => this.onStatus(s),
      message: (m) => this.onMessage(m),
      open: () => this.editor.reset(),
    })
    this.term.onData((d) => this.editor.handleData(d))

    this.observer = new ResizeObserver(() => this.fit())
    this.observer.observe(container)
    // Re-measure once the mono font has loaded so cell width is right.
    void document.fonts?.load(`${opts.fontSize}px ${FONT_FAMILY}`).then(() => this.fit())
    this.fit()
  }

  connect(ds: string | null) {
    if (this.ds && this.ds !== ds) this.term.reset()
    this.ds = ds
    this.setShellDatasource(null)
    this.socket.connect(ds)
  }

  reconnect() {
    this.term.write(`\r\n${DIM}[reconnecting]${RESET}\r\n`)
    this.socket.reconnect()
  }

  clear() {
    this.editor.redrawAll()
  }

  focus() {
    this.term.focus()
  }

  setFontSize(n: number) {
    const size = Math.max(MIN_FONT, Math.min(MAX_FONT, n))
    this.term.options.fontSize = size
    saveFontSize(size)
    this.fit()
    return size
  }

  async copyAll(): Promise<boolean> {
    const buf = this.term.buffer.active
    const lines: string[] = []
    for (let i = 0; i < buf.length; i++) lines.push(buf.getLine(i)?.translateToString(true) ?? '')
    try {
      await navigator.clipboard.writeText(lines.join('\n').trimEnd())
      return true
    } catch {
      return false
    }
  }

  private replaying: Promise<void> = Promise.resolve()

  /** The agent "types" its command at its own prompt, then the output appears (queued, one after another). */
  replayAgent(command: string, output?: string) {
    this.replaying = this.replaying.then(async () => {
      this.term.focus()
      await this.editor.typeAbove(`\x1b[1;35magent\x1b[0m\x1b[2m@textql\x1b[0m \x1b[36m$\x1b[0m `, command)
      if (output) this.editor.printAbove(`${DIM}${output.replace(/\r?\n/g, '\r\n')}${RESET}\r\n`)
    })
  }

  dispose() {
    this.observer.disconnect()
    this.socket.dispose()
    this.term.dispose()
  }

  private fit() {
    if (!this.container.clientWidth || !this.container.clientHeight) return
    try {
      this.fitAddon.fit()
    } catch {
      /* container not measurable yet */
    }
  }

  private setShellDatasource(ds: string | null) {
    this.shellDs = ds
    this.opts.onDatasource(ds)
  }

  private onStatus(s: SocketStatus) {
    this.opts.onStatus(s)
    if (s === 'connected') this.wasConnected = true
    else if (s === 'disconnected' && this.wasConnected) {
      this.wasConnected = false
      this.setShellDatasource(null)
      this.editor.reset()
      this.term.write(`\r\n${DIM}[connection lost]${RESET}\r\n`)
    }
  }

  private onMessage(m: ServerMsg) {
    if (m.type === 'output') this.term.write(m.data ?? '')
    else if (m.type === 'prompt') {
      this.setShellDatasource(m.datasource ?? null)
      this.editor.showPrompt(m.data ?? '')
    }
    else if (m.type === 'exit') {
      this.socket.stop()
      this.editor.reset()
      this.term.write(`\r\n${DIM}[session closed]${RESET}\r\n`)
    }
  }

  private onKey(e: KeyboardEvent): boolean {
    if (e.type !== 'keydown') return true
    // Esc releases focus so keyboard users are not trapped in the terminal.
    if (e.key === 'Escape') {
      this.term.blur()
      return false
    }
    // Ctrl+C with a selection copies instead of interrupting.
    if (e.ctrlKey && e.key === 'c' && this.term.hasSelection()) {
      void navigator.clipboard?.writeText(this.term.getSelection())
      this.term.clearSelection()
      return false
    }
    return true
  }
}
