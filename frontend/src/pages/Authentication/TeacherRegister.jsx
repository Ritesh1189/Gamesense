import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CircleAlert, CircleCheck, Loader2 } from 'lucide-react'
import Logo from '../../components/Logo'
import FormField from '../../components/FormField'
import PasswordPair from '../../components/PasswordPair'
import api, { errorMessage, fieldErrors } from '../../services/api'

const initial = { school_code: '', name: '', email: '', password: '', confirm: '', class_codes: '' }

export default function TeacherRegister() {
  const [f, setF] = useState(initial)
  const [error, setError] = useState('')
  const [errs, setErrs] = useState({})
  const [done, setDone] = useState(null)
  const [loading, setLoading] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault()
    setError(''); setErrs({})
    if (f.password !== f.confirm) { setError('The two passwords do not match.'); return }
    setLoading(true)
    try {
      const class_codes = f.class_codes.split(/[\s,]+/).filter(Boolean)
      const { confirm, ...body } = f
      const { data } = await api.post('/teachers/register', { ...body, class_codes })
      setDone(data)
    } catch (err) {
      const fe = fieldErrors(err)
      setErrs(fe)
      setError(Object.keys(fe).length ? 'Please fix the highlighted fields.' : errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  if (done) {
    return (
      <main id="main" className="flex min-h-dvh items-center justify-center p-4">
        <div className="clay rise-in max-w-md p-8 text-center">
          <CircleCheck className="mx-auto h-14 w-14 text-emerald-500" aria-hidden />
          <h1 className="mt-3 font-display text-3xl font-black">Welcome aboard!</h1>
          <p className="mt-3 text-ink-soft">Your permanent Teacher ID is</p>
          <p className="my-3 rounded-2xl bg-blue-50 py-4 font-display text-3xl font-black tracking-wider text-brand-blue">{done.teacher_id}</p>
          <p className="text-sm text-ink-soft">
            You sign in with this ID. {done.classes_joined.length
              ? `You are set up with: ${done.classes_joined.join(', ')}.`
              : 'After signing in, add your classes with the class invitation code.'}
          </p>
          <Link to="/login" className="btn btn-primary mt-6">Go to login</Link>
        </div>
      </main>
    )
  }

  return (
    <main id="main" className="flex min-h-dvh items-center justify-center p-4 py-8">
      <form onSubmit={submit} noValidate className="clay rise-in w-full max-w-xl space-y-5 p-6 sm:p-8">
        <div className="flex justify-center"><Logo /></div>
        <div className="text-center">
          <h1 className="font-display text-3xl font-black">Teacher registration</h1>
          <p className="mt-1 text-ink-soft">See how your students are doing across all four games.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="School code" required value={f.school_code} onChange={set('school_code')} error={errs.school_code} hint="e.g. DYP" autoCapitalize="characters" />
          <FormField label="Full name" required value={f.name} onChange={set('name')} error={errs.name} autoComplete="name" />
          <FormField label="Email" required type="email" value={f.email} onChange={set('email')} error={errs.email} autoComplete="email" />
          <PasswordPair className="sm:col-span-2" password={f.password} confirm={f.confirm} onPassword={set('password')} onConfirm={set('confirm')} error={errs.password} />
          <FormField className="sm:col-span-2" label="Class invitation codes (optional)" value={f.class_codes} onChange={set('class_codes')}
            hint="Codes of the classes you teach, separated by commas. You can add more later." autoCapitalize="characters" />
        </div>
        {error && (
          <p role="alert" className="flex items-start gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800">
            <CircleAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> {error}
          </p>
        )}
        <button disabled={loading || !f.password || f.password !== f.confirm} className="btn btn-primary w-full text-lg">
          {loading ? <><Loader2 className="h-5 w-5 animate-spin motion-reduce:animate-none" aria-hidden /> Creating…</> : 'Create teacher account'}
        </button>
        <p className="text-center text-sm"><Link to="/login" className="font-extrabold text-brand-blue underline-offset-4 hover:underline">I already have an account</Link></p>
      </form>
    </main>
  )
}
