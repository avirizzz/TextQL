import { ChatsCircle, Cube, Database, Flask, GearSix, Plugs, Pulse, ShieldCheck, Sliders } from '@phosphor-icons/react'

export const NAV_ITEMS = [
  { to: '/', label: 'Chat', icon: ChatsCircle, end: true },
  { to: '/workspace', label: 'Workspace', icon: Database },
  { to: '/settings', label: 'Settings', icon: GearSix },
] as const

export const SETTINGS_NAV_ITEMS = [
  { to: '/settings', label: 'General', icon: Sliders, end: true },
  { to: '/settings/sandboxes', label: 'Sandboxes', icon: Cube },
  { to: '/settings/observability', label: 'Observability', icon: Pulse },
  { to: '/settings/evals', label: 'Evaluations', icon: Flask },
  { to: '/settings/integrations', label: 'Integrations', icon: Plugs },
  { to: '/settings/admin', label: 'Admin', icon: ShieldCheck, admin: true },
] as const
