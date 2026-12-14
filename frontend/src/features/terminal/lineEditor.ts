import type { Terminal } from '@xterm/xterm'
import { complete } from './completion'
import { ANSI, ESC, isPrintable, KEY_MAP, printable } from './keys'

export interface EditorHooks {
  submit: (line: string) => void
  interrupt: () => void
  tables: () => string[]
  historyChanged: (lines: string[]) => void
}

/** Local line editor: the server only ever sees whole lines. */
export class LineEditor {
  buffer = ''
  cursor = 0
  active = false
  private promptTail = ''
  private promptW = 0
  private hIdx: number
  private draft = ''
  private tabs = 0
  private queued: string[] = []
  private tail = ''
  private term: Terminal
  private hooks: EditorHooks
  private history: string[]
  constructor(term: Terminal, hooks: EditorHooks, history: string[]) {
    this.term = term
    this.hooks = hooks
    this.history = history
    this.hIdx = history.length
  }

  /** Server sent a prompt: show it and start accepting input (or flush pasted lines). */
  showPrompt(prompt: string) {
    this.term.write(prompt)
    this.promptTail = prompt.slice(prompt.lastIndexOf('\n') + 1)
    this.promptW = this.promptTail.replace(ANSI, '').length
    this.buffer = ''
    this.cursor = 0
    this.hIdx = this.history.length
    this.active = true
    const next = this.queued.shift()
    if (next !== undefined) {
      this.insert(next)
      this.enter()
    } else if (this.tail) {
      this.insert(this.tail)
      this.tail = ''
    }
  }

  reset() {
    this.active = false
    this.buffer = ''
    this.cursor = 0
    this.queued = []
    this.tail = ''
  }

