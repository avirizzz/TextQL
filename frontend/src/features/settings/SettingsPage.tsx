import { useQuery } from '@tanstack/react-query'
import { GearSix } from '@phosphor-icons/react'
import { Skeleton } from '@/components/ui/skeleton'
import { Page, PageHeader, Reveal } from '@/features/observability/Page'
import { api } from '@/lib/api'
import { DEFAULT_PREFS } from '@/lib/types'
import { MemoryList } from './MemoryList'
import { PreferencesForm } from './PreferencesForm'
import { SecurityCard, ThemeCard } from './SideCards'
import './settings.css'

export function SettingsPage() {
  const prefs = useQuery({ queryKey: ['prefs'], queryFn: api.prefs })
  const saved = { ...DEFAULT_PREFS, ...prefs.data }
  return (
    <Page label="Settings">
      <PageHeader
        icon={GearSix}
        eyebrow="you"
        title="Settings"
        description="Tune how the agent answers, review what it remembers about you, and check your access."
      />
      <div className="set-layout">
        <Reveal i={1}>
          {prefs.isLoading ? <Skeleton className="h-[34rem] rounded-sm" /> : (
            <PreferencesForm key={JSON.stringify(saved)} initial={saved} />
          )}
        </Reveal>
        <Reveal i={2} className="flex flex-col gap-4">
          <ThemeCard />
          <SecurityCard />
        </Reveal>
      </div>
      <Reveal i={3}><MemoryList /></Reveal>
    </Page>
  )
}
