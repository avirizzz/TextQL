// Empty chat: animated hero, six retail starter questions, sandbox hint.
import { useState } from 'react'
import { ArrowUpRight, Cube, Plus, Sparkle } from '@phosphor-icons/react'
import { Link } from 'react-router'
import DecryptedText from '@/components/fx/DecryptedText'
import { TextGenerateEffect } from '@/components/fx/text-generate-effect'
import { NewWorkspaceDialog } from '@/features/enterprise/NewWorkspaceDialog'
import { useWorkspaceStore } from '@/stores/workspace'
import { starters } from './starters'

export function EmptyState({ onAsk }: { onAsk: (q: string) => void }) {
  const [creating, setCreating] = useState(false)
  const datasource = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  const prompts = starters(datasource?.workspace_profile)
  return (
    <div className="empty">
      <div className="empty-hero">
        <span className="empty-badge">
          <Sparkle className="size-3" />
          <DecryptedText text="TEXTQL // ASK ANYTHING" animateOn="view" speed={45} maxIterations={14} sequential />
        </span>
        <TextGenerateEffect words={datasource ? `What should we work on in ${datasource.name}?` : 'What would you like to know about your data?'} className="empty-title" duration={0.6} />
        <p className="empty-sub">
          Ask a question, investigate an issue, or prepare a change for your approval.
        </p>
      </div>
      <div className="empty-grid">
        {prompts.map((s) => (
          <button key={s.q} type="button" className="starter" onClick={() => onAsk(s.q)}>
            <span className="starter-q">{s.q}</span>
            <ArrowUpRight className="starter-go size-3.5" />
          </button>
        ))}
      </div>
      <Link to="/settings/sandboxes" className="empty-hint">
        <Cube className="size-3.5" />
        <b>Browse enterprise workspaces</b>
        <ArrowUpRight className="size-3" />
      </Link>
      <button type="button" className="empty-hint" onClick={() => setCreating(true)}>
        <Plus className="size-3.5" />
        <b>Create a new workspace from your requirements</b>
      </button>
      <NewWorkspaceDialog open={creating} onOpenChange={setCreating} />
    </div>
  )
}
