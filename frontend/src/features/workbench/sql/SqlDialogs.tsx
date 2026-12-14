// Modal flows: write approval (destructive-aware) and the "Fix with AI" before/after diff.
import { ShieldWarning, Sparkle } from '@phosphor-icons/react'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { SqlDiff } from './ReadonlySql'
import type { SqlActions } from './useSqlActions'

export function ApprovalDialog({ a }: { a: SqlActions }) {
  const req = a.approval
  const destructive = req?.validation.destructive
  return (
    <AlertDialog open={!!req} onOpenChange={(o) => !o && a.closeApproval()}>
      <AlertDialogContent className="wb-approval">
        <AlertDialogHeader>
          <AlertDialogTitle className="flex items-center gap-2">
            <ShieldWarning className={destructive ? 'text-destructive' : 'text-warning'} />
            Approve {req?.statements.length ?? 0} write statement(s)?
          </AlertDialogTitle>
          <AlertDialogDescription>
            This changes data in the sandbox. A snapshot lets you restore it afterwards.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {destructive && (
          <p className="wb-warnline" data-tone="error">
            Destructive: includes DROP, or DELETE/UPDATE without a WHERE clause.
          </p>
        )}
        <ol className="wb-stmts mono">
          {req?.statements.map((s, i) => <li key={i}><span className="num">{i + 1}</span><code>{s}</code></li>)}
        </ol>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction variant={destructive ? 'destructive' : 'default'} onClick={() => void a.approve()}>
            Approve &amp; run
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export function FixDialog({ a }: { a: SqlActions }) {
  const fix = a.fix
  return (
    <Dialog open={!!fix} onOpenChange={(o) => !o && a.closeFix()}>
      <DialogContent className="wb-fix sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Sparkle className="text-primary" />Suggested fix</DialogTitle>
          <DialogDescription>{fix?.explanation}</DialogDescription>
        </DialogHeader>
        <div className="wb-diff">
          <div className="wb-diff-labels eyebrow"><span>before</span><span>after</span></div>
          {fix && <SqlDiff before={fix.before} after={fix.sql} />}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={a.closeFix}>Discard</Button>
          <Button
            className="accent-gradient-bg"
            onClick={() => {
              fix?.apply(fix.sql)
              a.closeFix()
            }}
          >
            Accept fix
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
