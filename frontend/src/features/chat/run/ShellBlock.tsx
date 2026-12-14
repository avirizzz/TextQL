// Agent shell command rendered as a mini terminal window.
import type { ShellData } from '@/lib/types'

export function ShellBlock({ s }: { s: ShellData }) {
  return (
    <div className="shell-block" data-ok={s.ok !== false}>
      <div className="shell-bar">
        <span /><span /><span />
        <em className="eyebrow">shell</em>
      </div>
      <pre className="shell-body">
        <span className="shell-prompt">$ </span>{s.command}
        {s.output ? `\n${s.output}` : ''}
      </pre>
    </div>
  )
}
