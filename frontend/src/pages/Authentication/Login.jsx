import { useId, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CircleAlert, Eye, EyeOff, FlaskConical, GraduationCap, Loader2, Palette, ShieldCheck, TrendingUp, Users } from 'lucide-react'
import Logo from '../../components/Logo'
import { GameMascot } from '../../components/illustrations'
import { useAuth } from '../../context/AuthContext'
import { errorMessage } from '../../services/api'

const ROLES = {
  student: { label: 'Student', icon: GraduationCap, idLabel: 'Student ID', placeholder: 'e.g. DYP-STU-0001', hint: 'Your ID looks like DYP-STU-0001' },
  teacher: { label: 'Teacher', icon: Users, idLabel: 'Teacher ID', placeholder: 'e.g. DYP-TEA-001', hint: 'Your ID looks like DYP-TEA-001' },
  admin: { label: 'Admin', icon: ShieldCheck, idLabel: 'Username', placeholder: 'admin username', hint: '' },
}

const STREAM_CHIPS = [
  { icon: FlaskConical, label: 'Science', cls: 'bg-sky-100 text-blue-900' },
  { icon: TrendingUp, label: 'Commerce', cls: 'bg-amber-100 text-amber-900' },
  { icon: Palette, label: 'Arts', cls: 'bg-violet-100 text-violet-900' },
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const uid = useId()
  const [role, setRole] = useState('student')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const cfg = ROLES[role]

  async function submit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      navigate(await login(role, identifier.trim(), password), { replace: true })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <main id="main" className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      {/* Brand panel (decorative on small screens: hidden) */}
      <section aria-hidden className="relative hidden overflow-hidden bg-gradient-to-br from-brand-blue via-blue-600 to-violet-600 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-16 -top-16 h-72 w-72 rounded-full bg-fun/40 blur-3xl animate-drift" />
        <div className="absolute -bottom-20 -left-10 h-80 w-80 rounded-full bg-play/40 blur-3xl animate-drift" style={{ animationDelay: '-4s' }} />
        <Logo dark size="lg" />
        <div className="relative">
          <GameMascot className="animate-float mx-auto h-48 w-auto drop-shadow-xl" />
          <h2 className="mt-8 text-5xl font-black leading-[1.05]">Play games.<br />Discover what you&apos;re great at.</h2>
          <p className="mt-4 max-w-md text-lg text-blue-50">Four short games show how you think. We turn that into skills and career ideas to explore.</p>
          <div className="mt-6 flex flex-wrap gap-2">
            {STREAM_CHIPS.map((c) => (
              <span key={c.label} className={`chip text-sm ${c.cls}`}><c.icon className="h-4 w-4" /> {c.label}</span>
            ))}
          </div>
        </div>
        <p className="relative text-sm text-blue-100">Every stream stays open. Playing one never closes another.</p>
      </section>

      {/* Form */}
      <section className="flex items-center justify-center p-4 sm:p-8">
        <div className="clay rise-in w-full max-w-md p-6 sm:p-8">
          <div className="mb-6 flex justify-center lg:hidden"><Logo size="lg" /></div>
          <h1 className="font-display text-3xl font-black">Welcome back!</h1>
          <p className="mt-1 text-ink-soft">Sign in to keep playing.</p>

          <div role="tablist" aria-label="I am a" className="mt-6 grid grid-cols-3 gap-1.5 rounded-2xl bg-slate-100 p-1.5">
            {Object.entries(ROLES).map(([key, r]) => (
              <button key={key} role="tab" aria-selected={role === key} type="button"
                onClick={() => { setRole(key); setError('') }}
                className={`flex min-h-11 items-center justify-center gap-1.5 rounded-xl px-2 text-sm font-extrabold transition ${
                  role === key ? 'bg-white text-brand-blue shadow-sm' : 'text-ink-soft hover:text-ink'}`}>
                <r.icon className="h-4 w-4" aria-hidden /> {r.label}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="mt-6 space-y-4" noValidate>
            <div>
              <label htmlFor={`${uid}-id`} className="text-sm font-bold">{cfg.idLabel}</label>
              <input id={`${uid}-id`} className="input mt-1" value={identifier} onChange={(e) => setIdentifier(e.target.value)}
                placeholder={cfg.placeholder} autoComplete="username" autoCapitalize="characters" spellCheck={false} required />
              {cfg.hint && <p className="mt-1 text-xs text-ink-soft">{cfg.hint}</p>}
            </div>
            <div>
              <label htmlFor={`${uid}-pw`} className="text-sm font-bold">Password</label>
              <div className="relative mt-1">
                <input id={`${uid}-pw`} className="input pr-14" type={show ? 'text' : 'password'} value={password}
                  onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
                <button type="button" onClick={() => setShow((s) => !s)} aria-pressed={show}
                  aria-label={show ? 'Hide password' : 'Show password'}
                  className="absolute right-1 top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-xl text-ink-soft hover:bg-slate-100">
                  {show ? <EyeOff className="h-5 w-5" aria-hidden /> : <Eye className="h-5 w-5" aria-hidden />}
                </button>
              </div>
            </div>

            {error && (
              <p role="alert" className="flex items-start gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800">
                <CircleAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> {error}
              </p>
            )}

            <button disabled={loading || !identifier || !password} className="btn btn-primary w-full text-lg">
              {loading ? <><Loader2 className="h-5 w-5 animate-spin motion-reduce:animate-none" aria-hidden /> Signing in…</> : `Sign in as ${cfg.label}`}
            </button>
          </form>

          {role === 'student' && (
            <p className="mt-6 text-center text-sm text-ink-soft">
              New here? <Link to="/register" className="font-extrabold text-brand-blue underline-offset-4 hover:underline">Create your student account</Link>
            </p>
          )}
          {role === 'teacher' && (
            <p className="mt-6 text-center text-sm text-ink-soft">
              New teacher? <Link to="/teacher/register" className="font-extrabold text-brand-blue underline-offset-4 hover:underline">Register with your school code</Link>
            </p>
          )}
        </div>
      </section>
    </main>
  )
}
