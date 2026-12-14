import { ArrowUpRight } from '@phosphor-icons/react'
import SpotlightCard from '@/components/fx/SpotlightCard'
import { Skeleton } from '@/components/ui/skeleton'
import { Reveal } from '@/features/observability/Page'
import type { TemplateInfo } from '@/lib/types'
import { useUiStore } from '@/stores/ui'
import { templateIcon } from './sandboxMeta'

interface Props {
  templates: TemplateInfo[] | undefined
  loading: boolean
  onPick: (id: string) => void
}

export function TemplateGallery({ templates, loading, onPick }: Props) {
  const theme = useUiStore((s) => s.theme)
  return (
    <section aria-labelledby="tpl-title">
      <div className="section-head">
        <h2 id="tpl-title" className="section-title">Start from a template</h2>
        <span className="eyebrow">{templates?.length ?? 0} available</span>
      </div>
      <div className="tpl-grid">
        {loading && Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-32 rounded-sm" />)}
        {templates?.map((t, i) => {
          const Icon = templateIcon(t.icon, t.id)
          return (
            <Reveal key={t.id} i={i}>
              <SpotlightCard theme={theme} className="tpl-tile" intensity={0.18} spotlightSize={200} spotlightColor="rgb(239 35 60 / 16%)">
                <button type="button" className="tpl-btn" onClick={() => onPick(t.id)} aria-label={`Create from ${t.name}`}>
                  <span className="tpl-icon"><Icon className="size-4" /></span>
                  <span className="tpl-name">{t.name}</span>
                  <span className="tpl-desc">{t.description}</span>
                  <ArrowUpRight className="tpl-arrow size-4" aria-hidden />
                </button>
              </SpotlightCard>
            </Reveal>
          )
        })}
      </div>
    </section>
  )
}
