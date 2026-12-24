import { useId, useState } from 'react'
import { CircleCheck, Eye, EyeOff } from 'lucide-react'

function Box({ label, value, onChange, error, hint, show, toggle, autoComplete }) {
  const id = useId()
  const describedBy = [error && `${id}-err`, hint && `${id}-hint`].filter(Boolean).join(' ') || undefined
  return (
    <div>
      <label htmlFor={id} className="text-sm font-bold text-ink">{label}<span aria-hidden className="ml-0.5 text-rose-600">*</span></label>
      <div className="relative mt-1">
        <input id={id} className="input pr-14" type={show ? 'text' : 'password'} value={value} onChange={onChange}
          autoComplete={autoComplete} required aria-required="true" aria-invalid={error ? 'true' : undefined} aria-describedby={describedBy} />
        <button type="button" onClick={toggle} aria-pressed={show} aria-label={show ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          className="absolute right-1 top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-xl text-ink-soft hover:bg-slate-100">
          {show ? <EyeOff className="h-5 w-5" aria-hidden /> : <Eye className="h-5 w-5" aria-hidden />}
        </button>
      </div>
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">{hint}</p>}
      {error && <p id={`${id}-err`} className="mt-1 text-sm font-semibold text-rose-700">{error}</p>}
    </div>
  )
}

/** Password + "confirm password", each with its own show/hide eye. Tells the person live whether the two match. */
export default function PasswordPair({ password, confirm, onPassword, onConfirm, error, className = '' }) {
  const [showA, setShowA] = useState(false)
  const [showB, setShowB] = useState(false)
  const mismatch = confirm.length > 0 && confirm !== password
  const match = confirm.length > 0 && confirm === password
  return (
    <div className={`space-y-4 ${className}`}>
      <Box label="Password" value={password} onChange={onPassword} error={error} show={showA} toggle={() => setShowA((s) => !s)}
        hint="At least 8 characters, with letters and numbers" autoComplete="new-password" />
      <Box label="Confirm password" value={confirm} onChange={onConfirm} show={showB} toggle={() => setShowB((s) => !s)}
        error={mismatch ? 'The two passwords do not match.' : undefined} autoComplete="new-password" />
      {match && <p role="status" className="-mt-2 flex items-center gap-1 text-sm font-semibold text-emerald-700"><CircleCheck className="h-4 w-4" aria-hidden /> Passwords match</p>}
    </div>
  )
}
