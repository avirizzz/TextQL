import { useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, FingerprintSimple, Key } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { useSessionStore } from '@/stores/session'
import { useWorkspaceStore } from '@/stores/workspace'
import './enterprise.css'

export function WorkforceGate({ children }: { children: ReactNode }) {
  const ds = useWorkspaceStore((s) => s.datasources.find((d) => d.id === s.activeDatasourceId))
  return ds?.workspace_profile === 'workforce'
    ? <WorkforceAccess key={ds.id} id={ds.id}>{children}</WorkforceAccess>
    : children
}

function WorkforceAccess({ id, children }: { id: string; children: ReactNode }) {
  const account = useSessionStore((s) => s.user)
  const qc = useQueryClient()
  const queryKey = ['workforce-access', account?.id, id]
  const access = useQuery({ queryKey, queryFn: () => api.workforceAccess(id), retry: false })
  const [passkey, setPasskey] = useState('')
  const [employee, setEmployee] = useState('')
  const [copied, setCopied] = useState(false)
  const [copyError, setCopyError] = useState(false)
  const issue = useMutation({ mutationFn: () => api.employeePasskey(id, employee.trim()),
    onMutate: () => { setCopied(false); setCopyError(false) } })
  const unlock = useMutation({
    mutationFn: () => api.unlockWorkforce(id, passkey.trim()),
    onSuccess: (data) => {
      setPasskey('')
      issue.reset()
      qc.setQueryData(queryKey, data)
    },
  })
  const submit = (e: FormEvent) => { e.preventDefault(); if (passkey.trim()) unlock.mutate() }

  if (access.data?.unlocked) return children
  return (
    <section className="enterprise-gate" aria-label="Workforce access">
      <div className="enterprise-access-card panel">
        <span className="enterprise-icon"><FingerprintSimple /></span>
        <h2>Unlock your employee agent</h2>
        <p>Enter your assigned passkey to open Workforce Management chat.</p>
        <form className="enterprise-form" onSubmit={submit}>
          <label htmlFor="employee-passkey">Employee passkey</label>
          <Input id="employee-passkey" type="password" autoComplete="off" value={passkey}
            onChange={(e) => setPasskey(e.target.value)} required />
          <Button disabled={!passkey.trim() || unlock.isPending || access.isPending}>
            <Key /> {unlock.isPending ? 'Checking…' : 'Unlock agent'}
          </Button>
        </form>
        {(access.error || unlock.error) && <p role="alert" className="enterprise-error">{errorMessage(access.error ?? unlock.error)}</p>}
        {account?.role === 'admin' && (
          <details className="enterprise-enroll">
            <summary>Assign or replace an employee passkey</summary>
            <form className="enterprise-form" onSubmit={(e) => { e.preventDefault(); issue.mutate() }}>
              <label htmlFor="enroll-employee">Employee code for this account</label>
              <Input id="enroll-employee" value={employee} placeholder="EMP-000001" autoComplete="off"
                required pattern="[Ee][Mm][Pp]-[0-9]{6}" onChange={(e) => setEmployee(e.target.value)} />
              <Button type="submit" variant="outline" disabled={issue.isPending}>Issue passkey</Button>
            </form>
            {issue.data && <div className="enterprise-keyline">
              <Button variant="outline" size="sm" onClick={async () => {
                try { await navigator.clipboard.writeText(issue.data.passkey); setCopied(true) }
                catch { setCopyError(true) }
              }}><Copy /> {copied ? 'Copied' : 'Copy employee passkey'}</Button>
              <span role="status">{copyError ? 'Clipboard unavailable. Reveal to copy.' : 'The passkey is shown once.'}</span>
              <details><summary>Reveal passkey</summary><code className="enterprise-code">{issue.data.passkey}</code></details>
            </div>}
            {issue.error && <p role="alert" className="enterprise-error">{errorMessage(issue.error)}</p>}
          </details>
        )}
      </div>
    </section>
  )
}
