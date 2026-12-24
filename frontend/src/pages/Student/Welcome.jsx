import { ArrowRight, Compass, Gamepad2, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { STREAMS } from './streams'

const STEPS = [
  { icon: Gamepad2, title: 'Play', text: 'Try short games from any stream. There are no wrong choices of stream.' },
  { icon: Sparkles, title: 'Discover', text: 'We look at how you think and decide, not just whether you win.' },
  { icon: Compass, title: 'Explore', text: 'Get skills and career ideas to explore, then keep playing to learn more.' },
]

export default function Welcome() {
  const { user } = useAuth()
  const first = user.name.split(' ')[0]
  return (
    <main id="main" className="mx-auto max-w-6xl px-4 pb-16 pt-8 sm:pt-12">
      <section className="rise-in text-center">
        <span className="chip bg-white text-brand-blue shadow-sm"><Sparkles className="h-3.5 w-3.5" aria-hidden /> Ready when you are</span>
        <h1 className="mt-4 font-display text-4xl font-black leading-tight sm:text-6xl">
          Hey {first}! <span aria-hidden className="inline-block origin-bottom-right animate-float">👋</span>
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-lg text-ink-soft">Pick a stream and play. You can try all three, and no choice is final.</p>
      </section>

      <section aria-label="Choose a stream" className="mt-10 grid gap-6 md:grid-cols-3">
        {STREAMS.map((s, i) => (
          <Link key={s.key} to={`/student/streams/${s.key}`} style={{ animationDelay: `${120 + i * 110}ms` }}
            className={`clay rise-in group relative flex flex-col overflow-hidden bg-gradient-to-br ${s.tone.soft} p-6 ring-2 ${s.tone.ring} transition-transform duration-200 hover:-translate-y-1.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0`}>
            <s.Art className="animate-float mx-auto h-40 w-auto" />
            <h2 className={`mt-3 font-display text-3xl font-black ${s.tone.text}`}>{s.title}</h2>
            <p className="mt-1 text-ink">{s.tagline}</p>
            <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={`Skills you can show in ${s.title}`}>
              {s.skills.map((k) => <li key={k} className="chip bg-white/80 text-ink">{k}</li>)}
            </ul>
            <p className="mt-3 text-sm font-bold text-ink-soft">{s.games.length} {s.games.length === 1 ? 'game' : 'games'}</p>
            <span className="btn mt-4 text-white shadow-[0_4px_0_rgba(0,0,0,.25)]" style={{ background: s.tone.solid }}>
              Explore {s.title} <ArrowRight className="h-5 w-5 transition-transform group-hover:translate-x-1 motion-reduce:transition-none" aria-hidden />
            </span>
          </Link>
        ))}
      </section>

      <section aria-labelledby="how" className="mt-14">
        <h2 id="how" className="text-center font-display text-2xl font-black">How GameSense works</h2>
        <ol className="mt-6 grid gap-4 md:grid-cols-3">
          {STEPS.map((st, i) => (
            <li key={st.title} className="clay-sm flex gap-4 p-5">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-blue-100 text-brand-blue"><st.icon className="h-6 w-6" aria-hidden /></span>
              <div>
                <h3 className="font-display text-lg font-black"><span className="text-brand-blue">{i + 1}.</span> {st.title}</h3>
                <p className="mt-1 text-sm text-ink-soft">{st.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="mx-auto mt-6 max-w-2xl text-center text-sm text-ink-soft">GameSense gives ideas to explore. It is not a test, and your own interests matter just as much as your game results.</p>
      </section>
    </main>
  )
}
