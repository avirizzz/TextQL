import { Moon, SidebarSimple, Sun } from '@phosphor-icons/react'
import { NavLink, useLocation } from 'react-router'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useUiStore } from '@/stores/ui'
import { LogoMark } from './Logo'
import { NAV_ITEMS } from './nav-items'
import { UserMenu } from './UserMenu'

export function NavRail({ openCompactSidebar }: { openCompactSidebar?: () => void }) {
  const { sidebarOpen, setSidebarOpen, theme, toggleTheme } = useUiStore()
  const onChat = useLocation().pathname === '/'
  return (
    <nav className="nav-rail" aria-label="Main">
      <LogoMark className="size-8" />
      <ul className="flex flex-1 flex-col items-center gap-1.5 pt-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon, ...rest }) => (
          <li key={to}>
            <Tooltip>
              <TooltipTrigger asChild>
                <NavLink to={to} end={'end' in rest} className="nav-item" aria-label={label}>
                  <Icon className="size-[19px]" />
                </NavLink>
              </TooltipTrigger>
              <TooltipContent side="right">{label}</TooltipContent>
            </Tooltip>
          </li>
        ))}
      </ul>
      {onChat && (openCompactSidebar || !sidebarOpen) && (
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Open sidebar" id={openCompactSidebar ? 'open-compact-sidebar' : undefined}
              onClick={openCompactSidebar ?? (() => setSidebarOpen(true))}>
              <SidebarSimple className="size-[18px]" />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="right">Show sidebar</TooltipContent>
        </Tooltip>
      )}
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            aria-label={theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
            onClick={toggleTheme}
          >
            {theme === 'light' ? <Moon className="size-[18px]" /> : <Sun className="size-[18px]" />}
          </Button>
        </TooltipTrigger>
        <TooltipContent side="right">{theme === 'light' ? 'Dark mode' : 'White mode'}</TooltipContent>
      </Tooltip>
      <UserMenu compact />
    </nav>
  )
}
