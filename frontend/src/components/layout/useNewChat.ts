import { toast } from 'sonner'
import { errorMessage } from '@/lib/http'
import { useChatStore } from '@/stores/chat'

export function useNewChat() {
  const openThread = useChatStore((s) => s.openThread)
  return () => openThread(null).catch((e) => toast.error(errorMessage(e)))
}
