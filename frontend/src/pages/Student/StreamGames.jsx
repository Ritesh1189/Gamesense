import { ArrowLeft, Play } from 'lucide-react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { streamByKey } from './streams'

export default function StreamGames() {
  const { stream } = useParams()
  const s = streamByKey[stream]
  if (!s) return <Navigate to="/student/welcome" replace />
  return (
    <main id="main" className="mx-auto max-w-5xl px-4 pb-16 pt-6">
      <Link to="/student/welcome" className="inline-flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-sm font-extrabold text-brand-blue hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden /> All streams
      </Link>

      <header className={`clay rise-in mt-2 flex flex-col items-center gap-4 overflow-hidden bg-gradient-to-br ${s.tone.soft} p-6 ring-2 ${s.tone.ring} sm:flex-row sm:p-8`}>
        <s.Art className="animate-float h-32 w-auto shrink-0 sm:h-40" />
        <div className="text-center sm:text-left">
          <h1 className={`font-display text-4xl font-black sm:text-5xl ${s.tone.text}`}>{s.title} games</h1>
          <p className="mt-1 text-lg text-ink">{s.tagline}</p>
        </div>
      </header>

      <section aria-label={`${s.title} games`} className={`mt-8 grid gap-6 ${s.games.length > 1 ? 'md:grid-cols-2' : 'mx-auto max-w-xl'}`}>
        {s.games.map((g, i) => (
          <article key={g.key} style={{ animationDelay: `${100 + i * 110}ms` }} className="clay rise-in flex flex-col overflow-hidden">
            <div className="p-4 pb-0"><g.Thumb className="h-36 w-full rounded-2xl" /></div>
            <div className="flex flex-1 flex-col p-5">
              <span className={`chip self-start bg-white ring-2 ${s.tone.ring} ${s.tone.text}`}>{g.vibe}</span>
              <h2 className="mt-2 font-display text-2xl font-black">{g.name}</h2>
              <p className="mt-1 text-ink-soft">{g.blurb}</p>
              <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Game facts">
                {g.facts.map((f) => <li key={f} className="chip bg-slate-100 text-ink">{f}</li>)}
              </ul>
              <p className="mt-3 text-sm text-ink-soft"><span className="font-bold text-ink">Skills you can show:</span> {g.skills.join(', ')}</p>
              <Link to={g.play} className="btn btn-play mt-5 self-start text-lg" aria-label={`Play ${g.name}`}>
                <Play className="h-5 w-5" aria-hidden /> Play
              </Link>
            </div>
          </article>
        ))}
      </section>
    </main>
  )
}
