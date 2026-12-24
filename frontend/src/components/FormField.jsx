import { useId } from 'react'

/** Labelled field with helper text and an error tied to the input (aria-describedby / aria-invalid). */
export default function FormField({ label, hint, error, required, as = 'input', children, className = '', ...props }) {
  const id = useId()
  const describedBy = [error && `${id}-err`, hint && `${id}-hint`].filter(Boolean).join(' ') || undefined
  const Tag = as
  return (
    <div className={className}>
      <label htmlFor={id} className="text-sm font-bold text-ink">
        {label}{required && <span aria-hidden className="ml-0.5 text-rose-600">*</span>}
      </label>
      <Tag id={id} className="input mt-1" aria-invalid={error ? 'true' : undefined} aria-describedby={describedBy}
        aria-required={required || undefined} required={required} {...props}>{children}</Tag>
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">{hint}</p>}
      {error && <p id={`${id}-err`} className="mt-1 text-sm font-semibold text-rose-700">{error}</p>}
    </div>
  )
}
