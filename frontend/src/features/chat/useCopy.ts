import { useState } from 'react'

/** Copy text to the clipboard; `done` flips true briefly for feedback. */
export function useCopy(text: string) {
  const [done, setDone] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setDone(true)
      setTimeout(() => setDone(false), 1400)
    } catch {
      /* clipboard unavailable */
    }
  }
  return { done, copy }
}
