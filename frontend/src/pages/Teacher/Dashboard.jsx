import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CircleAlert, FileText, LogOut, Search, Users } from 'lucide-react'
import Logo from '../../components/Logo'
import api, { errorMessage } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { formatWhen } from '../../services/reports'

function Tile({ label, value, tone = 'text-brand-blue' }) {
  return (
    <div className="clay-sm p-4">
      <p className={`font-display text-3xl font-black ${tone}`}>{value}</p>
      <p className="text-sm font-semibold text-ink-soft">{label}</p>
    </div>
  )
}

export default function TeacherDashboard() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [cls, setCls] = useState('all')
  const [code, setCode] = useState('')
  const [joinMsg, setJoinMsg] = useState(null)

  const load = useCallback(() => {
    api.get('/teachers/overview').then((r) => setData(r.data)).catch((e) => setError(errorMessage(e)))
  }, [])
  useEffect(load, [load])

  async function join(e) {
    e.preventDefault()
    setJoinMsg(null)
    try {
      const { data: r } = await api.post('/teachers/classes/join', { invite_code: code })
      setJoinMsg({ ok: true, text: `Added ${r.label}.` }); setCode(''); load()
    } catch (err) {
      setJoinMsg({ ok: false, text: errorMessage(err) })
    }
  }

  const rows = useMemo(() => (data?.students ?? []).filter((s) =>
    (cls === 'all' || `${s.class}-${s.division}` === cls) &&
    (`${s.name} ${s.student_id}`.toLowerCase().includes(q.trim().toLowerCase()))), [data, q, cls])
  const classOptions = useMemo(() => [...new Set((data?.students ?? []).map((s) => `${s.class}-${s.division}`))].sort(), [data])

  return (
    <main id="main" className="mx-auto min-h-dvh max-w-6xl p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <Logo />
        <div className="flex items-center gap-3">
          <span className="text-sm font-semibold text-ink-soft">{user.name} · {user.id}</span>
          <button onClick={async () => { await logout(); navigate('/login') }} className="btn btn-ghost text-sm"><LogOut className="h-4 w-4" aria-hidden /> Log out</button>
        </div>
      </header>

      <h1 className="mt-8 font-display text-4xl font-black">Teacher dashboard</h1>
      <p className="mt-1 text-ink-soft">{data ? `${data.teacher.school}` : 'Loading…'}</p>

      {error && <p role="alert" className="mt-4 flex gap-2 rounded-2xl bg-rose-50 p-3 text-sm font-semibold text-rose-800"><CircleAlert className="h-5 w-5 shrink-0" aria-hidden /> {error}</p>}

      {data && (
        <>
          <section aria-label="Class summary" className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-5">
            <Tile label="Students" value={data.totals.students} />
            <Tile label="Started playing" value={data.totals.started} tone="text-emerald-600" />
            <Tile label="Not started yet" value={data.totals.not_started} tone="text-amber-600" />
            <Tile label="Finished a game" value={data.totals.completed_a_game} tone="text-emerald-600" />
            <Tile label="Reports made" value={data.totals.reports} />
          </section>

          <section aria-labelledby="students-h" className="mt-8">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <h2 id="students-h" className="flex items-center gap-2 font-display text-2xl font-black"><Users className="h-6 w-6" aria-hidden /> My students</h2>
              <div className="flex flex-wrap gap-3">
                <label className="relative">
                  <span className="sr-only">Search students</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-soft" aria-hidden />
                  <input className="input !pl-9" placeholder="Search name or ID" value={q} onChange={(e) => setQ(e.target.value)} />
                </label>
                <label>
                  <span className="sr-only">Filter by class</span>
                  <select className="input" value={cls} onChange={(e) => setCls(e.target.value)}>
                    <option value="all">All classes</option>
                    {classOptions.map((c) => <option key={c} value={c}>Class {c}</option>)}
                  </select>
                </label>
              </div>
            </div>

            {data.students.length === 0 ? (
              <p className="clay-sm mt-4 p-6 text-ink-soft">
                {data.classes.length ? 'No students have registered in your classes yet. Share the class invitation code with them.' : 'You have no classes yet. Add one below with its invitation code.'}
              </p>
            ) : (
              <div className="clay-sm mt-4 overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-ink-soft">
                    <tr>{['Student', 'Class', 'Games played', 'Finished', 'Strongest skill', 'Hints', 'Last active', ''].map((h) => <th key={h} scope="col" className="p-3">{h}</th>)}</tr>
                  </thead>
                  <tbody>
                    {rows.map((s) => (
                      <tr key={s.student_id} className="border-t border-slate-100">
                        <th scope="row" className="p-3 font-bold">
                          <Link to={`/teacher/students/${s.student_id}`} className="text-brand-blue hover:underline">{s.name}</Link>
                          <span className="block font-mono text-xs font-normal text-ink-soft">{s.student_id} · roll {s.roll_number}</span>
                        </th>
                        <td className="p-3">{s.class}-{s.division}</td>
                        <td className="p-3">{s.games_played} / {data.totals.games_available}</td>
                        <td className="p-3">{s.sessions_completed}</td>
                        <td className="p-3">{s.top_skill ? `${s.top_skill.name} (${s.top_skill.score})` : <span className="text-ink-soft">Not enough data</span>}</td>
                        <td className="p-3">{s.hints_used}</td>
                        <td className="p-3">{s.last_active ? formatWhen(s.last_active) : <span className="text-amber-700">Not started</span>}</td>
                        <td className="p-3">{s.reports > 0 && <FileText className="h-4 w-4 text-brand-blue" aria-label={`${s.reports} reports`} />}</td>
                      </tr>
                    ))}
                    {rows.length === 0 && <tr><td colSpan={8} className="p-4 text-ink-soft">No student matches.</td></tr>}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section aria-labelledby="classes-h" className="mt-8">
            <h2 id="classes-h" className="font-display text-2xl font-black">My classes</h2>
            <ul className="mt-3 flex flex-wrap gap-2">
              {data.classes.map((c) => <li key={c.division_id} className="rounded-full bg-blue-50 px-4 py-1.5 text-sm font-bold text-brand-blue">{c.label}</li>)}
            </ul>
            <form onSubmit={join} className="mt-4 flex flex-wrap items-end gap-3">
              <label className="text-sm font-bold">Add a class
                <input className="input mt-1" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Class invitation code" autoCapitalize="characters" />
              </label>
              <button disabled={!code.trim()} className="btn btn-primary">Add class</button>
            </form>
            {joinMsg && <p role="status" className={`mt-2 text-sm font-semibold ${joinMsg.ok ? 'text-emerald-700' : 'text-rose-700'}`}>{joinMsg.text}</p>}
          </section>
        </>
      )}
    </main>
  )
}
