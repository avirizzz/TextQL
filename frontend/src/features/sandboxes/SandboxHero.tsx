import { Camera, Copy, Cube, Plus, ShieldCheck } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { PageHeader, Reveal } from '@/features/observability/Page'

const POINTS = [
  { icon: Cube, title: 'Isolated copies', text: 'Writable SQLite databases that never touch your connected sources.' },
  { icon: ShieldCheck, title: 'Approval on every write', text: 'INSERT, UPDATE and DDL wait for a human yes, in chat, SQL or shell.' },
  { icon: Camera, title: 'Snapshots', text: 'Save a point in time and roll back with one click.' },
]

interface Props {
  onCreate: () => void
  onClone: () => void
}

export function SandboxHero({ onCreate, onClone }: Props) {
  return (
    <>
      <PageHeader
        icon={Cube}
        eyebrow="writable workspace"
        title="Sandboxes"
        description="Experiment safely. A sandbox is an isolated, writable copy of a dataset where TextQL can create tables and change rows once you approve."
        actions={
          <>
            <Button variant="outline" onClick={onClone}>
              <Copy /> Clone a database
            </Button>
            <Button onClick={onCreate}>
              <Plus /> New sandbox
            </Button>
          </>
        }
      />
      <Reveal i={1}>
        <ul className="sbx-points">
          {POINTS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="sbx-point">
              <Icon className="size-4 text-primary" aria-hidden />
              <div>
                <p className="text-sm font-medium">{title}</p>
                <p className="text-xs text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </Reveal>
    </>
  )
}
