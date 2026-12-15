import { Plugs } from '@phosphor-icons/react'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Page, PageHeader } from '@/features/observability/Page'
import { ActivityPanel } from './ActivityPanel'
import { ConnectCard } from './ConnectCard'
import { ProposalsPanel } from './ProposalsPanel'
import { useMcpProposals } from './useMcp'
import './integrations.css'

export function IntegrationsPage() {
  const pending = useMcpProposals().data?.filter((p) => p.status === 'pending').length ?? 0
  return (
    <Page label="Integrations">
      <PageHeader
        icon={Plugs}
        eyebrow="model context protocol"
        title="Integrations"
        description="Connect Claude, Cursor or any MCP client. Reads are guarded; every change waits for your approval."
      />
      <Tabs defaultValue="connect" className="gap-4">
        <TabsList>
          <TabsTrigger value="connect">Connect</TabsTrigger>
          <TabsTrigger value="proposals">Proposals{pending > 0 && <span className="mcp-badge">{pending}</span>}</TabsTrigger>
          <TabsTrigger value="activity">Activity</TabsTrigger>
        </TabsList>
        <TabsContent value="connect"><ConnectCard /></TabsContent>
        <TabsContent value="proposals"><ProposalsPanel /></TabsContent>
        <TabsContent value="activity"><ActivityPanel /></TabsContent>
      </Tabs>
    </Page>
  )
}
