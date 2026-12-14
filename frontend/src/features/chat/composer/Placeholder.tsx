// Rotating placeholder overlay (vanish-input look); static when reduced motion is preferred.
import { useEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { PROMPTS } from '../starters'

export function Placeholder() {
  const [i, setI] = useState(0)
  const reduce = useReducedMotion()
  useEffect(() => {
    if (reduce) return
    const t = setInterval(() => setI((n) => (n + 1) % PROMPTS.length), 3400)
    return () => clearInterval(t)
  }, [reduce])
  return (
    <div className="composer-ph" aria-hidden>
      <AnimatePresence mode="wait">
        <motion.span
          key={i}
          initial={reduce ? false : { y: 10, opacity: 0, filter: 'blur(4px)' }}
          animate={{ y: 0, opacity: 1, filter: 'blur(0px)' }}
          exit={reduce ? undefined : { y: -10, opacity: 0, filter: 'blur(4px)' }}
          transition={{ duration: 0.28, ease: 'easeOut' }}
        >
          {PROMPTS[i]}
        </motion.span>
      </AnimatePresence>
    </div>
  )
}
