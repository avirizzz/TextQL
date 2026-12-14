// Attachment chips under the composer: thumbnail for images, spinner while uploading, remove button.
import { FileSpreadsheet, FileText, Loader2, X } from 'lucide-react'
import type { Pending } from './useAttachments'

function Icon({ name }: { name: string }) {
  return /\.(csv|xlsx)$/i.test(name) ? <FileSpreadsheet className="size-4" /> : <FileText className="size-4" />
}

export function AttachmentChips({ items, onRemove }: { items: Pending[]; onRemove: (key: string) => void }) {
  if (!items.length) return null
  return (
    <ul className="att-list" aria-label="Attachments">
      {items.map((a) => (
        <li key={a.key} className="att-chip" data-busy={!a.ref}>
          <span className="att-thumb">
            {a.preview ? <img src={a.preview} alt="" /> : <Icon name={a.name} />}
            {!a.ref && <Loader2 className="att-spin size-4 animate-spin" />}
          </span>
          <span className="att-name">{a.name}</span>
          <button type="button" className="att-x" aria-label={`Remove ${a.name}`} onClick={() => onRemove(a.key)}>
            <X className="size-3" />
          </button>
        </li>
      ))}
    </ul>
  )
}
