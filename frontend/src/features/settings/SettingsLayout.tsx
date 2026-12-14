import { NavLink, Outlet } from 'react-router'
import { SETTINGS_NAV_ITEMS } from '@/components/layout/nav-items'
import { useSessionStore } from '@/stores/session'
import './settings.css'

export function SettingsLayout() {
  const isAdmin = useSessionStore((s) => s.user?.role === 'admin')
  return (
    <div className="set-shell">
      <nav className="set-subnav" aria-label="Settings sections">
        <span className="eyebrow mr-2 hidden sm:inline">Settings</span>
        <div className="set-subnav-links">
          {SETTINGS_NAV_ITEMS.filter((i) => !('admin' in i) || isAdmin).map(({ to, label, icon: Icon, ...rest }) => (
            <NavLink key={to} to={to} end={'end' in rest} className="set-subnav-link">
              <Icon className="size-3.5" />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
      <div className="set-body">
        <Outlet />
      </div>
    </div>
  )
}
