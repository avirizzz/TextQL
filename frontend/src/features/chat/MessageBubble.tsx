// User / system message bubble (assistant turns render through AssistantTurn).
import { FileText, Image } from '@phosphor-icons/react'
import type { AttachmentRef, ChatMessage } from '@/lib/types'
import { Markdown } from './Markdown'

export function MessageBubble({ m }: { m: ChatMessage }) {
  const atts = (Array.isArray(m.meta?.attachments) ? m.meta.attachments : []) as unknown as AttachmentRef[]
  if (m.role === 'user') {
    return (
      <div className="msg-user">
        <div className="msg-user-bubble">
          {atts.length > 0 && (
            <div className="msg-atts">
              {atts.map((a) => (
                <span key={a.id} className="source-chip">
                  {a.kind === 'image' ? <Image className="size-3" /> : <FileText className="size-3" />} {a.name}
                </span>
              ))}
            </div>
          )}
          <p>{m.content}</p>
        </div>
      </div>
    )
  }
  return <div className="msg-system"><Markdown text={m.content} /></div>
}
