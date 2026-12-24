import { useEffect, useMemo, useState } from 'react'
import { Chart as ChartJS, Filler, LineElement, PointElement, RadialLinearScale, Tooltip } from 'chart.js'
import { Radar } from 'react-chartjs-2'
import { ArrowRight, Info, Lock, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import ReportsSection from '../../components/ReportsSection'
import { useAuth } from '../../context/AuthContext'
import api, { errorMessage } from '../../services/api'
import { STREAMS, streamByKey } from './streams'

ChartJS.register(RadialLinearScale, PointElement, LineElement, Filler, Tooltip)

const level = (s) => (s >= 80 ? 'Strong' : s >= 60 ? 'Good' : s >= 40 ? 'Developing' : 'Needs practice')
const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')

function Ring({ value, color }) {
  const r = 26
  const c = 2 * Math.PI * r
  return (
    <svg viewBox="0 0 64 64" className="h-16 w-16 shrink-0" role="img" aria-label={`${Math.round(value)} percent exploration match`}>
      <circle cx="32" cy="32" r={r} fill="none" stroke="#e2e8f0" strokeWidth="8" />
      <circle cx="32" cy="32" r={r} fill="none" stroke={color} strokeWidth="8" strokeLinecap="round"
        strokeDasharray={`${(value / 100) * c} ${c}`} transform="rotate(-90 32 32)" />
      <text x="32" y="37" textAnchor="middle" fontSize="15" fontWeight="900" fill="#0f172a" fontFamily="Nunito Variable, sans-serif">{Math.round(value)}%</text>
    </svg>
  )
}

export default function Profile() {
  const { user } = useAuth()
  const [p, setP] = useState(null)
  const [a, setA] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.get('/students/profile'), api.get(`/analytics/student/${user.id}`)])
      .then(([prof, analytics]) => { setP(prof.data); setA(analytics.data) })
      .catch((e) => setError(errorMessage(e)))
  }, [user.id])

  const names = useMemo(() => Object.fromEntries((a?.skills ?? []).map((s) => [s.skill, s.name])), [a])

  if (error) return <main id="main" className="p-8"><p role="alert" className="clay-sm p-4 font-semibold text-rose-800">{error}</p></main>
  if (!p || !a) {
    return (
      <main id="main" className="mx-auto max-w-5xl space-y-4 px-4 py-8" aria-busy="true" aria-label="Loading your profile">
        {[0, 1, 2].map((i) => <div key={i} className="clay-sm h-32 animate-pulse motion-reduce:animate-none" />)}
      </main>
    )
  }

  const measured = a.skills.filter((s) => s.score !== null)
  const byStream = STREAMS.map((s) => ({
    stream: s,
    got: measured.filter((k) => k.stream === s.key.toUpperCase()),
    locked: a.skills.filter((k) => k.stream === s.key.toUpperCase() && k.score === null && k.measurable_yet),
  }))
  const strongest = [...measured].sort((x, y) => y.score - x.score).slice(0, 3)

  return (
    <main id="main" className="mx-auto max-w-5xl space-y-10 px-4 pb-16 pt-6">
      <header className="clay rise-in flex flex-col items-center gap-5 p-6 sm:flex-row sm:p-8">
        <span aria-hidden className="flex h-24 w-24 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-fun to-violet-600 font-display text-4xl font-black text-white shadow-[0_5px_0_#6d28d9]">{initials(p.name)}</span>
        <div className="text-center sm:text-left">
          <h1 className="font-display text-4xl font-black">{p.name}</h1>
          <ul className="mt-2 flex flex-wrap justify-center gap-2 sm:justify-start" aria-label="About me">
            <li className="chip bg-blue-100 text-blue-900">ID {p.student_id}</li>
            <li className="chip bg-slate-100 text-ink">Class {p.class} {p.division} · Roll {p.roll_number}</li>
            <li className="chip bg-slate-100 text-ink">{p.school}</li>
            <li className="chip bg-slate-100 text-ink">{p.education_board}</li>
          </ul>
          {strongest.length > 0 && <p className="mt-3 text-ink-soft">Your strongest skills so far: <b className="text-ink">{strongest.map((s) => s.name).join(', ')}</b>.</p>}
        </div>
      </header>

      <section aria-labelledby="skills-h">
        <h2 id="skills-h" className="font-display text-3xl font-black">My skills</h2>
        <p className="mt-1 text-ink-soft">Only skills with enough evidence from your games are scored. They are capped on easy levels and reduced when hints are used, so they show what you did on your own.</p>

        {measured.length === 0 ? (
          <div className="clay-sm mt-4 p-8 text-center">
            <Sparkles className="mx-auto h-10 w-10 text-play" aria-hidden />
            <p className="mt-2 font-display text-xl font-black">Your skills will appear here</p>
            <p className="mt-1 text-ink-soft">Finish a game to see what you showed. Pick a stream to start:</p>
            <div className="mt-4 flex flex-wrap justify-center gap-3">
              {STREAMS.map((s) => <Link key={s.key} to={`/student/streams/${s.key}`} className="btn text-white" style={{ background: s.tone.solid }}>{s.title} games</Link>)}
            </div>
          </div>
        ) : (
          <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
            {measured.length >= 3 && (
              <figure className="clay-sm self-start p-4 lg:sticky lg:top-24">
                <Radar aria-label={`Skill chart. ${measured.map((s) => `${s.name} ${Math.round(s.score)}`).join(', ')}.`} role="img"
                  data={{ labels: measured.map((s) => s.name.split(' ')), datasets: [{ data: measured.map((s) => s.score), backgroundColor: 'rgba(37,99,235,.18)',
                    borderColor: '#2563eb', borderWidth: 3, pointBackgroundColor: '#ec4899', pointRadius: 4 }] }}
                  options={{ aspectRatio: 1, layout: { padding: 8 }, animation: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? false : undefined,
                    scales: { r: { min: 0, max: 100, ticks: { stepSize: 25, backdropColor: 'transparent' }, pointLabels: { font: { size: 10, family: 'DM Sans Variable', weight: 600 }, padding: 6 } } },
                    plugins: { legend: { display: false } } }} />
                <figcaption className="sr-only">
                  <table><caption>Skill scores out of 100</caption><thead><tr><th>Skill</th><th>Score</th></tr></thead>
                    <tbody>{measured.map((s) => <tr key={s.skill}><td>{s.name}</td><td>{Math.round(s.score)}</td></tr>)}</tbody></table>
                </figcaption>
              </figure>
            )}
            <div className="space-y-4">
              {byStream.filter((g) => g.got.length || g.locked.length).map(({ stream, got, locked }) => (
                <div key={stream.key} className="clay-sm p-4">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className={`font-display text-xl font-black ${stream.tone.text}`}>{stream.title}</h3>
                    {locked.length > 0 && <Link to={`/student/streams/${stream.key}`} className={`text-sm font-extrabold underline-offset-4 hover:underline ${stream.tone.text}`}>Play to unlock more</Link>}
                  </div>
                  <ul className="mt-2 space-y-3">
                    {got.map((s) => (
                      <li key={s.skill}>
                        <div className="flex justify-between text-sm"><span className="font-bold">{s.name}</span><span className="text-ink-soft">{level(s.score)} · {Math.round(s.score)}</span></div>
                        <div className="mt-1 h-3 rounded-full bg-slate-100" role="progressbar" aria-label={s.name} aria-valuenow={Math.round(s.score)} aria-valuemin={0} aria-valuemax={100}>
                          <div className="h-3 rounded-full" style={{ width: `${s.score}%`, background: stream.tone.bar }} />
                        </div>
                      </li>
                    ))}
                    {locked.map((s) => (
                      <li key={s.skill} className="flex items-center justify-between gap-2 rounded-xl border-2 border-dashed border-slate-300 px-3 py-2 text-sm text-ink-soft">
                        <span className="flex items-center gap-2 font-bold"><Lock className="h-4 w-4" aria-hidden /> {s.name}</span>
                        <span>Not enough data yet</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section aria-labelledby="careers-h">
        <h2 id="careers-h" className="font-display text-3xl font-black">Careers to explore</h2>
        {a.careers.length === 0 ? (
          <div className="clay-sm mt-4 p-6 text-center text-ink-soft">Ideas appear once enough of your skills have been measured. Keep playing!</div>
        ) : (
          <ul className="mt-5 grid gap-4 md:grid-cols-2">
            {a.careers.map((c, i) => (
              <li key={c.profession} className="clay-sm flex flex-col gap-3 p-5">
                <div className="flex items-start gap-4">
                  <Ring value={c.match_score} color={['#2563eb', '#7c3aed', '#d97706', '#ec4899', '#0d9488'][i % 5]} />
                  <div>
                    <h3 className="font-display text-xl font-black leading-tight">{c.profession}</h3>
                    <p className="text-sm text-ink-soft">{c.field}</p>
                    <p className="mt-0.5 text-xs font-bold text-ink-soft">Exploration match, based on {c.evidence_coverage}% of this career&apos;s skills</p>
                  </div>
                </div>
                <p className="text-sm text-ink-soft"><span className="font-bold text-ink">Why this idea:</span>{' '}
                  {c.contributing_skills.slice(0, 3).map((s) => `${names[s.skill] ?? s.skill} (${Math.round(s.score)})`).join(', ')}.</p>
                {c.strengths.length > 0 && (
                  <ul className="flex flex-wrap gap-1.5" aria-label="Your strengths for this career">
                    {c.strengths.map((k) => <li key={k} className="chip bg-emerald-100 text-emerald-900">★ {names[k] ?? k}</li>)}
                  </ul>
                )}
                {c.to_explore.length > 0 && (
                  <p className="text-sm text-ink-soft"><span className="font-bold text-ink">To explore further:</span> {c.to_explore.map((t) => names[t.skill] ?? t.skill).join(', ')}.</p>
                )}
              </li>
            ))}
          </ul>
        )}
        <p role="note" className="mt-5 flex gap-3 rounded-2xl bg-amber-50 p-4 text-sm text-amber-950 ring-2 ring-amber-200">
          <Info className="mt-0.5 h-5 w-5 shrink-0" aria-hidden /> <span>{a.disclaimer}</span>
        </p>
      </section>

      <ReportsSection studentId={user.id} canCreate={a.games.length > 0} />

      {a.games.length > 0 && (
        <section aria-labelledby="games-h">
          <h2 id="games-h" className="font-display text-3xl font-black">Games I&apos;ve played</h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2">
            {a.games.map((g) => {
              const st = streamByKey[g.stream.toLowerCase()]
              return (
                <li key={g.game_id} className="clay-sm flex items-center justify-between gap-3 p-4">
                  <div>
                    <p className="font-display text-lg font-black">{g.name}</p>
                    <p className="text-sm text-ink-soft">{g.sessions_completed} finished session{g.sessions_completed === 1 ? '' : 's'}</p>
                  </div>
                  <Link to={`/student/streams/${st.key}`} className="btn btn-ghost text-sm">Play again <ArrowRight className="h-4 w-4" aria-hidden /></Link>
                </li>
              )
            })}
          </ul>
        </section>
      )}
    </main>
  )
}
