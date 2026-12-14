import { Moon, SignOut, Sun } from '@phosphor-icons/react'
import { useNavigate } from 'react-router'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

export function UserMenu({ compact = false }: { compact?: boolean }) {
  const user = useSessionStore((s) => s.user)
  const logout = useSessionStore((s) => s.logout)
  const { theme, toggleTheme } = useUiStore()
  const navigate = useNavigate()
  if (!user) return null
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="user-menu-trigger" aria-label="User menu">
        <Avatar className="size-7 rounded-sm">
          <AvatarFallback className="accent-gradient-bg rounded-sm text-xs font-semibold text-primary-foreground">
            {user.username.slice(0, 2).toUpperCase()}
          </AvatarFallback>
        </Avatar>
        {!compact && (
          <span className="min-w-0 text-left">
            <span className="block truncate text-sm">{user.username}</span>
            <span className="eyebrow block">{user.role}</span>
          </span>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-52">
        <DropdownMenuLabel className="mono text-xs">{user.username} · {user.role}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={toggleTheme}>
          {theme === 'dark' ? <Sun /> : <Moon />} {theme === 'dark' ? 'White theme' : 'Dark theme'}
        </DropdownMenuItem>
        <DropdownMenuItem
          onSelect={async () => {
            await logout()
            navigate('/login')
          }}
        >
          <SignOut /> Log out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
