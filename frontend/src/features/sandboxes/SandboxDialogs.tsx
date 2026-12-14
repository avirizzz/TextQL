import { useState } from 'react'
import { SpinnerGap } from '@phosphor-icons/react'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { fmtDateTime } from '@/features/observability/format'
import type { SandboxInfo } from '@/lib/types'
import type { SandboxMutations } from './useSandboxes'

interface Props {
  sandbox: SandboxInfo
  mutations: SandboxMutations
  onClose: () => void
}

export function SnapshotDialog({ sandbox, mutations, onClose }: Props) {
  const [label, setLabel] = useState('')
  const { snapshot } = mutations
  const submit = () => snapshot.mutate({ id: sandbox.id, label: label.trim() }, { onSuccess: onClose })
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form className="sbx-form" onSubmit={(e) => { e.preventDefault(); submit() }}>
          <DialogHeader>
            <DialogTitle>Snapshot "{sandbox.name}"</DialogTitle>
            <DialogDescription>Save the current state so you can roll back later.</DialogDescription>
          </DialogHeader>
          <div className="sbx-field">
            <Label htmlFor="snap-label">Label (optional)</Label>
            <Input id="snap-label" autoFocus value={label} maxLength={60} placeholder="before price update"
              onChange={(e) => setLabel(e.target.value)} />
          </div>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={snapshot.isPending}>
              {snapshot.isPending && <SpinnerGap className="animate-spin" />} Save snapshot
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function RestoreDialog({ sandbox, mutations, onClose }: Props) {
  const [snap, setSnap] = useState(sandbox.snapshots[sandbox.snapshots.length - 1]?.id ?? '')
  const { restore } = mutations
  return (
    <AlertDialog open onOpenChange={(o) => !o && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Restore "{sandbox.name}"?</AlertDialogTitle>
          <AlertDialogDescription>
            Current data is replaced by the chosen snapshot. Changes made since then are lost.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <Select value={snap} onValueChange={setSnap}>
          <SelectTrigger className="w-full" aria-label="Snapshot"><SelectValue placeholder="Choose a snapshot" /></SelectTrigger>
          <SelectContent>
            {sandbox.snapshots.map((s) => (
              <SelectItem key={s.id} value={s.id}>{s.label || s.id} · {fmtDateTime(s.created_at)}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={!snap || restore.isPending}
            onClick={(e) => {
              e.preventDefault()
              restore.mutate({ id: sandbox.id, snapshot: snap }, { onSuccess: onClose })
            }}
          >
            {restore.isPending && <SpinnerGap className="animate-spin" />} Restore
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export function DeleteDialog({ sandbox, mutations, onClose }: Props) {
  const [typed, setTyped] = useState('')
  const { remove } = mutations
  return (
    <AlertDialog open onOpenChange={(o) => !o && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete "{sandbox.name}"?</AlertDialogTitle>
          <AlertDialogDescription>
            This permanently removes the database and all {sandbox.snapshots.length} snapshots. Type the name to confirm.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <Input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={sandbox.name}
          aria-label="Type the sandbox name to confirm" autoFocus />
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={typed !== sandbox.name || remove.isPending}
            onClick={(e) => {
              e.preventDefault()
              remove.mutate(sandbox.id, { onSuccess: onClose })
            }}
          >
            {remove.isPending && <SpinnerGap className="animate-spin" />} Delete forever
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
