import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { RequireAdmin, RequireAuth } from '@/components/layout/guards'
import { Skeleton } from '@/components/ui/skeleton'
import LoginPage from '@/features/auth/LoginPage'
import { AdminPage } from '@/features/admin/AdminPage'
import { DatabaseWorkspacePage } from '@/features/database/DatabaseWorkspacePage'
import { IntegrationsPage } from '@/features/integrations/IntegrationsPage'
import { EvalsPage } from '@/features/evals/EvalsPage'
import { ObservabilityPage } from '@/features/observability/ObservabilityPage'
import { SandboxesPage } from '@/features/sandboxes/SandboxesPage'
import { SettingsLayout } from '@/features/settings/SettingsLayout'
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
          <Route path="workspace" element={<DatabaseWorkspacePage />} />
          <Route path="settings" element={<SettingsLayout />}>
            <Route index element={<SettingsPage />} />
            <Route path="sandboxes" element={<SandboxesPage />} />
            <Route path="observability" element={<ObservabilityPage />} />
            <Route path="evals" element={<EvalsPage />} />
            <Route path="integrations" element={<IntegrationsPage />} />
            <Route element={<RequireAdmin />}>
              <Route path="admin" element={<AdminPage />} />
            </Route>
          </Route>
          <Route path="sandboxes" element={<Navigate to="/settings/sandboxes" replace />} />
          <Route path="observability" element={<Navigate to="/settings/observability" replace />} />
          <Route path="evals" element={<Navigate to="/settings/evals" replace />} />
          <Route path="admin" element={<Navigate to="/settings/admin" replace />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
