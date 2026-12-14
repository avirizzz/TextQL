// Empty chat: animated hero, six retail starter questions, sandbox hint.
import { ArrowUpRight, Cube, Sparkle } from '@phosphor-icons/react'
import { Link } from 'react-router'
import DecryptedText from '@/components/fx/DecryptedText'
import { TextGenerateEffect } from '@/components/fx/text-generate-effect'
import { STARTERS } from './starters'

export function EmptyState({ onAsk }: { onAsk: (q: string) => void }) {
  return (
    <div className="empty">
      <div className="empty-hero">
        <span className="empty-badge">
          <Sparkle className="size-3" />
          <DecryptedText text="TEXTQL // ASK ANYTHING" animateOn="view" speed={45} maxIterations={14} sequential />
        </span>
        <TextGenerateEffect words="What would you like to know about your data?" className="empty-title" duration={0.6} />
        <p className="empty-sub">
          Plain English in, verified read-only SQL out, with every step of the agent shown.
        </p>
      </div>
      <div className="empty-grid">
        {STARTERS.map((s) => (
          <button key={s.q} type="button" className="starter" onClick={() => onAsk(s.q)}>
            <span className="starter-n num">{s.icon}</span>
            <span className="starter-q">{s.q}</span>
            <ArrowUpRight className="starter-go size-3.5" />
          </button>
        ))}
      </div>
      <Link to="/settings/sandboxes" className="empty-hint">
        <Cube className="size-3.5" />
        Want to experiment with writes? <b>Try a sandbox</b>
        <ArrowUpRight className="size-3" />
      </Link>
    </div>
  )
}
