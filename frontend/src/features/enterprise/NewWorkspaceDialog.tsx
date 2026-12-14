// "New workspace": describe a project or upload its requirements; the agent designs the database in chat,
// answers follow-ups, and creates the workspace once you approve.
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { FileText, Sparkle } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { useChatStore } from '@/stores/chat'
import { useWorkspaceStore } from '@/stores/workspace'
import './new-workspace.css'

interface Props { open: boolean; onOpenChange: (open: boolean) => void }

export function NewWorkspaceDialog({ open, onOpenChange }: Props) {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [text, setText] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const ready = name.trim().length >= 2 && (text.trim().length >= 20 || file) && !busy

  const start = async () => {
    setBusy(true)
    try {
      // Create the (empty) workspace first and move into it; the design conversation happens inside it
      const created = await api.createWorkspace(name.trim())
      const refs = file ? [await api.upload(file)] : []
      const ws = useWorkspaceStore.getState()
      await ws.loadDatasources()
      ws.setActiveDatasource(created.id)
      ws.setActiveThread(null)
      navigate('/')
      onOpenChange(false)
      const source = file ? 'the attached requirements' : 'this project'
      const message = `Design a new database called "${name.trim()}" for ${source}.${text.trim() ? `\n\n${text.trim()}` : ''}`
      await useChatStore.getState().send(message.slice(0, 4000), refs)
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="nw-dialog">
        <DialogHeader>
          <DialogTitle className="nw-title"><Sparkle weight="fill" /> New workspace</DialogTitle>
          <DialogDescription>
            Describe your project or upload a requirements document. TextQL proposes a database on the diagram,
            answers your follow-up questions, and creates the workspace when you approve.
          </DialogDescription>
        </DialogHeader>
        <div className="nw-body">
          <Label htmlFor="nw-name">Workspace name</Label>
          <Input id="nw-name" value={name} maxLength={60} placeholder="e.g. Greenleaf Clinic"
            onChange={(e) => setName(e.target.value)} />
          <Label htmlFor="nw-text">What should it track?</Label>
          <Textarea id="nw-text" value={text} maxLength={3500} rows={6}
            placeholder="e.g. A vet clinic: owners, pets, vets, appointments, treatments, invoices and payments…"
            onChange={(e) => setText(e.target.value)} />
          <label className="nw-file">
            <FileText />
            <span>{file ? file.name : 'Or attach a requirements file (.md, .txt, .pdf)'}</span>
            <input type="file" accept=".md,.txt,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!ready} onClick={() => void start()}>{busy ? 'Starting…' : 'Design it'}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
