// Lazy bundle of all editor overlays (keeps Monaco diff code out of the initial chunk).
import { ApprovalDialog, FixDialog } from './SqlDialogs'
import { ExplainSheet, TranspileSheet } from './SqlSheets'
import type { SqlActions } from './useSqlActions'

export default function SqlOverlays({ a }: { a: SqlActions }) {
  return (
    <>
      <ApprovalDialog a={a} />
      <FixDialog a={a} />
      <ExplainSheet a={a} />
      <TranspileSheet a={a} />
    </>
  )
}
