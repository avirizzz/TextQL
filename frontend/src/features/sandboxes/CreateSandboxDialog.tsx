import { useState, type FormEvent } from 'react'
import { SpinnerGap } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { TemplateInfo } from '@/lib/types'
import { NameField } from './NameField'
import { nameError } from './sandboxMeta'
import type { SandboxMutations } from './useSandboxes'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  templates: TemplateInfo[]
  initialTemplate?: string
  mutations: SandboxMutations
}

export function CreateSandboxDialog({ open, onOpenChange, templates, initialTemplate, mutations }: Props) {
  const [name, setName] = useState('')
  const [template, setTemplate] = useState(initialTemplate ?? templates[0]?.id ?? 'starter')
  const { create } = mutations
  const valid = !nameError(name)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!valid) return
    create.mutate({ name, template }, { onSuccess: () => onOpenChange(false) })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form onSubmit={submit} className="sbx-form">
          <DialogHeader>
            <DialogTitle>New sandbox</DialogTitle>
            <DialogDescription>Pick a starting dataset. You can change anything inside it, with approval.</DialogDescription>
          </DialogHeader>
          <NameField value={name} onChange={setName} autoFocus />
          <div className="sbx-field">
            <Label>Template</Label>
            <Select value={template} onValueChange={setTemplate}>
              <SelectTrigger className="w-full" aria-label="Template"><SelectValue /></SelectTrigger>
              <SelectContent>
                {templates.map((t) => <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>)}
              </SelectContent>
            </Select>
            <p className="sbx-hint">{templates.find((t) => t.id === template)?.description}</p>
          </div>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" disabled={!valid || create.isPending}>
              {create.isPending && <SpinnerGap className="animate-spin" />} Create
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
