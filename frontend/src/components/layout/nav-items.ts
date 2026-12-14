import { Activity, FlaskConical, MessagesSquare, Settings, ShieldCheck, Boxes } from 'lucide-react'

export const NAV_ITEMS = [
  { to: '/', label: 'Workspace', icon: MessagesSquare, end: true },
  { to: '/sandboxes', label: 'Sandboxes', icon: Boxes },
  { to: '/observability', label: 'Observability', icon: Activity },
  { to: '/evals', label: 'Evals', icon: FlaskConical },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/admin', label: 'Admin', icon: ShieldCheck, admin: true },
] as const
