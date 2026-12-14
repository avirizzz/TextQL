// User / system message bubble (assistant turns render through AssistantTurn).
import { FileText, Image, User } from '@phosphor-icons/react'
import type { AttachmentRef, ChatMessage } from '@/lib/types'
import { Markdown } from './Markdown'

export function MessageBubble({ m }: { m: ChatMessage }) {
  const atts = (Array.isArray(m.meta?.attachments) ? m.meta.attachments : []) as unknown as AttachmentRef[]
  if (m.role === 'user') {
    return (
      <article className="msg-user" aria-label="Your message">
        <div className="msg-user-stack">
          <span className="msg-user-label">You</span>
          <div className="msg-user-bubble">
            {atts.length > 0 && (
              <div className="msg-atts">
                {atts.map((a) => (
                  <span key={a.id} className="source-chip" title={a.name}>
                    {a.kind === 'image' ? <Image className="size-3" /> : <FileText className="size-3" />}
                    <span className="truncate">{a.name}</span>
                  </span>
                ))}
              </div>
            )}
            <p>{m.content}</p>
          </div>
        </div>
        <span className="msg-user-avatar" aria-hidden="true"><User className="size-3.5" weight="duotone" /></span>
      </article>
    )
  }
  return <div className="msg-system"><Markdown text={m.content} /></div>
}
