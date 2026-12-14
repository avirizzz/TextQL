import { cn } from '@/lib/utils'
import './logo.css'

/** Animated mark: a query cursor blinking inside a gradient hex. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn('logo-mark', className)} aria-hidden="true">
      <defs>
        <linearGradient id="tq-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#22d3ee" />
          <stop offset="1" stopColor="#a78bfa" />
        </linearGradient>
      </defs>
      <path className="logo-hex" d="M16 2.5 28 9.5v13L16 29.5 4 22.5v-13Z" fill="none" stroke="url(#tq-grad)" strokeWidth="1.8" />
      <path d="m11 12 4.5 4-4.5 4" fill="none" stroke="url(#tq-grad)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <rect className="logo-cursor" x="17.5" y="19" width="5" height="2" rx="1" fill="url(#tq-grad)" />
    </svg>
  )
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn('flex items-center gap-2', className)}>
      <LogoMark className="size-7" />
      <span className="accent-gradient-text text-lg font-semibold tracking-tight">TextQL</span>
    </span>
  )
}
