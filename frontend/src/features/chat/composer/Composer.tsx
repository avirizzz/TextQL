// Message composer: auto-growing textarea, animated placeholder, attachments, stop / redirect.
import { useLayoutEffect, useRef, useState, type ClipboardEvent, type DragEvent, type KeyboardEvent } from 'react'
import { ArrowUp, Paperclip, Stop } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { errorMessage } from '@/lib/http'
import { cn } from '@/lib/utils'
import { useActiveRun, useChatStore } from '@/stores/chat'
import { selectionContext, useWorkspaceStore } from '@/stores/workspace'
import { SelectionChips } from './SelectionChips'
import { AttachmentChips } from './AttachmentChips'
import { Placeholder } from './Placeholder'
import { ACCEPT, useAttachments } from './useAttachments'
import './composer.css'

const LIMIT = 4000
const MAX_H = 200

export function Composer() {
  const [text, setText] = useState('')
  const [drag, setDrag] = useState(false)
  const ta = useRef<HTMLTextAreaElement>(null)
  const file = useRef<HTMLInputElement>(null)
  const att = useAttachments()
  const run = useActiveRun()
  const { send, cancel } = useChatStore()
  const streaming = run.status === 'streaming'

  useLayoutEffect(() => {
    const el = ta.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, MAX_H)}px`
  }, [text])

  const canSend = text.trim().length > 0 && !att.uploading
  const submit = async () => {
    if (!canSend) return
    const ws = useWorkspaceStore.getState()
    const message = selectionContext(ws.selection) + text.trim()
    const refs = att.refs
    setText('')
    ws.clearSelection()
    att.clear()
    try {
      if (streaming) await cancel() // redirect: stop the current run, then ask the new question
      await send(message, refs)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      void submit()
    }
  }
  const onPaste = (e: ClipboardEvent) => {
    const files = Array.from(e.clipboardData.files)
    if (files.length) {
      e.preventDefault()
      void att.add(files)
    }
  }
  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDrag(false)
    if (e.dataTransfer.files.length) void att.add(e.dataTransfer.files)
  }

  const left = LIMIT - text.length
  return (
    <div className="composer-wrap">
      <div
        className={cn('composer', drag && 'is-drag', streaming && 'is-streaming')}
        onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
      >
        <SelectionChips />
        <AttachmentChips items={att.items} onRemove={att.remove} />
        <div className="composer-field">
          {!text && <Placeholder />}
          <textarea
            ref={ta} className="composer-input" rows={1} value={text} maxLength={LIMIT} autoFocus
            aria-label="Message TextQL" onChange={(e) => setText(e.target.value)} onKeyDown={onKey} onPaste={onPaste}
          />
        </div>
        <div className="composer-bar">
          <input
            ref={file} type="file" hidden multiple accept={ACCEPT}
            onChange={(e) => { if (e.target.files) void att.add(e.target.files); e.target.value = '' }}
          />
          <button type="button" className="composer-ico" aria-label="Attach files" onClick={() => file.current?.click()}>
            <Paperclip className="size-4" />
          </button>
          <span className="composer-hint"><kbd className="kbd">↵</kbd> send <kbd className="kbd">⇧↵</kbd> newline</span>
          <span className="grow" />
          {left <= 500 && <span className={cn('composer-count num', left <= 100 && 'is-near')}>{left}</span>}
          {streaming && (
            <button type="button" className="composer-stop" aria-label="Stop generating" onClick={() => void cancel()}>
              <Stop className="size-3" weight="fill" /> Stop
            </button>
          )}
          <button
            type="button" className="composer-send" disabled={!canSend} onClick={() => void submit()}
            aria-label={streaming ? 'Redirect: cancel and send' : 'Send message'}
          >
            <ArrowUp className="size-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
