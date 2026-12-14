import type { ReactNode } from 'react'
import { MotionConfig, motion } from 'motion/react'
import type { Icon as PhosphorIcon } from '@phosphor-icons/react'
import './page.css'

/** Scroll container shared by the F4 pages; honours reduced motion. */
export function Page({ label, children }: { label: string; children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user">
      <section className="page" aria-label={label}>
        <div className="page-inner">{children}</div>
      </section>
    </MotionConfig>
  )
}

/** Fade/slide-in wrapper with optional stagger index. */
export function Reveal({ children, i = 0, className }: { children: ReactNode; i?: number; className?: string }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: Math.min(i, 8) * 0.05, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  )
}

interface HeaderProps {
  icon: PhosphorIcon
  eyebrow: string
  title: string
  description: ReactNode
  actions?: ReactNode
}

export function PageHeader({ icon: Icon, eyebrow, title, description, actions }: HeaderProps) {
  return (
    <Reveal>
      <header className="page-header">
        <div className="flex items-start gap-4">
          <span className="page-icon" aria-hidden>
            <Icon className="size-5" />
          </span>
          <div>
            <p className="eyebrow">{eyebrow}</p>
            <h1 className="page-title accent-gradient-text w-fit">{title}</h1>
            <p className="page-lede">{description}</p>
          </div>
        </div>
        {actions && <div className="page-actions">{actions}</div>}
      </header>
    </Reveal>
  )
}

export function EmptyState({ icon: Icon, title, children }: { icon: PhosphorIcon; title: string; children?: ReactNode }) {
  return (
    <div className="empty-state" role="status">
      <span className="empty-icon" aria-hidden>
        <Icon className="size-5" />
      </span>
      <h3 className="text-sm font-medium">{title}</h3>
      {children && <div className="max-w-md text-xs text-muted-foreground">{children}</div>}
    </div>
  )
}
