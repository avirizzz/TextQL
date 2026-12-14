import { useCallback, useEffect, useRef, useState, type RefObject } from 'react'
import { toast } from 'sonner'
import { useSessionStore } from '@/stores/session'
import { useWorkspaceStore } from '@/stores/workspace'
import type { SocketStatus } from './shellSocket'
import { TerminalSession } from './session'
import { loadFontSize } from './xtermTheme'

const tableNames = (id: string | null) => {
  const { schemaByDs } = useWorkspaceStore.getState()
  return id ? (schemaByDs[id]?.tables.map((t) => t.name) ?? []) : []
}

/** Creates the xterm session, connects it to the datasource and replays agent shell commands. */
export function useTerminalSession(containerRef: RefObject<HTMLDivElement | null>, ds: string | null) {
  const user = useSessionStore((s) => s.user?.username ?? 'anon')
  const queue = useWorkspaceStore((s) => s.terminalQueue)
  const [status, setStatus] = useState<SocketStatus>('connecting')
  const [connectedId, setConnectedId] = useState<string | null>(null)
  const [fontSize, setFontSize] = useState(loadFontSize)
  const sessionRef = useRef<TerminalSession | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const s = new TerminalSession(el, {
      user, fontSize: loadFontSize(), tables: tableNames, onStatus: setStatus, onDatasource: (id) => {
        setConnectedId(id)
        if (id && !useWorkspaceStore.getState().schemaChecks[id]) void useWorkspaceStore.getState().loadSchema(id)
      },
    })
    sessionRef.current = s
    return () => {
      s.dispose()
      sessionRef.current = null
    }
  }, [containerRef, user])

  useEffect(() => {
    sessionRef.current?.connect(ds)
  }, [ds, user])

  useEffect(() => {
    if (!queue.length) return
    for (const it of useWorkspaceStore.getState().drainTerminal()) sessionRef.current?.replayAgent(it.command, it.output)
  }, [queue])

  const reconnect = useCallback(() => {
    sessionRef.current?.reconnect()
    sessionRef.current?.focus()
  }, [])
  const clear = useCallback(() => {
    sessionRef.current?.clear()
    sessionRef.current?.focus()
  }, [])
  const copyAll = useCallback(async () => {
    const ok = await sessionRef.current?.copyAll()
    if (ok) toast.success('Terminal output copied')
    else toast.error('Clipboard unavailable')
  }, [])
  const bumpFont = useCallback((delta: number) => {
    const n = sessionRef.current?.setFontSize(loadFontSize() + delta)
    if (n) setFontSize(n)
  }, [])
  const focus = useCallback(() => sessionRef.current?.focus(), [])

  return { status, connectedId, fontSize, reconnect, clear, copyAll, bumpFont, focus }
}
