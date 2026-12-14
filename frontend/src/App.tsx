import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { RequireAdmin, RequireAuth } from '@/components/layout/guards'
import { Skeleton } from '@/components/ui/skeleton'
import LoginPage from '@/features/auth/LoginPage'
import { AdminPage } from '@/features/admin/AdminPage'
import { EvalsPage } from '@/features/evals/EvalsPage'
import { ObservabilityPage } from '@/features/observability/ObservabilityPage'
import { SandboxesPage } from '@/features/sandboxes/SandboxesPage'
import { SettingsPage } from '@/features/settings/SettingsPage'

const WorkspacePage = lazy(() => import('@/pages/WorkspacePage'))

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route
            index
            element={
              <Suspense fallback={<Skeleton className="m-2 h-full" />}>
                <WorkspacePage />
              </Suspense>
            }
          />
          <Route path="sandboxes" element={<SandboxesPage />} />
          <Route path="observability" element={<ObservabilityPage />} />
          <Route path="evals" element={<EvalsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route element={<RequireAdmin />}>
            <Route path="admin" element={<AdminPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
