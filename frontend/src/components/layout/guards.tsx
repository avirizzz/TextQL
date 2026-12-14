import { useEffect } from 'react'
import { Navigate, Outlet } from 'react-router'
import { LogoMark } from './Logo'
import { useSessionStore } from '@/stores/session'

function Splash() {
  return (
    <div className="grid min-h-svh place-items-center" role="status" aria-label="Loading">
      <LogoMark className="size-12" />
    </div>
  )
}

/** Calls /api/auth/me once, then renders children for authenticated users only. */
export function RequireAuth() {
  const status = useSessionStore((s) => s.status)
  const fetchMe = useSessionStore((s) => s.fetchMe)
  useEffect(() => {
    if (status === 'unknown') fetchMe().catch(() => undefined)
  }, [status, fetchMe])
  if (status === 'unknown' || status === 'loading') return <Splash />
  if (status === 'anon') return <Navigate to="/login" replace />
  return <Outlet />
}

export function RequireAdmin() {
  const role = useSessionStore((s) => s.user?.role)
  return role === 'admin' ? <Outlet /> : <Navigate to="/" replace />
}
