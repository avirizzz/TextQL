import { useEffect, useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { Lock, ShieldCheck, SpinnerGap, TerminalWindow } from '@phosphor-icons/react'
import { toast } from 'sonner'
import DecryptedText from '@/components/fx/DecryptedText'
import ShinyText from '@/components/fx/ShinyText'
import SpotlightCard from '@/components/fx/SpotlightCard'
import { Spotlight } from '@/components/fx/spotlight-new'
import { LogoMark } from '@/components/layout/Logo'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { errorMessage } from '@/lib/http'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { fieldErrors, loginSchema } from './loginSchema'
import './login.css'

export default function LoginPage() {
  const { status, fetchMe, login } = useSessionStore()
  const theme = useUiStore((s) => s.theme)
  const navigate = useNavigate()
  const [values, setValues] = useState({ username: '', password: '' })
  const [errors, setErrors] = useState<ReturnType<typeof fieldErrors>>({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (status === 'unknown') fetchMe().catch(() => undefined)
  }, [status, fetchMe])

  if (status === 'authed') return <Navigate to="/" replace />

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const errs = fieldErrors(values)
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    try {
      const parsed = loginSchema.parse(values)
      await login(parsed.username, parsed.password)
      navigate('/', { replace: true })
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const bind = (k: 'username' | 'password') => ({
    value: values[k],
    'aria-invalid': !!errors[k],
    'aria-describedby': errors[k] ? `${k}-err` : undefined,
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setValues((v) => ({ ...v, [k]: e.target.value })),
  })

  return (
    <div className="login-page">
      <Spotlight
        gradientFirst="radial-gradient(68.54% 68.72% at 55.02% 31.46%, hsla(353, 86%, 54%, .11) 0, hsla(353, 86%, 45%, .03) 50%, hsla(353, 86%, 40%, 0) 80%)"
        gradientSecond="radial-gradient(50% 50% at 50% 50%, hsla(0, 0%, 100%, .05) 0, hsla(353, 86%, 54%, .02) 80%, transparent 100%)"
        gradientThird="radial-gradient(50% 50% at 50% 50%, hsla(353, 86%, 54%, .05) 0, hsla(0, 0%, 100%, .01) 80%, transparent 100%)"
      />
      <main className="login-content">
        <header className="login-hero">
          <LogoMark className="size-14" />
          <h1 className="login-title" aria-label="TextQL">
            <DecryptedText
              text="TextQL" animateOn="view" speed={60} maxIterations={14} sequential
              className="text-foreground" encryptedClassName="text-primary"
            />
          </h1>
          <ShinyText text="Ask your data. Get verified SQL." className="login-tagline" speed={4} />
        </header>

        <SpotlightCard className="login-card" theme={theme} spotlightColor="rgb(239 35 60 / 16%)">
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            <div className="field">
              <Label htmlFor="username">Username</Label>
              <Input id="username" autoComplete="username" autoFocus placeholder="analyst" {...bind('username')} />
              {errors.username && <p id="username-err" className="field-err" role="alert">{errors.username}</p>}
            </div>
            <div className="field">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" autoComplete="current-password" placeholder="••••••••••" {...bind('password')} />
              {errors.password && <p id="password-err" className="field-err" role="alert">{errors.password}</p>}
            </div>
            <Button type="submit" size="lg" disabled={busy} className="accent-gradient-bg">
              {busy ? <SpinnerGap className="animate-spin" /> : <TerminalWindow />}
              {busy ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        </SpotlightCard>

        <p className="login-trust">
          <Lock className="size-3.5" /> read-only by default
          <span aria-hidden="true">·</span>
          <ShieldCheck className="size-3.5" /> audited
          <span aria-hidden="true">·</span> sandboxed writes
        </p>
      </main>
    </div>
  )
}
