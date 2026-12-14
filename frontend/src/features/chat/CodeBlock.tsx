// Syntax-highlighted code (PrismLight, SQL first) with a language label and copy button.
import { Check, Copy } from 'lucide-react'
import { PrismLight as Highlighter } from 'react-syntax-highlighter'
import bash from 'react-syntax-highlighter/dist/esm/languages/prism/bash'
import js from 'react-syntax-highlighter/dist/esm/languages/prism/javascript'
import json from 'react-syntax-highlighter/dist/esm/languages/prism/json'
import python from 'react-syntax-highlighter/dist/esm/languages/prism/python'
import sql from 'react-syntax-highlighter/dist/esm/languages/prism/sql'
import ts from 'react-syntax-highlighter/dist/esm/languages/prism/typescript'
import yaml from 'react-syntax-highlighter/dist/esm/languages/prism/yaml'
import { cn } from '@/lib/utils'
import { useCopy } from './useCopy'
import './code.css'

const LANGS = { bash, javascript: js, json, python, sql, typescript: ts, yaml }
for (const [name, def] of Object.entries(LANGS)) Highlighter.registerLanguage(name, def)

// Token colours tuned for the always-dark code surface (cyan keywords, violet functions).
const THEME: Record<string, React.CSSProperties> = {
  'code[class*="language-"]': { color: '#d7dbe6', background: 'none', fontFamily: 'var(--font-mono)' },
  'pre[class*="language-"]': { color: '#d7dbe6', background: 'none', margin: 0, padding: 0 },
  comment: { color: '#5b6478', fontStyle: 'italic' },
  keyword: { color: '#22d3ee' },
  builtin: { color: '#22d3ee' },
  function: { color: '#a78bfa' },
  string: { color: '#86efac' },
  number: { color: '#fbbf24' },
  boolean: { color: '#fbbf24' },
  operator: { color: '#f472b6' },
  punctuation: { color: '#8d96aa' },
  property: { color: '#7dd3fc' },
  'class-name': { color: '#f9a8d4' },
  variable: { color: '#e7e9ef' },
}

export function CopyButton({ text, className }: { text: string; className?: string }) {
  const { done, copy } = useCopy(text)
  return (
    <button type="button" className={cn('code-copy', className)} onClick={copy} aria-label="Copy to clipboard">
      {done ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
    </button>
  )
}

export function CodeBlock({ code, lang = 'sql', className }: { code: string; lang?: string; className?: string }) {
  const known = lang in LANGS ? lang : 'text'
  return (
    <div className={cn('code-block', className)}>
      <div className="code-block-bar">
        <span className="eyebrow">{lang || 'text'}</span>
        <CopyButton text={code} />
      </div>
      <div className="code-block-body">
        <Highlighter language={known} style={THEME} PreTag="pre" wrapLongLines={false}>
          {code.replace(/\n$/, '')}
        </Highlighter>
      </div>
    </div>
  )
}

/** Inline highlighted snippet without chrome (used inside cards that provide their own toolbar). */
export function SqlView({ sql: text, className }: { sql: string; className?: string }) {
  return (
    <div className={cn('code-block-body', className)}>
      <Highlighter language="sql" style={THEME} PreTag="pre">
        {text}
      </Highlighter>
    </div>
  )
}
