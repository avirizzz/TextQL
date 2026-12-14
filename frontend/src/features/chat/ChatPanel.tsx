import { ChatHeader } from './ChatHeader'
import { Composer } from './composer/Composer'
import { MessageList } from './MessageList'
import './chat.css'
import './transcript.css'
import './run/run.css'

/** Chat column: header, scrolling conversation (history + live agent turn) and composer. */
export function ChatPanel() {
  return (
    <section className="chat-panel panel" aria-label="Chat">
      <ChatHeader />
      <MessageList />
      <Composer />
    </section>
  )
}
