import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CircleAlert, CircleCheck, Loader2 } from 'lucide-react'
import Logo from '../../components/Logo'
import api from '../../services/api'

/** Public page opened by the QR code on a report. It shows NO student information. */
export default function VerifyReport() {
  const { code } = useParams()
  const [state, setState] = useState({ status: 'loading' })

  useEffect(() => {
    api.get(`/reports/verify/${encodeURIComponent(code)}`)
      .then((r) => setState({ status: r.data.valid ? 'valid' : 'altered', data: r.data }))
      .catch((e) => setState({ status: e?.response?.status === 404 ? 'unknown' : 'error', data: e?.response?.data }))
  }, [code])

  const view = {
    valid: { icon: CircleCheck, tone: 'text-emerald-600', title: 'Genuine GameSense report', text: state.data?.message },
    altered: { icon: CircleAlert, tone: 'text-rose-600', title: 'Do not rely on this report', text: state.data?.message },
    unknown: { icon: CircleAlert, tone: 'text-rose-600', title: 'Report not found', text: 'No report has this verification code. Check that the code was typed or scanned correctly.' },
    error: { icon: CircleAlert, tone: 'text-amber-600', title: 'Could not check right now', text: 'Please try again in a moment.' },
  }[state.status]

  return (
    <main id="main" className="flex min-h-dvh items-center justify-center p-4">
      <div className="clay rise-in w-full max-w-md p-8 text-center">
        <div className="mb-5 flex justify-center"><Logo /></div>
        {state.status === 'loading' ? (
          <p className="flex items-center justify-center gap-2 text-ink-soft" role="status"><Loader2 className="h-5 w-5 animate-spin motion-reduce:animate-none" aria-hidden /> Checking the report…</p>
        ) : (
          <div role="status">
            <view.icon className={`mx-auto h-14 w-14 ${view.tone}`} aria-hidden />
            <h1 className="mt-3 font-display text-2xl font-black">{view.title}</h1>
            <p className="mt-2 text-ink-soft">{view.text}</p>
            {state.data?.issued_on && (
              <dl className="mt-5 space-y-2 rounded-2xl bg-slate-50 p-4 text-left text-sm">
                <div className="flex justify-between gap-3"><dt className="font-bold">Issued on</dt><dd>{state.data.issued_on}</dd></div>
                <div className="flex justify-between gap-3"><dt className="font-bold">Issued by</dt><dd>{state.data.issuer}</dd></div>
                <div><dt className="font-bold">Data fingerprint</dt><dd className="mt-1 break-all font-mono text-xs">{state.data.data_fingerprint}</dd></div>
              </dl>
            )}
            {state.data?.issued_on && <p className="mt-5 text-xs text-ink-soft">Compare the data fingerprint with the one printed on page 6 of the report. This page never shows a student&apos;s name or details.</p>}
          </div>
        )}
        <Link to="/login" className="mt-6 inline-block text-sm font-extrabold text-brand-blue underline-offset-4 hover:underline">Go to GameSense</Link>
      </div>
    </main>
  )
}
