// Markdown renderer (GFM tables, highlighted code blocks) styled via chat.css.
import { memo } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { CodeBlock } from './CodeBlock'

const components: Components = {
  code({ className, children }) {
    const text = String(children ?? '')
    const lang = /language-(\w+)/.exec(className ?? '')?.[1]
    if (!lang && !text.includes('\n')) return <code className="md-inline-code">{children}</code>
    return <CodeBlock code={text} lang={lang ?? 'text'} />
  },
  pre: ({ children }) => <>{children}</>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noreferrer noopener">
      {children}
    </a>
  ),
  table: ({ children }) => (
    <div className="md-table-wrap">
      <table>{children}</table>
    </div>
  ),
}

export const Markdown = memo(function Markdown({ text }: { text: string }) {
  return (
    <div className="md">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  )
})
