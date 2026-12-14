import type { Datasource } from '@/lib/types'

const WORKFORCE = [
  'Which critical access requests are still pending?',
  'Which teams have the most unresolved employee cases?',
  'Propose approving payroll access request AR-000001, row ID 1.',
  'Which employees are waiting for equipment?',
]
const OPERATIONS = [
  'Which critical incidents have no owner?',
  'How is Harborline Logistics performing against its service targets?',
  'In the terminal, propose queuing work order WO-000001, row ID 1, for specialist ID 1.',
  'Which managed assets have overdue patches?',
]
const GENERAL = [
  'What tables are available in this workspace?',
  'Which records need my attention?',
  'Summarize recent activity.',
  'Which issues should I investigate first?',
]

export function starters(profile?: Datasource['workspace_profile']) {
  const items = profile === 'workforce' ? WORKFORCE : profile === 'client_ops' ? OPERATIONS : GENERAL
  return items.map((q) => ({ q }))
}

export const PROMPTS = ['Ask about your data…', 'Investigate an open issue…', 'Prepare a change for review…']
