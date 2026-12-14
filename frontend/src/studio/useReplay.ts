// Replays recorded steps with their real timing (long gaps compressed so a recording stays watchable).
import { useCallback, useEffect, useState } from 'react'
import type { Step } from './types'

const MIN_MS = 140
const MAX_MS = 1300

export function useReplay(steps: Step[]) {
  const [idx, setIdx] = useState(-1)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [prev, setPrev] = useState(steps)

  if (prev !== steps) {  // new run loaded: start from the top
    setPrev(steps)
    setIdx(-1)
    setPlaying(false)
  }

  const running = playing && idx < steps.length - 1  // reaching the end simply stops the timer

  useEffect(() => {
    if (!running) return
    const gap = idx < 0 ? 400 : steps[idx + 1].t - steps[idx].t
    const wait = Math.min(MAX_MS, Math.max(MIN_MS, gap)) / speed
    const timer = window.setTimeout(() => setIdx((i) => i + 1), wait)
    return () => window.clearTimeout(timer)
  }, [running, idx, steps, speed])

  const play = useCallback(() => {
    setIdx((i) => (i >= steps.length - 1 ? -1 : i))
    setPlaying(true)
  }, [steps.length])

  return {
    idx, playing: running, speed, setSpeed, play,
    pause: () => setPlaying(false),
    restart: () => { setIdx(-1); setPlaying(true) },
    seek: (i: number) => { setPlaying(false); setIdx(i) },
  }
}
