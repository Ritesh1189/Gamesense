import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ArrowDown, ArrowLeft, ArrowUp, Check, Newspaper, Search, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../../../services/api'
import useActiveClock from '../../../hooks/useActiveClock'
import useTelemetry from '../../../hooks/useTelemetry'
import { play } from '../../../utils/sound'
import { VERDICT_LABEL, buildSubmission, canPublish, clock as fmt, moveItem } from './helpers'

const KEY = 'NEWSROOM_RUSH'
const ACT = 'LEVEL-01'
const DIFF = { EASY: 'bg-emerald-200 text-emerald-900', MEDIUM: 'bg-amber-200 text-amber-900', HARD: 'bg-rose-200 text-rose-900' }
const VERDICT_STYLE = {
  FACT: 'bg-emerald-100 text-emerald-900', QUOTE: 'bg-emerald-100 text-emerald-900', IMAGE: 'bg-emerald-100 text-emerald-900',
  RUMOUR: 'bg-amber-100 text-amber-900', BIASED: 'bg-orange-100 text-orange-900', FAKE: 'bg-rose-100 text-rose-900',
}

export default function NewsroomGame() {
  const tele = useTelemetry(KEY)
  const clk = useActiveClock()
  const [game, setGame] = useState(null)
  const [sid, setSid] = useState(null)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('loading') // loading | intro | playing | published | finished
  const [ri, setRi] = useState(0)
  const [marks, setMarks] = useState({})
  const [order, setOrder] = useState([])
  const [checks, setChecks] = useState({})
  const [headline, setHeadline] = useState(null)
  const [lead, setLead] = useState(null)
  const [ethics, setEthics] = useState(null)
  const [late, setLate] = useState(null)
  const [notes, setNotes] = useState(null)
  const [published, setPublished] = useState(null)
  const [results, setResults] = useState([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const [left, setLeft] = useState(0)
  const [saveError, setSaveError] = useState('')
  const startedAt = useRef(0)
  const lastLateTry = useRef(0)
  const autoPublishing = useRef(false)

  const level = game?.levels[0]
  const rnd = level?.rounds[ri]
  const allCards = useMemo(() => (rnd ? [...rnd.cards, ...(late ? [late] : [])] : []), [rnd, late])
  const cardById = useMemo(() => Object.fromEntries(allCards.map((c) => [c.id, c])), [allCards])

  const call = useCallback((path, body) => api.post(`/games/${KEY}/${path}`, {
    session_id: sid, timestamp: new Date().toISOString(), ...body,
  }), [sid])

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const { data: g } = await api.get(`/games/${KEY}`)
        const s = await tele.start()
        if (cancelled) return
        setGame(g); setSid(s.session_id); setStatus('intro')
      } catch (e) {
        if (!cancelled) setError(errorMessage(e))
      }
    })()
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const resetRound = () => {
    setMarks({}); setOrder([]); setChecks({}); setHeadline(null); setLead(null); setEthics(null)
    setLate(null); setNotes(null); setPublished(null); setMsg(''); lastLateTry.current = 0; autoPublishing.current = false
  }

  async function startRound(i, lvl = level) {
    try {
      const { data } = await api.post(`/games/${KEY}/start-round`, { session_id: sid, round: i + 1, timestamp: new Date().toISOString() })
      resetRound()
      setRi(i)
      startedAt.current = Date.now() - data.elapsed_s * 1000
      setLeft(lvl.rounds[i].time_limit_s - data.elapsed_s)
      clk.reset()
      setStatus('playing')
    } catch (e) { setMsg(errorMessage(e)) }
  }

  function startEdition() {
    tele.push('LEVEL_START', ACT)
    setResults([])
    startRound(0)
  }

  const submission = () => buildSubmission({ order, marks, headline, lead, ethics })

  const publish = useCallback(async (auto = false) => {
    if (busy) return
    setBusy(true)
    try {
      await tele.flush()
      const { data } = await call('review', { round: rnd.id, submission: buildSubmission({ order, marks, headline, lead, ethics }), final: true })
      play('win')
      setPublished({ ...data, auto, headline: rnd.headlines.find((h) => h.id === headline), lead: rnd.leads.find((l) => l.id === lead) })
      setResults((r) => [...r, { round: rnd.id, title: rnd.title, ethics: data.feedback.scores.ethics, evidence: data.feedback.scores.evidence_use, timedOut: data.timed_out }])
      setStatus('published')
    } catch (e) {
      setMsg(errorMessage(e))
      autoPublishing.current = false
    } finally { setBusy(false) }
  }, [busy, call, rnd, order, marks, headline, lead, ethics, tele])

  // Countdown from the server-reported start; auto-publishes at zero (the server decides if it was late).
  useEffect(() => {
    if (status !== 'playing') return undefined
    const id = setInterval(() => {
      const remaining = rnd.time_limit_s - (Date.now() - startedAt.current) / 1000
      setLeft(remaining)
      if (remaining <= 0 && !autoPublishing.current) { autoPublishing.current = true; publish(true) }
    }, 500)
    return () => clearInterval(id)
  }, [status, rnd, publish])

  // The late tip is released by the server once enough time has passed.
  useEffect(() => {
    if (status !== 'playing' || !rnd?.has_late_tip || late) return
    const elapsed = rnd.time_limit_s - left
    if (elapsed < level.late_at * rnd.time_limit_s || Date.now() - lastLateTry.current < 4000) return
    lastLateTry.current = Date.now()
    call('late', { round: rnd.id }).then(({ data }) => {
      if (data.late) { setLate(data.late); play('error'); setMsg('📞 A late tip just came in. Be careful!') }
    }).catch(() => {})
  }, [left, status, rnd, level, late, call])

  async function investigate(id) {
    if (checks[id]) return
    try {
      const { data } = await call('investigate', { round: rnd.id, card: id, response_time: clk.lap() })
      setChecks((c) => ({ ...c, [id]: data.check }))
      play('select')
    } catch (e) { setMsg(errorMessage(e)) }
  }

  function mark(id, m) {
    const rt = clk.lap()
    setMarks((x) => ({ ...x, [id]: m }))
    setOrder((o) => (m === 'use' ? (o.includes(id) ? o : [...o, id]) : o.filter((x) => x !== id)))
    tele.push(m === 'use' ? 'CARD_USE' : m === 'reject' ? 'CARD_REJECT' : 'CARD_CLEAR', ACT, { response_time: rt }, { round: rnd.id, card: id })
    play(m === 'reject' ? 'undo' : 'select')
  }

  function shift(i, dir) {
    const next = moveItem(order, i, dir)
    setOrder(next)
    tele.push('ORDER_CHANGE', ACT, { response_time: clk.lap() }, { round: rnd.id, order: next })
  }

  function choose(kind, id) {
    const rt = clk.lap()
    if (kind === 'headline') setHeadline(id)
    if (kind === 'lead') setLead(id)
    if (kind === 'ethics') setEthics(id)
    tele.push(kind === 'headline' ? 'HEADLINE_CHOOSE' : kind === 'lead' ? 'LEAD_CHOOSE' : 'ETHICS_CHOOSE', ACT, { response_time: rt }, { round: rnd.id, option: id })
    setNotes(null)
  }

  async function sendDraft() {
    setBusy(true)
    try {
      const { data } = await call('review', { round: rnd.id, submission: submission(), final: false })
      setNotes(data.notes)
    } catch (e) { setMsg(errorMessage(e)) } finally { setBusy(false) }
  }

  async function nextRound() {
    if (ri + 1 < level.rounds.length) { await startRound(ri + 1); return }
    setStatus('finished'); setSaveError('')
    tele.push('LEVEL_COMPLETE', ACT)
    try { await tele.complete() } catch (e) { setSaveError(e.message || errorMessage(e)) }
  }

  async function retrySave() {
    setSaveError('')
    try { await tele.complete() } catch (e) { setSaveError(e.message || errorMessage(e)) }
  }

  if (error) return <p role="alert" className="p-8 text-red-700">{error}</p>
  if (status === 'loading' || !game) return <p className="p-8 text-slate-500">Setting up the newsroom…</p>

  if (status === 'intro') {
    return (
      <main id="main" className="paper min-h-screen px-4 py-10">
        <div className="paper-card mx-auto max-w-2xl p-8 text-center">
          <h1 className="masthead text-5xl font-bold">{level.edition}</h1>
          <div className="rule-double my-4" />
          <h2 className="text-2xl font-bold">Newsroom Rush: Editor for a Day</h2>
          <p className="mt-3 text-slate-700">You are the editor. Five breaking stories, five deadlines. In each round, check the sources, keep the facts, reject the rumours, pick a fair headline, put the story in order, make the right call on an ethical question, and publish before time runs out.</p>
          <ul className="mx-auto mt-4 max-w-md list-disc space-y-1 pl-5 text-left text-sm text-slate-700">
            <li><b>Check source</b> reveals where a card really came from.</li>
            <li><b>Use</b> a card in your story, or <b>Reject</b> it.</li>
            <li>Ask the editor for notes on your draft, then revise.</li>
            <li>A late tip may arrive halfway through. Think before you publish it.</li>
          </ul>
          <button onClick={startEdition} className="mt-6 rounded bg-slate-900 px-8 py-3 font-bold text-white hover:bg-slate-700">Start the edition</button>
          <p className="mt-6 text-xs text-slate-500">All stories are fictional.</p>
        </div>
      </main>
    )
  }

  const urgent = left <= 30

  return (
    <main className="paper min-h-screen pb-16">
      <div className="mx-auto max-w-5xl px-3 py-4">
        <Link to="/student/streams/arts" className="inline-flex items-center gap-1 text-sm text-slate-600 hover:underline"><ArrowLeft className="h-4 w-4" /> Arts games</Link>

        <header className="mt-2 text-center">
          <h1 className="masthead text-4xl font-bold">{level.edition}</h1>
          <div className="rule-double mt-1 flex flex-wrap items-center justify-between gap-2 py-1 text-sm">
            <span>Round {rnd.id} of {level.rounds.length} · {rnd.topic}</span>
            <span className={`rounded px-2 py-0.5 text-xs font-bold ${DIFF[rnd.difficulty]}`}>{rnd.difficulty}</span>
            <span aria-live="off" className={`font-mono text-lg font-bold ${urgent ? 'text-red-600' : ''}`}>⏱ {fmt(left)}</span>
          </div>
        </header>

        <section className="paper-card mt-4 border-l-8 border-l-red-600 p-4" aria-label="Breaking news">
          <div className="text-xs font-bold uppercase tracking-widest text-red-600">Breaking news</div>
          <h2 className="mt-1 text-2xl font-bold">{rnd.title}</h2>
          <p className="mt-1 text-slate-700">{rnd.brief}</p>
        </section>

        <p className="mt-3 min-h-6 text-center text-sm font-medium text-red-700" role="status">{msg}</p>

        <section aria-label="Information cards" className="mt-1">
          <h3 className="text-lg font-bold">1. The desk: check, then use or reject</h3>
          <div className="mt-2 grid gap-3 md:grid-cols-2">
            {allCards.map((c) => {
              const m = marks[c.id] ?? 'none'
              const isLate = late && c.id === late.id
              return (
                <article key={c.id} className={`paper-card p-3 ${m === 'use' ? 'ring-2 ring-emerald-500' : m === 'reject' ? 'opacity-60 ring-2 ring-rose-400' : ''} ${isLate ? 'animate-tip border-red-500' : ''}`}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="rounded bg-slate-200 px-2 py-0.5 font-bold uppercase">{c.kind}</span>
                    <span className="text-slate-500">{c.source}</span>
                  </div>
                  <p className="mt-2">{c.text}</p>
                  {checks[c.id] && <p className="mt-2 rounded bg-sky-50 p-2 text-sm italic text-sky-900"><b>Source check:</b> {checks[c.id]}</p>}
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button onClick={() => investigate(c.id)} disabled={!!checks[c.id]} className="flex items-center gap-1 rounded border border-sky-600 px-2 py-1 text-sm font-semibold text-sky-800 hover:bg-sky-50 disabled:opacity-40"><Search className="h-4 w-4" /> {checks[c.id] ? 'Checked' : 'Check source'}</button>
                    <button onClick={() => mark(c.id, m === 'use' ? 'none' : 'use')} aria-pressed={m === 'use'} className={`flex items-center gap-1 rounded px-2 py-1 text-sm font-semibold ${m === 'use' ? 'bg-emerald-600 text-white' : 'border border-emerald-600 text-emerald-800 hover:bg-emerald-50'}`}><Check className="h-4 w-4" /> {m === 'use' ? 'In story' : 'Use'}</button>
                    <button onClick={() => mark(c.id, m === 'reject' ? 'none' : 'reject')} aria-pressed={m === 'reject'} className={`flex items-center gap-1 rounded px-2 py-1 text-sm font-semibold ${m === 'reject' ? 'bg-rose-600 text-white' : 'border border-rose-600 text-rose-800 hover:bg-rose-50'}`}><X className="h-4 w-4" /> {m === 'reject' ? 'Rejected' : 'Reject'}</button>
                  </div>
                </article>
              )
            })}
          </div>
        </section>

        <section aria-label="Story order" className="paper-card mt-5 p-4">
          <h3 className="text-lg font-bold">2. Put your story in order</h3>
          <p className="text-sm text-slate-600">Readers should learn what happened first, then the details, then the reactions.</p>
          {order.length === 0 ? <p className="mt-2 text-sm text-slate-500">Use some cards above and they will appear here.</p> : (
            <ol className="mt-2 space-y-2">
              {order.map((id, i) => (
                <li key={id} className="flex items-center gap-2 rounded border border-slate-300 bg-white p-2 text-sm">
                  <span className="w-5 text-center font-bold">{i + 1}</span>
                  <span className="flex-1">{cardById[id].text}</span>
                  <button onClick={() => shift(i, -1)} disabled={i === 0} aria-label="Move up" className="rounded border p-1 disabled:opacity-30"><ArrowUp className="h-4 w-4" /></button>
                  <button onClick={() => shift(i, 1)} disabled={i === order.length - 1} aria-label="Move down" className="rounded border p-1 disabled:opacity-30"><ArrowDown className="h-4 w-4" /></button>
                </li>
              ))}
            </ol>
          )}
        </section>

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <Choice title="3. Choose a headline" name="headline" items={rnd.headlines} value={headline} onPick={(id) => choose('headline', id)} big />
          <Choice title="4. Choose your opening sentence" name="lead" items={rnd.leads} value={lead} onPick={(id) => choose('lead', id)} />
        </div>
        <div className="mt-4">
          <Choice title="5. An ethical decision" subtitle={rnd.ethics.prompt} name="ethics" items={rnd.ethics.options} value={ethics} onPick={(id) => choose('ethics', id)} />
        </div>

        {notes && (
          <section aria-label="Editor's notes" className="mt-4 rounded border-2 border-dashed border-slate-500 bg-yellow-50 p-4">
            <h3 className="font-bold">✏️ Notes from the editor</h3>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">{notes.map((n) => <li key={n}>{n}</li>)}</ul>
          </section>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          <button onClick={sendDraft} disabled={busy || order.length === 0} className="rounded border-2 border-slate-800 px-5 py-3 font-bold hover:bg-white disabled:opacity-40">Send draft to the editor</button>
          <button onClick={() => publish(false)} disabled={busy || !canPublish({ order, headline, lead, ethics })} className="flex items-center gap-2 rounded bg-slate-900 px-6 py-3 font-bold text-white hover:bg-slate-700 disabled:opacity-40"><Newspaper className="h-5 w-5" /> Publish</button>
        </div>
        {!canPublish({ order, headline, lead, ethics }) && <p className="mt-2 text-center text-xs text-slate-500">To publish: use at least one card and choose a headline, an opening sentence and an ethical option. When the clock hits zero your story is published as it stands.</p>}
      </div>

      {status === 'published' && published && <FrontPage data={published} rnd={rnd} order={order} cardById={cardById} last={ri + 1 >= level.rounds.length} onNext={nextRound} />}

      {status === 'finished' && (
        <Overlay>
          <h2 className="masthead text-3xl font-bold">Edition complete! 🗞️</h2>
          <ul className="mt-3 space-y-1 text-left text-sm">
            {results.map((r) => <li key={r.round} className="flex justify-between gap-3"><span>Round {r.round}: {r.title}{r.timedOut ? ' (late)' : ''}</span><span>evidence {Math.round(r.evidence)}% · ethics {Math.round(r.ethics ?? 0)}%</span></li>)}
          </ul>
          {saveError ? <p role="alert" className="mt-3 rounded bg-red-50 p-3 text-sm text-red-700">{saveError}</p>
            : <p className="mt-3 text-sm text-slate-600">Your decisions were saved. Check your profile to see your skills.</p>}
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            {saveError && <button onClick={retrySave} className="rounded bg-slate-900 px-5 py-2 font-bold text-white">Try saving again</button>}
            <Link to="/student/profile" className="rounded bg-slate-900 px-5 py-2 font-bold text-white">My profile</Link>
            <Link to="/student/welcome" className="rounded border-2 border-slate-800 px-5 py-2 font-bold">Back to streams</Link>
          </div>
        </Overlay>
      )}
    </main>
  )
}

function Choice({ title, subtitle, name, items, value, onPick, big }) {
  return (
    <fieldset className="paper-card p-4">
      <legend className="px-1 text-lg font-bold">{title}</legend>
      {subtitle && <p className="mb-2 text-sm text-slate-700">{subtitle}</p>}
      <div className="space-y-2">
        {items.map((it) => (
          <label key={it.id} className={`flex cursor-pointer items-start gap-2 rounded border p-2 text-sm ${value === it.id ? 'border-slate-900 bg-yellow-50' : 'border-slate-300 hover:bg-white'} ${big ? 'font-bold' : ''}`}>
            <input type="radio" name={name} checked={value === it.id} onChange={() => onPick(it.id)} className="mt-1" />
            <span>{it.text}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function FrontPage({ data, rnd, order, cardById, last, onNext }) {
  const fb = data.feedback
  const bars = [['Evidence', fb.scores.evidence_use], ['Both sides', fb.scores.perspective_balance], ['Story order', fb.scores.sequencing],
    ['Headline', fb.scores.headline_quality], ['Wording', fb.scores.word_choice], ['Ethics', fb.scores.ethics]]
  return (
    <div role="dialog" aria-modal="true" aria-label="Published front page" className="paper fixed inset-0 z-30 overflow-y-auto bg-black/60 p-3">
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="paper-card animate-press p-6">
          <h2 className="masthead text-center text-3xl font-bold">The Rampur Times</h2>
          <div className="rule-double my-2" />
          <h3 className="text-3xl font-extrabold leading-tight">{data.headline?.text ?? '(no headline chosen)'}</h3>
          <p className="mt-2 font-semibold">{data.lead?.text ?? '(no opening sentence chosen)'}</p>
          <div className="mt-3 space-y-2 text-sm md:columns-2 md:gap-6">
            {order.map((id) => <p key={id} className="mb-2 break-inside-avoid">{cardById[id].text}</p>)}
          </div>
          {data.timed_out && <p className="mt-3 rounded bg-red-50 p-2 text-sm font-bold text-red-700"><AlertTriangle className="mr-1 inline h-4 w-4" />The deadline passed: this edition went out late.</p>}
          {data.auto && <p className="mt-2 text-sm text-slate-600">Time ran out, so your story was published as it stood.</p>}
        </div>

        <div className="paper-card p-5">
          <h3 className="text-xl font-bold">The editor's review</h3>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {bars.map(([label, v]) => v === null || v === undefined ? null : (
              <div key={label}>
                <div className="flex justify-between text-sm"><span>{label}</span><span>{Math.round(v)}%</span></div>
                <div className="h-2 rounded bg-slate-200"><div className="h-2 rounded bg-slate-800" style={{ width: `${v}%` }} /></div>
              </div>
            ))}
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {fb.cards.map((c) => (
              <li key={c.id} className="rounded border border-slate-200 bg-white p-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-xs font-bold ${VERDICT_STYLE[c.verdict]}`}>{VERDICT_LABEL[c.verdict]}</span>
                  <span className="font-semibold">{c.used ? (c.ok ? '✓ You used it' : '✗ You used it') : c.rejected ? '✓ You rejected it' : c.ok ? '✓ Left out' : '✗ Left out'}</span>
                </div>
                <p className="mt-1 text-slate-700">{cardById[c.id]?.text}</p>
                <p className="mt-1 italic text-slate-600">{c.why}</p>
              </li>
            ))}
          </ul>
          <div className="mt-4 space-y-1 text-sm">
            <p><b>Best headline:</b> {fb.headline_best}</p>
            <p><b>Best opening:</b> {fb.lead_best}</p>
            <p><b>Ethical decision:</b> {fb.ethics_best.replace(/\.$/, '')}. <i>{fb.ethics_why}</i></p>
          </div>
          <div className="mt-5 text-center">
            <button autoFocus onClick={onNext} className="rounded bg-slate-900 px-8 py-3 font-bold text-white hover:bg-slate-700">{last ? 'Finish the edition' : `On to round ${rnd.id + 1} →`}</button>
          </div>
        </div>
      </div>
    </div>
  )
}

function Overlay({ children }) {
  return (
    <div role="dialog" aria-modal="true" className="paper fixed inset-0 z-30 flex items-center justify-center bg-black/60 p-4">
      <div className="paper-card w-full max-w-lg p-8 text-center">{children}</div>
    </div>
  )
}
