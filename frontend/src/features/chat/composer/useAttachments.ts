// Upload state for composer attachments (images, pdf/txt/sql docs, csv/xlsx) via POST /uploads.
import { useCallback, useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { AttachmentRef } from '@/lib/types'

export interface Pending {
  key: string
  name: string
  preview?: string
  ref?: AttachmentRef
  error?: string
}

export const ACCEPT = 'image/*,.pdf,.txt,.sql,.md,.csv,.xlsx'
const MAX_FILES = 5
const MAX_BYTES = 15 * 1024 * 1024

export function useAttachments() {
  const [items, setItems] = useState<Pending[]>([])
  const urls = useRef<string[]>([])
  const seq = useRef(0)
  const count = useRef(0)

  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), [])

  const add = useCallback(async (files: FileList | File[]) => {
    for (const f of Array.from(files)) {
      if (f.size > MAX_BYTES) {
        toast.error(`${f.name} is larger than 15 MB`)
        continue
      }
      if (count.current >= MAX_FILES) {
        toast.error(`At most ${MAX_FILES} attachments per message`)
        break
      }
      const key = `att-${seq.current++}`
      count.current++
      let preview: string | undefined
      if (f.type.startsWith('image/')) {
        preview = URL.createObjectURL(f)
        urls.current.push(preview)
      }
      setItems((cur) => [...cur, { key, name: f.name, preview }])
      try {
        const ref = await api.upload(f)
        setItems((cur) => cur.map((x) => (x.key === key ? { ...x, ref } : x)))
      } catch (e) {
        toast.error(`${f.name}: ${errorMessage(e)}`)
        count.current--
        setItems((cur) => cur.filter((x) => x.key !== key))
      }
    }
  }, [])

  const remove = useCallback((key: string) => {
    count.current--
    setItems((cur) => cur.filter((x) => x.key !== key))
  }, [])
  const clear = useCallback(() => {
    count.current = 0
    setItems([])
  }, [])
  const ready = items.length > 0 && items.every((i) => i.ref)
  const uploading = items.some((i) => !i.ref)
  return { items, add, remove, clear, ready, uploading, refs: items.flatMap((i) => (i.ref ? [i.ref] : [])) }
}
