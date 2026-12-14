import { useState, type FormEvent } from 'react'
import { SpinnerGap } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useWorkspaceStore } from '@/stores/workspace'
import { NameField } from './NameField'
import { nameError } from './sandboxMeta'
import type { SandboxMutations } from './useSandboxes'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  mutations: SandboxMutations
}

/** Copy a connected (read-only) primary datasource into a writable sandbox. */
export function CloneDialog({ open, onOpenChange, mutations }: Props) {
  const primaries = useWorkspaceStore((s) => s.datasources).filter((d) => d.kind === 'primary')
  const [name, setName] = useState('')
  const [source, setSource] = useState(primaries[0]?.id ?? '')
  const { clone } = mutations
  const valid = !nameError(name) && !!source

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (valid) clone.mutate({ name, source }, { onSuccess: () => onOpenChange(false) })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form onSubmit={submit} className="sbx-form">
          <DialogHeader>
            <DialogTitle>Clone a database</DialogTitle>
            <DialogDescription>
              Make a private, writable copy of a connected datasource. The original stays read-only.
            </DialogDescription>
          </DialogHeader>
          <div className="sbx-field">
            <Label>Source datasource</Label>
            <Select value={source} onValueChange={setSource}>
              <SelectTrigger className="w-full" aria-label="Source datasource"><SelectValue placeholder="Choose a datasource" /></SelectTrigger>
              <SelectContent>
                {primaries.map((d) => <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>)}
              </SelectContent>
            </Select>
            {!primaries.length && <p className="sbx-hint" data-error>No primary datasources available.</p>}
          </div>
          <NameField value={name} onChange={setName} />
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" disabled={!valid || clone.isPending}>
              {clone.isPending && <SpinnerGap className="animate-spin" />} Clone
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
