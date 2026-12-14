import { useRef, useState, type DragEvent } from 'react'
import { FileArrowUp, SpinnerGap, X } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { IMPORT_ACCEPT, IMPORT_MAX_MB, nameError, nameFromFile } from './sandboxMeta'
import type { SandboxMutations } from './useSandboxes'

const EXT = IMPORT_ACCEPT.split(',')

export function ImportDropzone({ mutations }: { mutations: SandboxMutations }) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const { importFile } = mutations

  const pick = (f: File | undefined) => {
    if (!f) return
    if (!EXT.some((e) => f.name.toLowerCase().endsWith(e))) return void toast.error(`Use one of: ${IMPORT_ACCEPT}`)
    if (f.size > IMPORT_MAX_MB * 1024 * 1024) return void toast.error(`File is larger than ${IMPORT_MAX_MB} MB`)
    setFile(f)
    setName(nameFromFile(f.name))
  }
  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setOver(false)
    pick(e.dataTransfer.files[0])
  }
  const reset = () => {
    setFile(null)
    if (input.current) input.current.value = ''
  }
  const submit = () => file && importFile.mutate({ file, name }, { onSuccess: reset })

  return (
    <section aria-labelledby="imp-title">
      <div className="section-head">
        <h2 id="imp-title" className="section-title">Import your own data</h2>
      </div>
      <div
        className="sbx-drop"
        data-over={over}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
      >
        <input ref={input} type="file" hidden accept={IMPORT_ACCEPT} onChange={(e) => pick(e.target.files?.[0])} />
        {file ? (
          <div className="sbx-drop-file">
            <FileArrowUp className="size-5 text-primary" aria-hidden />
            <span className="mono truncate text-xs">{file.name}</span>
            <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={40} aria-label="Sandbox name"
              aria-invalid={!!nameError(name)} className="max-w-56" />
            <Button onClick={submit} disabled={!!nameError(name) || importFile.isPending}>
              {importFile.isPending && <SpinnerGap className="animate-spin" />} Import
            </Button>
            <Button variant="ghost" size="icon" onClick={reset} aria-label="Remove file"><X /></Button>
          </div>
        ) : (
          <button type="button" className="sbx-drop-idle" onClick={() => input.current?.click()}>
            <FileArrowUp className="size-6 text-primary" aria-hidden />
            <span className="text-sm font-medium">Drop a file or click to browse</span>
            <span className="eyebrow">.sql .sqlite .csv .xlsx · up to {IMPORT_MAX_MB} MB</span>
          </button>
        )}
      </div>
    </section>
  )
}
