import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Brain, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/features/observability/Page'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { MemoryFact } from '@/lib/types'

export function MemoryList() {
  const qc = useQueryClient()
  const facts = useQuery({ queryKey: ['memory'], queryFn: api.memory })
  const [target, setTarget] = useState<MemoryFact | null>(null)
  const forget = useMutation({
    mutationFn: (key: string) => api.forget(key),
    onSuccess: () => {
      toast.success('Forgotten')
      setTarget(null)
      void qc.invalidateQueries({ queryKey: ['memory'] })
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  return (
    <section className="panel set-card" aria-labelledby="mem-title">
      <div className="section-head !mb-0">
        <h2 id="mem-title" className="section-title">What TextQL remembers about you</h2>
        <span className="eyebrow">{facts.data?.length ?? 0} facts</span>
      </div>
      <p className="set-hint">Facts the assistant saved from your chats to personalise answers. Delete any you do not want kept.</p>
      {facts.isLoading ? (
        <div className="grid gap-2">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12" />)}</div>
      ) : facts.isError ? (
        <p className="text-sm text-destructive">Could not load memory.</p>
      ) : !facts.data?.length ? (
        <EmptyState icon={Brain} title="Nothing remembered yet">Tell the assistant a preference and it may appear here.</EmptyState>
      ) : (
        <ul className="set-facts">
          {facts.data.map((f) => (
            <li key={f.key} className="set-fact">
              <div className="min-w-0 flex-1">
                <p className="text-sm">{f.text}</p>
                <p className="mono truncate text-[11px] text-muted-foreground">{f.key}</p>
              </div>
              <Button variant="ghost" size="icon-sm" aria-label={`Forget: ${f.text}`} onClick={() => setTarget(f)}>
                <Trash />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <AlertDialog open={!!target} onOpenChange={(o) => !o && setTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Forget this fact?</AlertDialogTitle>
            <AlertDialogDescription>"{target?.text}" will be deleted and no longer used in answers.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction variant="destructive" disabled={forget.isPending}
              onClick={(e) => { e.preventDefault(); if (target) forget.mutate(target.key) }}>
              Forget
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  )
}
