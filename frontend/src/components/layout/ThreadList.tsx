import { useState } from 'react'
import { ChatCircleText, DotsThree, PencilSimple, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/http'
import type { Thread } from '@/lib/types'
import { cn, timeAgo } from '@/lib/utils'
import { useChatStore } from '@/stores/chat'
import { useWorkspaceStore } from '@/stores/workspace'

function ThreadRow({ thread, onDelete, onOpen }: { thread: Thread; onDelete: (t: Thread) => void; onOpen?: () => void }) {
  const active = useWorkspaceStore((s) => s.activeThreadId === thread.id)
  const { openThread, renameThread } = useChatStore()
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState(thread.title)

  const commit = async () => {
    setEditing(false)
    const next = title.trim()
    if (!next || next === thread.title) return setTitle(thread.title)
    try {
      await renameThread(thread.id, next)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <li className={cn('thread-row group', active && 'thread-row-active')}>
      {editing ? (
        <Input
          autoFocus
          value={title}
          aria-label="Thread title"
          className="h-7"
          onChange={(e) => setTitle(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commit()
            if (e.key === 'Escape') {
              setTitle(thread.title)
              setEditing(false)
            }
          }}
        />
      ) : (
        <button
          type="button"
          className="thread-open"
          aria-current={active ? 'true' : undefined}
          onClick={() => openThread(thread.id).then(onOpen).catch((e) => toast.error(errorMessage(e)))}
        >
          <ChatCircleText className="size-3.5 shrink-0 opacity-60" />
          <span className="min-w-0 flex-1 truncate text-left text-[13px]">{thread.title || 'Untitled'}</span>
          <span className="mono shrink-0 text-[10px] text-muted-foreground">{timeAgo(thread.updated_at)}</span>
        </button>
      )}
      {!editing && (
        <DropdownMenu>
          <DropdownMenuTrigger className="thread-more" aria-label={`Actions for ${thread.title}`}>
            <DotsThree className="size-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => setEditing(true)}><PencilSimple /> Rename</DropdownMenuItem>
            <DropdownMenuItem variant="destructive" onSelect={() => onDelete(thread)}><Trash /> Delete</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      )}
    </li>
  )
}

export function ThreadList({ onOpen }: { onOpen?: () => void }) {
  const { threads, threadsLoading, deleteThread } = useChatStore()
  const [target, setTarget] = useState<Thread | null>(null)

  if (threadsLoading && !threads.length) {
    return <div className="flex flex-col gap-2 p-2">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-8" />)}</div>
  }
  if (!threads.length) {
    return <p className="p-4 text-center text-xs text-muted-foreground">No conversations yet. Ask your first question.</p>
  }
  return (
    <>
      <ul className="flex flex-col gap-0.5 p-1.5" aria-label="Conversations">
        {threads.map((t) => <ThreadRow key={t.id} thread={t} onDelete={setTarget} onOpen={onOpen} />)}
      </ul>
      <AlertDialog open={!!target} onOpenChange={(o) => !o && setTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete conversation?</AlertDialogTitle>
            <AlertDialogDescription>"{target?.title}" and its history will be removed.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => target && deleteThread(target.id).catch((e) => toast.error(errorMessage(e)))}
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
