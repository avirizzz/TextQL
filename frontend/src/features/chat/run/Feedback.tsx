// Thumbs up/down on a finished answer; thumbs-down opens a comment popover.
import { useState } from 'react'
import { ThumbsDown, ThumbsUp } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { cn } from '@/lib/utils'

export function Feedback({ runId }: { runId: string }) {
  const [rating, setRating] = useState<'up' | 'down' | null>(null)
  const [comment, setComment] = useState('')
  const [open, setOpen] = useState(false)

  const submit = async (r: 'up' | 'down', text?: string) => {
    try {
      await api.feedback(runId, r, text?.trim() || undefined)
      setRating(r)
      setOpen(false)
      toast.success('Saved — TextQL will learn from this')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="feedback">
      <button
        type="button" aria-label="Good answer" aria-pressed={rating === 'up'}
        className={cn('feedback-btn', rating === 'up' && 'is-up')} onClick={() => submit('up')}
      >
        <ThumbsUp className="size-3.5" />
      </button>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            type="button" aria-label="Bad answer" aria-pressed={rating === 'down'}
            className={cn('feedback-btn', rating === 'down' && 'is-down')}
          >
            <ThumbsDown className="size-3.5" />
          </button>
        </PopoverTrigger>
        <PopoverContent className="feedback-pop" align="start">
          <label className="eyebrow" htmlFor={`fb-${runId}`}>What went wrong? (optional)</label>
          <textarea
            id={`fb-${runId}`} className="feedback-text" rows={3} maxLength={500} value={comment}
            onChange={(e) => setComment(e.target.value)} placeholder="Wrong table, bad filter, unclear answer…"
          />
          <button type="button" className="sql-act sql-act-run self-end" onClick={() => submit('down', comment)}>
            Send feedback
          </button>
        </PopoverContent>
      </Popover>
    </div>
  )
}
