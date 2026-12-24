import { useCallback, useEffect, useState } from 'react'
import { CircleAlert, CircleCheck, Download, FilePlus2, FileText, Loader2, ShieldCheck } from 'lucide-react'
import api, { errorMessage } from '../services/api'
import { blobErrorMessage, downloadReport, formatWhen } from '../services/reports'

/** "My report": create the six-page PDF from finished games, list earlier reports, download them. */
export default function ReportsSection({ studentId, canCreate }) {
  const [reports, setReports] = useState(null)
  const [creating, setCreating] = useState(false)
  const [busyId, setBusyId] = useState('')
  const [message, setMessage] = useState(null) // { kind: 'ok' | 'error', text, reportId? }

  const load = useCallback(() => {
    api.get('/students/reports').then((r) => setReports(r.data)).catch((e) => setMessage({ kind: 'error', text: errorMessage(e) }))
  }, [])
  useEffect(load, [load])

  async function create() {
    setCreating(true)
    setMessage(null)
    try {
      const { data } = await api.post(`/reports/generate/${studentId}`, {})
      setMessage({ kind: 'ok', text: 'Your report is ready.', reportId: data.report_id })
      load()
    } catch (e) {
      setMessage({ kind: 'error', text: errorMessage(e) })
    } finally {
      setCreating(false)
    }
  }

  async function get(reportId) {
    setBusyId(reportId)
    try {
      await downloadReport(reportId)
    } catch (e) {
      setMessage({ kind: 'error', text: await blobErrorMessage(e) })
    } finally {
      setBusyId('')
    }
  }

  return (
    <section aria-labelledby="reports-h">
      <h2 id="reports-h" className="font-display text-3xl font-black">My report</h2>
      <div className="clay-sm mt-4 p-5 sm:p-6">
        <p className="text-ink-soft">
          Create a six-page PDF with your skills, strengths and career ideas to share with your family and teachers.
          It is made only from the games you have finished, so play more and create a new one to see how you grow.
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button onClick={create} disabled={creating || !canCreate} className="btn btn-primary">
            {creating ? <><Loader2 className="h-5 w-5 animate-spin motion-reduce:animate-none" aria-hidden /> Creating your report…</>
              : <><FilePlus2 className="h-5 w-5" aria-hidden /> Create my report (PDF)</>}
          </button>
          {!canCreate && <span className="text-sm font-semibold text-ink-soft">Finish a game first to unlock your report.</span>}
        </div>

        <div aria-live="polite">
          {message?.kind === 'ok' && (
            <p className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl bg-emerald-50 p-3 text-sm font-semibold text-emerald-900">
              <CircleCheck className="h-5 w-5 shrink-0" aria-hidden /> {message.text}
              <button onClick={() => get(message.reportId)} disabled={busyId === message.reportId} className="btn btn-ghost !min-h-10 !py-1.5 text-sm">
                <Download className="h-4 w-4" aria-hidden /> Download now
              </button>
            </p>
          )}
          {message?.kind === 'error' && (
            <p role="alert" className="mt-4 flex items-start gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800">
              <CircleAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> {message.text}
            </p>
          )}
        </div>

        {reports === null ? (
          <div className="mt-5 h-16 animate-pulse rounded-2xl bg-slate-100 motion-reduce:animate-none" aria-label="Loading your reports" />
        ) : reports.length > 0 && (
          <ul className="mt-5 space-y-3" aria-label="My earlier reports">
            {reports.map((r) => (
              <li key={r.report_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-slate-100 p-3">
                <div className="flex items-start gap-3">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-100 text-brand-blue"><FileText className="h-6 w-6" aria-hidden /></span>
                  <div>
                    <p className="font-display text-lg font-black leading-tight">Report from {formatWhen(r.generated_at)}</p>
                    <p className="text-sm text-ink-soft">
                      {r.games_completed} game{r.games_completed === 1 ? '' : 's'} · {r.skills_measured} skill{r.skills_measured === 1 ? '' : 's'} measured
                      {r.generated_by !== 'student' && ` · made by your ${r.generated_by}`}
                    </p>
                    <p className="mt-0.5 flex items-center gap-1 text-xs font-bold text-ink-soft">
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden /> Verification code <span className="font-mono">{r.verification_code}</span>
                    </p>
                  </div>
                </div>
                <button onClick={() => get(r.report_id)} disabled={busyId === r.report_id} className="btn btn-ghost text-sm" aria-label={`Download the report from ${formatWhen(r.generated_at)}`}>
                  {busyId === r.report_id ? <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden /> : <Download className="h-4 w-4" aria-hidden />} Download PDF
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}
