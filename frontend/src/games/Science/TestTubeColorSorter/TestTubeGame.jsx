import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, FlaskConical, Lightbulb, RotateCcw, Undo2, Volume2, VolumeX } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../../../services/api'
import useTelemetry from '../../../hooks/useTelemetry'
import { play } from '../../../utils/sound'
import { COLOURS, applyPour, isSolved, pourAmount } from './logic'

const KEY = 'TEST_TUBE_COLOR_SORTER'
const LAYER_H = 34
const POUR_MS = 450
const DIFF_STYLE = {
  EASY: 'bg-emerald-100 text-emerald-800',
  MEDIUM: 'bg-amber-100 text-amber-800',
  HARD: 'bg-rose-100 text-rose-800',
}
const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

export default function TestTubeGame() {
  const tele = useTelemetry(KEY)
  const [game, setGame] = useState(null)
  const [error, setError] = useState('')
  const [li, setLi] = useState(0)
  const [tubes, setTubes] = useState([])
  const [history, setHistory] = useState([])
  const [sel, setSel] = useState(null)
  const [pouring, setPouring] = useState(null)
  const [moves, setMoves] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  const [hints, setHints] = useState(0)
  const [hint, setHint] = useState(null)
  const [status, setStatus] = useState('loading') // loading | playing | won | probe | finished
  const [probe, setProbe] = useState(null)
  const [done, setDone] = useState(new Set())
  const [shake, setShake] = useState(null)
  const [sound, setSound] = useState(true)
  const [note, setNote] = useState('')
  const [saveError, setSaveError] = useState('')

  const startTubes = useRef([])
  const elapsedRef = useRef(0)
  const clock = useRef({ last: performance.now(), hidden: 0, hiddenAt: null })

  /** Seconds since the previous action, excluding time the tab was hidden (pauses are not "thinking"). */
  const lap = useCallback(() => {
    const c = clock.current
    const now = performance.now()
    const hid = c.hidden + (c.hiddenAt ? now - c.hiddenAt : 0)
    const rt = Math.max(0, (now - c.last - hid) / 1000)
    c.last = now; c.hidden = 0; c.hiddenAt = c.hiddenAt ? now : null
    return Math.round(rt * 1000) / 1000
  }, [])

  useEffect(() => {
    const onVis = () => {
      const c = clock.current
      if (document.hidden) c.hiddenAt = performance.now()
      else if (c.hiddenAt) { c.hidden += performance.now() - c.hiddenAt; c.hiddenAt = null }
    }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [])

  // Level timer: counts only while the level is being played and the tab is visible.
  useEffect(() => {
    if (status !== 'playing') return undefined
    const id = setInterval(() => {
      if (document.hidden) return
      elapsedRef.current += 1
      setElapsed(elapsedRef.current)
    }, 1000)
    return () => clearInterval(id)
  }, [status])

  const loadLevel = useCallback((levels, i) => {
    const lvl = levels[i]
    const t = lvl.tubes.map((x) => [...x])
    startTubes.current = t.map((x) => [...x])
    setLi(i); setTubes(t); setHistory([]); setSel(null); setPouring(null); setHint(null)
    setMoves(0); setHints(0); setElapsed(0); setNote(''); setProbe(null)
    elapsedRef.current = 0
    clock.current = { last: performance.now(), hidden: 0, hiddenAt: null }
    setStatus('playing')
    tele.push('LEVEL_START', lvl.level_key, {}, { tubes: t.length })
  }, [tele])

  // Load the level list and open (or resume) a server-side session.
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const { data: g } = await api.get(`/games/${KEY}`)
        const s = await tele.start()
        if (cancelled) return
        const finished = new Set(s.completed_levels)
        setGame(g); setDone(finished)
        const next = g.levels.findIndex((l) => !finished.has(l.level_key))
        loadLevel(g.levels, next === -1 ? 0 : next)
      } catch (e) {
        if (!cancelled) setError(errorMessage(e))
      }
    })()
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const level = game?.levels[li]
  const cap = level?.capacity ?? 4

  function win(finalTubes, moveCount) {
    play('win', sound)
    setStatus('won')
    setDone((d) => new Set(d).add(level.level_key))
    tele.push('LEVEL_COMPLETE', level.level_key, {}, { duration_s: elapsedRef.current, moves: moveCount, tubes: finalTubes.length })
    tele.flush()
  }

  function clickTube(i) {
    if (status !== 'playing' || pouring) return
    if (sel === null) {
      if (tubes[i].length === 0) return
      setSel(i); setHint(null); play('select', sound)
      return
    }
    if (sel === i) { setSel(null); return }
    const rt = lap()
    const amount = pourAmount(tubes, sel, i, cap)
    if (amount === 0) {
      tele.push('INVALID_MOVE', level.level_key, { response_time: rt }, { source: sel, destination: i })
      play('error', sound)
      setShake(i); setTimeout(() => setShake(null), 300)
      setNote('That pour is not allowed: the colours must match (or the tube must be empty) and there must be room.')
      setSel(null)
      return
    }
    setNote('')
    const from = sel
    setSel(null); setHint(null)
    setPouring({ from, to: i, colour: tubes[from][tubes[from].length - 1] })
    play('pour', sound)
    setTimeout(() => {
      const [next] = applyPour(tubes, from, i, cap)
      setHistory((h) => [...h, tubes])
      setTubes(next)
      setPouring(null)
      const m = moves + 1
      setMoves(m)
      tele.push('POUR', level.level_key, { response_time: rt, selected_action: `${from}->${i}` },
        { source: from, destination: i, amount })
      if (isSolved(next)) win(next, m)
    }, POUR_MS)
  }

  function undo() {
    if (status !== 'playing' || pouring || history.length === 0) return
    lap()
    setTubes(history[history.length - 1])
    setHistory((h) => h.slice(0, -1))
    setMoves((m) => m - 1); setSel(null); setHint(null)
    play('undo', sound)
    tele.push('UNDO', level.level_key)
  }

  function restart() {
    if (pouring) return
    tele.push('RESTART', level.level_key)
    loadLevel(game.levels, li)
  }

  async function getHint() {
    if (status !== 'playing' || pouring) return
    try {
      const { data } = await api.post(`/games/${KEY}/hint`, { tubes })
      tele.push('HINT_USED', level.level_key, {}, { remaining: data.remaining ?? null })
      setHints((h) => h + 1)
      if (data.move) { setHint(data.move); setSel(null) } else setNote('No hint available for this board. Try undo or restart.')
    } catch (e) {
      setNote(errorMessage(e))
    }
  }

  // Controlled working-memory task: after some levels, ask about the board the student started with.
  function afterLevel() {
    const start = startTubes.current
    const filled = start.map((t, i) => (t.length ? i : -1)).filter((i) => i >= 0)
    const tube = filled[Math.floor(Math.random() * filled.length)]
    const colours = [...new Set(start.flat())].sort((a, b) => a - b)
    if ((li + 1) % 2 === 0 && li + 1 < game.levels.length) { setProbe({ tube, colours }); setStatus('probe') }
    else nextLevel()
  }

  function answerProbe(colour) {
    tele.push('MEMORY_PROBE', level.level_key, {}, { tube: probe.tube, chosen_colour: colour })
    nextLevel()
  }

  async function nextLevel() {
    if (li + 1 < game.levels.length) { loadLevel(game.levels, li + 1); return }
    await finish()
  }

  async function finish() {
    setStatus('finished'); setSaveError('')
    try { await tele.complete() } catch (e) { setSaveError(e.message || errorMessage(e)) }
  }

  if (error) return <p role="alert" className="p-8 text-red-700">{error}</p>
  if (!game || status === 'loading') return <p className="p-8 text-slate-500">Setting up the laboratory…</p>

  const levelNo = li + 1
  const solvedTubes = tubes.filter((t) => t.length === cap && new Set(t).size === 1).length

  return (
    <main id="main" className="min-h-screen bg-gradient-to-b from-teal-50 via-cyan-50 to-slate-100 pb-16">
      <div className="mx-auto max-w-5xl px-4 py-6">
        <Link to="/student/streams/science" className="inline-flex items-center gap-1 text-sm text-teal-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Science games
        </Link>

        <header className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-200 bg-white/80 p-4 shadow-sm">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-teal-600 text-white"><FlaskConical className="h-7 w-7" /></span>
            <div>
              <h1 className="text-xl font-bold leading-tight">Test Tube Color Sorter</h1>
              <p className="text-sm text-slate-500">Dr. Sense&apos;s lab: make every tube a single colour.</p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-sm" aria-live="polite">
            <span className={`rounded-full px-3 py-1 font-semibold ${DIFF_STYLE[level.difficulty]}`}>{level.difficulty}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold">Level {levelNo}/{game.levels.length}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1 font-mono">⏱ {fmt(elapsed)}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1">Moves: <b>{moves}</b></span>
            <span className="rounded-full bg-slate-100 px-3 py-1">Hints: <b>{hints}</b></span>
          </div>
        </header>

        <nav aria-label="Levels" className="mt-3 flex flex-wrap gap-1.5">
          {game.levels.map((l, i) => (
            <span key={l.level_key} title={`${l.difficulty}${done.has(l.level_key) ? ', completed' : ''}`}
              className={`flex h-8 w-8 items-center justify-center rounded-lg text-xs font-bold ${
                i === li ? 'bg-teal-600 text-white' : done.has(l.level_key) ? 'bg-emerald-200 text-emerald-900' : 'bg-white text-slate-400'}`}>
              {done.has(l.level_key) && i !== li ? '✓' : i + 1}
            </span>
          ))}
        </nav>

        <section className="relative mt-6 rounded-3xl border border-teal-100 bg-white/60 px-3 pb-6 pt-10 shadow-inner" aria-label="Lab bench">
          <div className="flex flex-wrap items-end justify-center gap-x-5 gap-y-10">
            {tubes.map((tube, i) => {
              const isSel = sel === i
              const isHintFrom = hint?.source === i
              const isHintTo = hint?.destination === i
              const isFrom = pouring?.from === i
              const isTo = pouring?.to === i
              const full = tube.length === cap && new Set(tube).size === 1
              const tilt = isFrom ? `translateY(-26px) rotate(${pouring.to > i ? 38 : -38}deg)` : isSel ? 'translateY(-18px)' : 'none'
              return (
                <button key={i} onClick={() => clickTube(i)}
                  aria-label={`Tube ${i + 1}: ${tube.length ? tube.map((c) => COLOURS[c].name).join(', ') + ' from bottom to top' : 'empty'}${isSel ? ', selected' : ''}`}
                  className={`relative rounded-b-[28px] outline-none transition-transform duration-300 focus-visible:ring-4 focus-visible:ring-teal-400 ${shake === i ? 'animate-shake' : ''}`}
                  style={{ transform: tilt }}>
                  {isTo && <span className="animate-stream absolute -top-9 left-1/2 z-10 h-10 w-2 -translate-x-1/2 rounded-full" style={{ background: COLOURS[pouring.colour].hex }} />}
                  <span className={`relative flex w-14 flex-col-reverse overflow-hidden rounded-b-[28px] rounded-t-md border-[3px] bg-white/50 backdrop-blur ${
                    isSel ? 'border-teal-500 shadow-lg shadow-teal-200' : isHintFrom || isHintTo ? 'border-amber-400 shadow-lg shadow-amber-200' : full ? 'border-emerald-400' : 'border-slate-300'}`}
                    style={{ height: cap * LAYER_H + 6 }}>
                    {tube.map((c, k) => (
                      <span key={`${i}-${k}-${c}`} className="animate-layer flex items-center justify-center text-sm font-bold text-white/90 drop-shadow"
                        style={{ height: LAYER_H, background: `linear-gradient(90deg, ${COLOURS[c].hex}, ${COLOURS[c].hex}cc)` }}>
                        {COLOURS[c].symbol}
                      </span>
                    ))}
                  </span>
                  <span className="mt-1 block text-center text-[11px] font-medium text-slate-400">{i + 1}</span>
                  {(isHintFrom || isHintTo) && <span className="absolute -top-6 left-1/2 -translate-x-1/2 text-xs font-bold text-amber-600">{isHintFrom ? 'from' : 'to'}</span>}
                </button>
              )
            })}
          </div>
          <div className="absolute inset-x-6 bottom-9 -z-0 h-2 rounded-full bg-gradient-to-r from-amber-800/20 via-amber-700/30 to-amber-800/20" aria-hidden />
        </section>

        <p className="mt-3 min-h-6 text-center text-sm text-slate-600" role="status">
          {note || `${solvedTubes} tube${solvedTubes === 1 ? '' : 's'} sorted. Tap a tube, then tap where to pour.`}
        </p>

        <div className="mt-2 flex flex-wrap items-center justify-center gap-3">
          <button onClick={undo} disabled={history.length === 0 || status !== 'playing'}
            className="flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 font-semibold shadow ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-40"><Undo2 className="h-4 w-4" /> Undo</button>
          <button onClick={restart} disabled={status !== 'playing'}
            className="flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 font-semibold shadow ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-40"><RotateCcw className="h-4 w-4" /> Restart</button>
          <button onClick={getHint} disabled={status !== 'playing'}
            className="flex items-center gap-2 rounded-xl bg-amber-400 px-4 py-2.5 font-semibold text-amber-950 shadow hover:bg-amber-300 disabled:opacity-40"><Lightbulb className="h-4 w-4" /> Hint</button>
          <button onClick={() => setSound((s) => !s)} aria-label={sound ? 'Mute sound' : 'Unmute sound'} aria-pressed={!sound}
            className="rounded-xl bg-white p-2.5 shadow ring-1 ring-slate-200 hover:bg-slate-50">{sound ? <Volume2 className="h-5 w-5" /> : <VolumeX className="h-5 w-5" />}</button>
          <button onClick={finish} disabled={status !== 'playing'} className="text-sm font-medium text-slate-500 underline hover:text-slate-800 disabled:opacity-40">Finish for now</button>
        </div>
      </div>

      {status === 'won' && <Overlay>
        <Confetti />
        <h2 className="text-3xl font-extrabold text-teal-700">Level {levelNo} complete! 🧪</h2>
        <p className="mt-2 text-slate-600">{moves} moves in {fmt(elapsed)}{hints ? `, ${hints} hint${hints > 1 ? 's' : ''}` : ''}.</p>
        <button autoFocus onClick={afterLevel} className="mt-6 rounded-xl bg-teal-600 px-8 py-3 text-lg font-bold text-white hover:bg-teal-700">
          {li + 1 < game.levels.length ? 'Next level →' : 'Finish'}
        </button>
      </Overlay>}

      {status === 'probe' && probe && <Overlay>
        <h2 className="text-2xl font-bold">Quick memory check 🧠</h2>
        <p className="mt-2 text-slate-600">At the <b>start</b> of the level you just finished, which colour was at the <b>bottom</b> of tube <b>{probe.tube + 1}</b>?</p>
        <div className="mt-5 flex flex-wrap justify-center gap-3">
          {probe.colours.map((c) => (
            <button key={c} onClick={() => answerProbe(c)} aria-label={COLOURS[c].name}
              className="flex h-14 w-14 items-center justify-center rounded-xl text-xl font-bold text-white shadow ring-2 ring-white hover:scale-105"
              style={{ background: COLOURS[c].hex }}>{COLOURS[c].symbol}</button>
          ))}
        </div>
        <button onClick={nextLevel} className="mt-5 text-sm text-slate-500 underline">Skip</button>
      </Overlay>}

      {status === 'finished' && <Overlay>
        <h2 className="text-3xl font-extrabold text-teal-700">Lab session finished 🎉</h2>
        <p className="mt-3 text-slate-600">You completed {done.size} of {game.levels.length} levels.</p>
        {saveError
          ? <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{saveError}</p>
          : <p className="mt-3 text-sm text-slate-500">Your gameplay was saved. Skill insights will appear on your profile once the analysis feature is available.</p>}
        <div className="mt-6 flex justify-center gap-3">
          {saveError && <button onClick={finish} className="rounded-xl bg-teal-600 px-6 py-2.5 font-semibold text-white">Try saving again</button>}
          <Link to="/student/welcome" className="rounded-xl bg-white px-6 py-2.5 font-semibold ring-1 ring-slate-300">Back to streams</Link>
        </div>
      </Overlay>}
    </main>
  )
}

function Overlay({ children }) {
  return (
    <div role="dialog" aria-modal="true" className="fixed inset-0 z-30 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="relative max-w-md overflow-hidden rounded-3xl bg-white p-8 text-center shadow-2xl">{children}</div>
    </div>
  )
}

function Confetti() {
  const bits = Array.from({ length: 28 }, (_, i) => i)
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      {bits.map((i) => (
        <span key={i} className="animate-confetti absolute top-0 h-3 w-2 rounded-sm"
          style={{ left: `${(i * 37) % 100}%`, background: COLOURS[i % COLOURS.length].hex, animationDelay: `${(i % 7) * 0.12}s` }} />
      ))}
    </div>
  )
}
