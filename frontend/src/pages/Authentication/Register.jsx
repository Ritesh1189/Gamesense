import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CircleAlert, CircleCheck, Loader2 } from 'lucide-react'
import Logo from '../../components/Logo'
import FormField from '../../components/FormField'
import PasswordPair from '../../components/PasswordPair'
import api, { errorMessage, fieldErrors } from '../../services/api'

const BOARDS = ['CBSE', 'State Board', 'ICSE', 'Other']
const initial = {
  name: '', roll_number: '', grade: '10', division: '', school_code: '', education_board: 'CBSE',
  invite_code: '', password: '', confirm: '', consent: false,
}

export default function Register() {
  const [f, setF] = useState(initial)
  const [error, setError] = useState('')
  const [errs, setErrs] = useState({})
  const [newId, setNewId] = useState('')
  const [loading, setLoading] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function submit(e) {
    e.preventDefault()
    setError(''); setErrs({})
    if (f.password !== f.confirm) { setError('The two passwords do not match.'); return }
    setLoading(true)
    try {
      const { confirm, ...body } = f
      const { data } = await api.post('/students/register', { ...body, roll_number: Number(f.roll_number), grade: Number(f.grade) })
      setNewId(data.student_id)
    } catch (err) {
      const fe = fieldErrors(err)
      setErrs(fe)
      setError(Object.keys(fe).length ? 'Please fix the highlighted fields.' : errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  if (newId) {
    return (
      <main id="main" className="flex min-h-dvh items-center justify-center p-4">
        <div className="clay rise-in max-w-md p-8 text-center">
          <CircleCheck className="mx-auto h-14 w-14 text-emerald-500" aria-hidden />
          <h1 className="mt-3 font-display text-3xl font-black">You&apos;re in! 🎉</h1>
          <p className="mt-3 text-ink-soft">Your permanent Student ID is</p>
          <p className="my-3 rounded-2xl bg-blue-50 py-4 font-display text-3xl font-black tracking-wider text-brand-blue">{newId}</p>
          <p className="text-sm text-ink-soft">Keep it safe. You need it to sign in, and it stays the same when you move up a class.</p>
          <Link to="/login" className="btn btn-primary mt-6">Go to login</Link>
        </div>
      </main>
    )
  }

  return (
    <main id="main" className="flex min-h-dvh items-center justify-center p-4 py-8">
      <form onSubmit={submit} noValidate className="clay rise-in w-full max-w-2xl space-y-6 p-6 sm:p-8">
        <div className="flex justify-center"><Logo /></div>
        <div className="text-center">
          <h1 className="font-display text-3xl font-black">Create your account</h1>
          <p className="mt-1 text-ink-soft">Fields marked <span className="text-rose-600">*</span> are required.</p>
        </div>

        <fieldset className="space-y-4">
          <legend className="font-display text-lg font-extrabold text-brand-blue">About you</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Full name" required value={f.name} onChange={set('name')} error={errs.name} autoComplete="name" />
            <FormField label="Roll number" required type="number" min="1" inputMode="numeric" value={f.roll_number} onChange={set('roll_number')} error={errs.roll_number} />
            <FormField label="Class" as="select" value={f.grade} onChange={set('grade')} error={errs.grade}>
              {[8, 9, 10].map((g) => <option key={g} value={g}>Class {g}</option>)}
            </FormField>
            <FormField label="Division" required value={f.division} onChange={set('division')} maxLength={5} error={errs.division} hint="For example A or B" />
          </div>
        </fieldset>

        <fieldset className="space-y-4">
          <legend className="font-display text-lg font-extrabold text-brand-blue">Your school</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="School code" required value={f.school_code} onChange={set('school_code')} error={errs.school_code} hint="Given by your school, e.g. DYP" autoCapitalize="characters" />
            <FormField label="Education board" as="select" value={f.education_board} onChange={set('education_board')} error={errs.education_board}>
              {BOARDS.map((b) => <option key={b}>{b}</option>)}
            </FormField>
            <FormField className="sm:col-span-2" label="Class invitation code" required value={f.invite_code} onChange={set('invite_code')} error={errs.invite_code}
              hint="Your teacher gives you this code for your class. District and city come from your school's record." />
          </div>
        </fieldset>

        <fieldset className="space-y-4">
          <legend className="font-display text-lg font-extrabold text-brand-blue">Your password</legend>
          <PasswordPair password={f.password} confirm={f.confirm} onPassword={set('password')} onConfirm={set('confirm')} error={errs.password} />
        </fieldset>

        <label className="flex items-start gap-3 rounded-2xl bg-blue-50 p-4 text-sm">
          <input type="checkbox" checked={f.consent} onChange={set('consent')} className="mt-1 h-5 w-5 shrink-0 accent-brand-blue" aria-describedby="consent-err" />
          <span>I confirm my school and my parent or guardian are happy for my game results to be used to show me my skills and career ideas.</span>
        </label>
        {errs.consent && <p id="consent-err" className="-mt-3 text-sm font-semibold text-rose-700">{errs.consent}</p>}

        {error && (
          <p role="alert" className="flex items-start gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800">
            <CircleAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> {error}
          </p>
        )}
        <button disabled={loading || !f.consent || !f.password || f.password !== f.confirm} className="btn btn-primary w-full text-lg">
          {loading ? <><Loader2 className="h-5 w-5 animate-spin motion-reduce:animate-none" aria-hidden /> Creating…</> : 'Create my account'}
        </button>
        <p className="text-center text-sm"><Link to="/login" className="font-extrabold text-brand-blue underline-offset-4 hover:underline">I already have an account</Link></p>
      </form>
    </main>
  )
}
