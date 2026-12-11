import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { get, post, type Me } from '../api'
import { Logo } from '../Layout'
import { Button, ErrorBox, Field, Input, Spinner } from '../ui'

function Shell({ title, subtitle, children }: { title: string; subtitle?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-slate-50 px-4 py-12">
      <Link to="/" className="mb-8"><Logo /></Link>
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold text-ink">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
    </div>
  )
}

function useFinish() {
  const qc = useQueryClient()
  const nav = useNavigate()
  return (me: Me, next?: string | null) => {
    qc.clear()
    qc.setQueryData(['me'], me)
    nav(next && next.startsWith('/app') ? next : '/app', { replace: true })
  }
}

export function Login() {
  const [params] = useSearchParams()
  const finish = useFinish()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      finish(await post<Me>('/auth/login', { email, password }), params.get('next'))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Shell title="Sign in" subtitle={<>New to SiteGuard? <Link className="font-medium text-brand-700" to="/signup">Create a company account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Work email"><Input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <ErrorBox error={error} />
        <Button type="submit" loading={busy} className="w-full">Sign in</Button>
        <p className="text-center text-xs text-slate-500">Forgot your password? Ask your company admin for a reset link.</p>
      </form>
    </Shell>
  )
}

export function Signup() {
  const finish = useFinish()
  const [form, setForm] = useState({ company: '', name: '', email: '', password: '' })
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      finish(await post<Me>('/auth/signup', form))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Shell title="Create your company account" subtitle={<>Already have an account? <Link className="font-medium text-brand-700" to="/login">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Company name"><Input required minLength={2} value={form.company} onChange={set('company')} placeholder="e.g. Al Noor Contracting LLC" /></Field>
        <Field label="Your name"><Input required value={form.name} onChange={set('name')} autoComplete="name" /></Field>
        <Field label="Work email"><Input type="email" required value={form.email} onChange={set('email')} autoComplete="email" /></Field>
        <Field label="Password" hint="At least 10 characters, mixing letters with numbers or symbols.">
          <Input type="password" required minLength={10} value={form.password} onChange={set('password')} autoComplete="new-password" />
        </Field>
        <ErrorBox error={error} />
        <Button type="submit" loading={busy} className="w-full">Create account</Button>
        <p className="text-xs text-slate-500">You become the owner of the company account and can invite your team.</p>
      </form>
    </Shell>
  )
}

interface LinkInfo { kind: 'invite' | 'reset'; email: string; role: string; company: string; account_exists: boolean }

export function AcceptLink() {
  const { token = '' } = useParams()
  const isReset = useLocation().pathname.startsWith('/reset')
  const finish = useFinish()
  const info = useQuery({ queryKey: ['link', token], queryFn: () => get<LinkInfo>(`/auth/links/${token}`), retry: false })
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  if (info.isLoading) return <Shell title="Checking your link…"><Spinner /></Shell>
  if (info.error || !info.data) return <Shell title="Link not valid"><ErrorBox error={info.error} /><Link to="/login" className="mt-4 block text-sm text-brand-700">Go to sign in</Link></Shell>
  const d = info.data
  const existing = d.kind === 'invite' && d.account_exists

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      finish(await post<Me>(`/auth/links/${token}/accept`, { name, password }))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Shell
      title={isReset || d.kind === 'reset' ? 'Set a new password' : `Join ${d.company}`}
      subtitle={d.kind === 'invite' ? <>You were invited as <b className="capitalize">{d.role}</b> with {d.email}.</> : <>For {d.email}</>}
    >
      <form onSubmit={submit} className="space-y-4">
        {d.kind === 'invite' && !existing && <Field label="Your name"><Input required value={name} onChange={(e) => setName(e.target.value)} /></Field>}
        <Field label={existing ? 'Password of your existing SiteGuard account' : 'New password'} hint={existing ? undefined : 'At least 10 characters, mixing letters with numbers or symbols.'}>
          <Input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={existing ? 'current-password' : 'new-password'} />
        </Field>
        <ErrorBox error={error} />
        <Button type="submit" loading={busy} className="w-full">{d.kind === 'reset' ? 'Save password and sign in' : 'Join company'}</Button>
      </form>
    </Shell>
  )
}
