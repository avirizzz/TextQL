import { cn } from '@/lib/utils'
import './logo.css'

/** Animated mark: a query cursor blinking inside a red hex. */
export function LogoMark({ className, loop }: { className?: string; loop?: boolean }) {
  return (
    <svg viewBox="0 0 32 32" className={cn('logo-mark', className)} aria-hidden="true" data-loop={loop || undefined}>
      {loop && <path d="M16 2.5 28 9.5v13L16 29.5 4 22.5v-13Z" fill="none" stroke="var(--primary)" strokeWidth="2" opacity=".2" />}
      <path className="logo-hex" d="M16 2.5 28 9.5v13L16 29.5 4 22.5v-13Z" fill="none" stroke="var(--primary)" strokeWidth="2" />
      <path d="m11 12 4.5 4-4.5 4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="square" strokeLinejoin="miter" />
      <rect className="logo-cursor" x="17.5" y="19" width="5" height="2" fill="var(--primary)" />
    </svg>
  )
}

export function Wordmark({ className, loop }: { className?: string; loop?: boolean }) {
  return (
    <span className={cn('flex items-center gap-2', className)}>
      <LogoMark className="size-7" loop={loop} />
      <span className="text-lg font-semibold tracking-tight text-foreground">
        Text<span className="text-primary">QL</span>
      </span>
    </span>
  )
}