  /** Print text above the current input line (agent replay), then redraw it. */
  printAbove(text: string) {
    if (!this.active) return void this.term.write(text)
    const up = this.row(this.cursor)
    this.term.write(`${up ? `${ESC}[${up}A` : ''}\r${ESC}[J${text}${this.promptTail}`)
    this.paint()
  }

  /** Type a line above the prompt character by character (agent-driven commands), then restore the prompt. */
  async typeAbove(prefix: string, text: string): Promise<void> {
    const up = this.active ? this.row(this.cursor) : 0
    this.term.write(`${up ? `${ESC}[${up}A` : ''}\r${ESC}[J${prefix}`)
    const delay = Math.min(28, 1400 / Math.max(1, text.length))  // long SQL still types in ~1.5s
    for (const ch of text) {
      this.term.write(ch === '\n' ? '\r\n  ' : ch)
      await new Promise((r) => window.setTimeout(r, delay))
    }
    this.term.write('\r\n')
    if (this.active) {
      this.term.write(this.promptTail)
      this.paint()
    }
  }

  redrawAll() {
    this.term.write(`${ESC}[2J${ESC}[3J${ESC}[H`)
    if (this.active) {
      this.term.write(this.promptTail)
      this.paint()
    }
  }

  handleData(data: string) {
    if (!this.active) return this.typeAhead(data)
    if (data.startsWith(ESC)) return this.escape(data)
    if (data.length === 1) return this.key(data)
    // paste / fast input: split by newline, each completed line is submitted in order
    const parts = data.split(/\r\n|\r|\n/)
    parts.forEach((p, i) => {
      if (!this.active) return this.typeAhead(i ? `\r${p}` : p)
      this.insert(p)
      if (i < parts.length - 1) this.enter()
    })
  }

  private typeAhead(data: string) {
    if (data === '\x03') return this.ctrlC()
    for (const part of data.split(/(\r\n|\r|\n)/)) {
      if (/^[\r\n]+$/.test(part)) {
        this.queued.push(this.tail)
        this.tail = ''
      } else this.tail += printable(part)
    }
  }

  private key(c: string) {
    if (c !== '\t') this.tabs = 0
    switch (c) {
      case '\r': return this.enter()
      case '\x7f': case '\b': return this.backspace()
      case '\x03': return this.ctrlC()
      case '\x0c': return this.redrawAll()
      case '\t': return this.tab()
      case '\x01': return this.moveTo(0)
      case '\x05': return this.moveTo(this.buffer.length)
      case '\x15': return this.setBuffer(this.buffer.slice(this.cursor), 0)
      case '\x0b': return this.setBuffer(this.buffer.slice(0, this.cursor), this.cursor)
      case '\x17': return this.killWord()
      case '\x04': return this.buffer ? this.del() : this.submitNow('exit')
      default: if (isPrintable(c)) this.insert(c)
    }
  }

  private escape(seq: string) {
    this.tabs = 0
    const act = KEY_MAP[seq.slice(1)]
    if (act === 'up') this.historyStep(-1)
    else if (act === 'down') this.historyStep(1)
    else if (act === 'right') this.moveTo(this.cursor + 1)
    else if (act === 'left') this.moveTo(this.cursor - 1)
    else if (act === 'home') this.moveTo(0)
    else if (act === 'end') this.moveTo(this.buffer.length)
    else if (act === 'del') this.del()
    else if (act === 'wordL') this.moveTo(this.wordStart())
    else if (act === 'wordR') this.moveTo(this.wordEnd())
  }

  private row(idx: number) {
    return Math.floor((this.promptW + idx) / this.term.cols)
  }
  private col(idx: number) {
    return (this.promptW + idx) % this.term.cols
  }
  private move(from: number, to: number): string {
    const dr = this.row(to) - this.row(from)
    const dc = this.col(to) - this.col(from)
    return (dr < 0 ? `${ESC}[${-dr}A` : dr > 0 ? `${ESC}[${dr}B` : '') +
      (dc < 0 ? `${ESC}[${-dc}D` : dc > 0 ? `${ESC}[${dc}C` : '')
  }
  /** Write the buffer from the input start and park the cursor. */
  private paint() {
    const len = this.buffer.length
    this.term.write(this.buffer + (len > 0 && this.col(len) === 0 ? ' \b' : '') + this.move(len, this.cursor))
  }
  private redraw(oldCursor: number) {
    const up = this.row(oldCursor)
    const right = this.promptW % this.term.cols
    this.term.write(`${up ? `${ESC}[${up}A` : ''}\r${right ? `${ESC}[${right}C` : ''}${ESC}[J`)
    this.paint()
  }

  private setBuffer(text: string, cursor: number) {
    const old = this.cursor
    this.buffer = text
    this.cursor = Math.min(cursor, text.length)
    this.redraw(old)
  }
  private moveTo(idx: number) {
    const to = Math.max(0, Math.min(this.buffer.length, idx))
    this.term.write(this.move(this.cursor, to))
    this.cursor = to
  }
  private insert(raw: string) {
    const text = printable(raw)
    if (!text) return
    const atEnd = this.cursor === this.buffer.length
    const old = this.cursor
    this.buffer = this.buffer.slice(0, old) + text + this.buffer.slice(old)
    this.cursor = old + text.length
    if (!atEnd) return this.redraw(old)
    this.term.write(text + (this.col(this.cursor) === 0 ? ' \b' : ''))
  }
  private backspace() {
    if (!this.cursor) return
    const atEnd = this.cursor === this.buffer.length
    const old = this.cursor
    this.buffer = this.buffer.slice(0, old - 1) + this.buffer.slice(old)
    this.cursor = old - 1
    if (atEnd && this.col(old) !== 0) return void this.term.write('\b \b')
    this.redraw(old)
  }
  private del() {
    if (this.cursor >= this.buffer.length) return
    this.setBuffer(this.buffer.slice(0, this.cursor) + this.buffer.slice(this.cursor + 1), this.cursor)
  }
  private wordStart() {
    let i = this.cursor
    while (i > 0 && this.buffer[i - 1] === ' ') i--
    while (i > 0 && this.buffer[i - 1] !== ' ') i--
    return i
  }
  private wordEnd() {
    const m = /^\s*\S*/.exec(this.buffer.slice(this.cursor))
    return this.cursor + (m ? m[0].length : 0)
  }
  private killWord() {
    const s = this.wordStart()
    this.setBuffer(this.buffer.slice(0, s) + this.buffer.slice(this.cursor), s)
  }
  private historyStep(dir: -1 | 1) {
    const next = this.hIdx + dir
    if (next < 0 || next > this.history.length) return
    if (this.hIdx === this.history.length) this.draft = this.buffer
    this.hIdx = next
    const text = next === this.history.length ? this.draft : this.history[next]
    this.setBuffer(text, text.length)
  }
  private tab() {
    const c = complete(this.buffer, this.cursor, this.hooks.tables())
    if (!c) return
    const word = this.buffer.slice(c.start, this.cursor)
    if (c.text !== word) {
      const old = this.cursor
      this.buffer = this.buffer.slice(0, c.start) + c.text + this.buffer.slice(this.cursor)
      this.cursor = c.start + c.text.length
      this.tabs = 0
      return this.redraw(old)
    }
    if (++this.tabs < 2 || c.options.length < 2) return
    this.term.write(`\r\n${ESC}[2m${c.options.join('  ')}${ESC}[0m\r\n${this.promptTail}`)
    this.paint()
  }

  private enter() {
    const line = this.buffer
    this.term.write('\r\n')
    this.buffer = ''
    this.cursor = 0
    if (line.trim() && this.history[this.history.length - 1] !== line) {
      this.history.push(line)
      if (this.history.length > 200) this.history.shift()
      this.hooks.historyChanged(this.history)
    }
    this.submitNow(line)
  }
  private submitNow(line: string) {
    this.active = false
    this.hIdx = this.history.length
    this.hooks.submit(line)
  }
  private ctrlC() {
    this.term.write('^C\r\n')
    this.reset()
    this.hooks.interrupt()
  }
}
