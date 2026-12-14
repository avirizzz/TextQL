import { useEffect, useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { Loader2, LockKeyhole, ShieldCheck, Terminal } from 'lucide-react'
import { toast } from 'sonner'
import { BackgroundBeams } from '@/components/fx/background-beams'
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
      <BackgroundBeams className="login-beams" />
      <Spotlight />
      <main className="login-content">
        <header className="login-hero">
          <LogoMark className="size-14" />
          <h1 className="login-title" aria-label="TextQL">
            <DecryptedText
              text="TextQL" animateOn="view" speed={60} maxIterations={14} sequential
              className="accent-gradient-text" encryptedClassName="text-muted-foreground"
            />
          </h1>
          <ShinyText text="Ask your data. Get verified SQL." className="login-tagline" speed={4} />
        </header>

        <SpotlightCard className="login-card" theme={theme} spotlightColor="rgb(34 211 238 / 18%)">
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
              {busy ? <Loader2 className="animate-spin" /> : <Terminal />}
              {busy ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        </SpotlightCard>

        <p className="login-trust">
          <LockKeyhole className="size-3.5" /> read-only by default
          <span aria-hidden="true">·</span>
          <ShieldCheck className="size-3.5" /> audited
          <span aria-hidden="true">·</span> sandboxed writes
        </p>
      </main>
    </div>
  )
}
