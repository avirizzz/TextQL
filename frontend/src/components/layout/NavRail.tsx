import { PanelLeftOpen } from 'lucide-react'
import { NavLink, useLocation } from 'react-router'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { LogoMark } from './Logo'
import { NAV_ITEMS } from './nav-items'
import { UserMenu } from './UserMenu'

export function NavRail() {
  const isAdmin = useSessionStore((s) => s.user?.role === 'admin')
  const { sidebarOpen, setSidebarOpen } = useUiStore()
  const onWorkspace = useLocation().pathname === '/'
  return (
    <nav className="nav-rail" aria-label="Main">
      <LogoMark className="size-8" />
      <ul className="flex flex-1 flex-col items-center gap-1 pt-3">
        {NAV_ITEMS.filter((i) => !('admin' in i) || isAdmin).map(({ to, label, icon: Icon, ...rest }) => (
          <li key={to}>
            <Tooltip>
              <TooltipTrigger asChild>
                <NavLink to={to} end={'end' in rest} className="nav-item" aria-label={label}>
                  <Icon className="size-[18px]" />
                </NavLink>
              </TooltipTrigger>
              <TooltipContent side="right">{label}</TooltipContent>
            </Tooltip>
          </li>
        ))}
      </ul>
      {onWorkspace && !sidebarOpen && (
        <Button variant="ghost" size="icon" aria-label="Open sidebar" onClick={() => setSidebarOpen(true)}>
          <PanelLeftOpen />
        </Button>
      )}
      <UserMenu compact />
    </nav>
  )
}
