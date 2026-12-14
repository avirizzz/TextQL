// Bundle Monaco locally (no CDN) and hand it to @monaco-editor/react.
import * as monaco from 'monaco-editor'
import EditorWorker from 'monaco-editor/editor/editor.worker.js?worker'
import { loader } from '@monaco-editor/react'

self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })

export type Monaco = typeof monaco
export type CodeEditor = monaco.editor.IStandaloneCodeEditor
export { monaco }
