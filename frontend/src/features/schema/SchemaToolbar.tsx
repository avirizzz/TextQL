// Floating toolbar over the diagram: search, layout direction, fit, PNG export, stats.
import { useReactFlow } from '@xyflow/react'
import { ArrowsHorizontal, ArrowsVertical, DownloadSimple, FrameCorners, MagnifyingGlass } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Rows, Graph } from '@phosphor-icons/react'
import type { Dir, View } from './schemaTypes'

interface Props {
  search: string
  onSearch: (v: string) => void
  view: View
  onView: (v: View) => void
  dir: Dir
  onDir: (d: Dir) => void
  shown: number
  total: number
  edges: number
  onExport: () => void
}

export function SchemaToolbar({ search, onSearch, view, onView, dir, onDir, shown, total, edges, onExport }: Props) {
  const { fitView } = useReactFlow()
  return (
    <div className="er-toolbar glass">
      <div className="er-search">
        <MagnifyingGlass />
        <Input value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Filter tables or columns…" aria-label="Filter tables" />
      </div>
      <ToggleGroup type="single" size="sm" variant="outline" value={view} onValueChange={(v) => v && onView(v as View)} aria-label="Diagram style">
        <ToggleGroupItem value="simple" aria-label="Simple view" title="Simple, plain-language view"><Rows /> Simple</ToggleGroupItem>
        <ToggleGroupItem value="er" aria-label="ER view" title="Technical ER diagram"><Graph /> ER</ToggleGroupItem>
      </ToggleGroup>
      <ToggleGroup type="single" size="sm" variant="outline" value={dir} onValueChange={(v) => v && onDir(v as Dir)} aria-label="Layout direction">
        <ToggleGroupItem value="LR" aria-label="Left to right" title="Left to right"><ArrowsHorizontal /></ToggleGroupItem>
        <ToggleGroupItem value="TB" aria-label="Top to bottom" title="Top to bottom"><ArrowsVertical /></ToggleGroupItem>
      </ToggleGroup>
      <Button variant="ghost" size="icon-sm" onClick={() => void fitView({ padding: 0.18, duration: 400 })} aria-label="Fit view" title="Fit view">
        <FrameCorners />
      </Button>
      <Button variant="ghost" size="icon-sm" onClick={onExport} aria-label="Export PNG" title="Export PNG"><DownloadSimple /></Button>
      <span className="er-stats eyebrow num">{shown}/{total} tables · {edges} fk</span>
    </div>
  )
}
