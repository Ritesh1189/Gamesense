import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CircleAlert, Download, FilePlus2, Loader2 } from 'lucide-react'
import api, { errorMessage } from '../../services/api'
import { blobErrorMessage, downloadReport, formatWhen } from '../../services/reports'

const STATUS = { COMPLETED: 'Completed', IN_PROGRESS: 'In progress', ABANDONED: 'Left unfinished' }

export default function StudentDetail() {
  const { code } = useParams()
  const [d, setD] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const load = useCallback(() => {
    api.get(`/teachers/students/${encodeURIComponent(code)}`).then((r) => setD(r.data)).catch((e) => setError(errorMessage(e)))
  }, [code])
  useEffect(load, [load])

  async function make() {
    setBusy('make'); setError('')
    try { await api.post(`/reports/generate/${encodeURIComponent(code)}`, {}); load() } catch (e) { setError(errorMessage(e)) } finally { setBusy('') }
  }
  async function get(id) {
    setBusy(id)
    try { await downloadReport(id) } catch (e) { setError(await blobErrorMessage(e)) } finally { setBusy('') }
  }

  const s = d?.student
  return (
    <main id="main" className="mx-auto min-h-dvh max-w-5xl p-4 sm:p-8">
      <Link to="/teacher/dashboard" className="inline-flex items-center gap-1 text-sm font-bold text-brand-blue hover:underline"><ArrowLeft className="h-4 w-4" aria-hidden /> All students</Link>
      {error && <p role="alert" className="mt-4 flex gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800"><CircleAlert className="h-5 w-5 shrink-0" aria-hidden /> {error}</p>}
      {!d && !error && <div className="mt-6 h-40 animate-pulse rounded-2xl bg-slate-100 motion-reduce:animate-none" aria-label="Loading" />}
      {d && (
        <>
          <h1 className="mt-4 font-display text-4xl font-black">{s.name}</h1>
          <p className="mt-1 text-ink-soft">
            <span className="font-mono">{s.student_id}</span> · Class {s.class}-{s.division} · roll {s.roll_number} · {s.school} · {s.education_board} · joined {formatWhen(s.registered_at)}
            {!s.active && ' · account deactivated'}
          </p>
          {s.guardian_contact && <p className="text-sm text-ink-soft">Guardian contact: {s.guardian_contact}</p>}

          <section aria-labelledby="games-h" className="mt-8">
            <h2 id="games-h" className="font-display text-2xl font-black">Games</h2>
            {d.games.length === 0 ? <p className="clay-sm mt-3 p-5 text-ink-soft">This student has not played any game yet.</p> : (
              <div className="mt-3 grid gap-4 md:grid-cols-2">
                {d.games.map((g) => (
                  <article key={g.game_id} className="clay-sm p-5">
                    <h3 className="font-display text-xl font-black">{g.name}</h3>
                    <p className="text-sm text-ink-soft">{g.stream} · {g.sessions} session{g.sessions === 1 ? '' : 's'}, {g.completed} completed</p>
                    {g.parameters.length === 0 ? <p className="mt-3 text-sm text-ink-soft">No finished session yet, so no scores.</p> : (
                      <ul className="mt-3 space-y-2">
                        {g.parameters.filter((p) => p.score !== null).map((p) => (
                          <li key={p.parameter} className="text-sm">
                            <div className="flex justify-between font-semibold"><span>{p.parameter.replace(/_/g, ' ')}</span><span>{Math.round(p.score)}</span></div>
                            <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-blue" style={{ width: `${Math.max(0, Math.min(100, p.score))}%` }} /></div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>

          <section aria-labelledby="skills-h" className="mt-8">
            <h2 id="skills-h" className="font-display text-2xl font-black">Skills</h2>
            <ul className="clay-sm mt-3 grid gap-x-8 gap-y-3 p-5 sm:grid-cols-2">
              {d.skills.map((k) => (
                <li key={k.skill} className="text-sm">
                  <div className="flex justify-between font-semibold"><span>{k.name} <span className="text-xs text-ink-soft">({k.stream})</span></span>
                    <span>{k.score === null ? <span className="text-ink-soft">{k.measurable_yet ? k.label : 'Not measured yet'}</span> : Math.round(k.score)}</span></div>
                  {k.score !== null && <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-emerald-500" style={{ width: `${Math.max(0, Math.min(100, k.score))}%` }} /></div>}
                </li>
              ))}
            </ul>
          </section>

          <section aria-labelledby="careers-h" className="mt-8">
            <h2 id="careers-h" className="font-display text-2xl font-black">Career ideas &amp; interests</h2>
            <div className="clay-sm mt-3 p-5 text-sm">
              <p><b>Stated interests:</b> {d.stated_interests.length ? d.stated_interests.join(', ') : 'none chosen'}</p>
              {d.careers.length > 0 && (
                <ol className="mt-3 list-decimal space-y-1 pl-5">
                  {d.careers.slice(0, 6).map((c, i) => <li key={i}>{c.profession ?? c.name ?? c.career ?? JSON.stringify(c)}{c.match_score !== undefined && ` (${Math.round(c.match_score)}% match)`}</li>)}
                </ol>
              )}
              <p className="mt-3 text-xs text-ink-soft">{d.disclaimer}</p>
            </div>
          </section>

          <section aria-labelledby="hist-h" className="mt-8">
            <h2 id="hist-h" className="font-display text-2xl font-black">Play history</h2>
            {d.history.length === 0 ? <p className="clay-sm mt-3 p-5 text-ink-soft">Nothing yet.</p> : (
              <div className="clay-sm mt-3 overflow-x-auto">
                <table className="w-full min-w-[560px] text-left text-sm">
                  <thead className="text-xs uppercase text-ink-soft"><tr>{['Game', 'Status', 'Started', 'Minutes', 'Hints'].map((h) => <th key={h} scope="col" className="p-3">{h}</th>)}</tr></thead>
                  <tbody>{d.history.map((h, i) => (
                    <tr key={i} className="border-t border-slate-100">
                      <th scope="row" className="p-3 font-bold">{h.game}</th><td className="p-3">{STATUS[h.status] ?? h.status}</td>
                      <td className="p-3">{formatWhen(h.started_at)}</td><td className="p-3">{h.minutes ?? '-'}</td><td className="p-3">{h.hints}</td>
                    </tr>))}</tbody>
                </table>
              </div>
            )}
          </section>

          <section aria-labelledby="rep-h" className="mt-8 pb-10">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="rep-h" className="font-display text-2xl font-black">Reports</h2>
              <button onClick={make} disabled={busy === 'make'} className="btn btn-primary text-sm">
                {busy === 'make' ? <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden /> : <FilePlus2 className="h-4 w-4" aria-hidden />} Create report (PDF)
              </button>
            </div>
            <ul className="mt-3 space-y-2">
              {d.reports.length === 0 && <li className="clay-sm p-4 text-sm text-ink-soft">No report yet. A report needs at least one finished game.</li>}
              {d.reports.map((r) => (
                <li key={r.report_id} className="clay-sm flex flex-wrap items-center justify-between gap-3 p-3 text-sm">
                  <span>Report from {formatWhen(r.generated_at)} · {r.games_completed} games · {r.skills_measured} skills · made by {r.generated_by}</span>
                  <button onClick={() => get(r.report_id)} disabled={busy === r.report_id} className="btn btn-ghost text-sm"><Download className="h-4 w-4" aria-hidden /> Download</button>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </main>
  )
}
