import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, Lightbulb, RotateCcw, Swords, Undo2, Volume2, VolumeX } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../../../services/api'
import useActiveClock from '../../../hooks/useActiveClock'
import useTelemetry from '../../../hooks/useTelemetry'
import { play } from '../../../utils/sound'
import Sprite from './Sprite'
import { UNIT_NAME } from './sprites'
import { ERROR_TEXT, OP_NAME, OP_ORDER, SYMBOL, applyOp, evaluate, outcome, usedUnits } from './logic'

const KEY = 'SUPER_ALGEBRAWL'
const EMPTY = { start: null, steps: [] }
const DIFF_STYLE = { EASY: 'bg-emerald-300', MEDIUM: 'bg-amber-300', HARD: 'bg-rose-400' }
const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

const flatten = (level) => level.waves.flatMap((wave, w) => wave.phases.map((ph, p) => ({
  w, p, boss: wave.boss, phases: wave.phases.length, squad: ph.squad, target: ph.target,
})))

function probeFor(level, li) {
  const last = flatten(level).at(-1)
  const kind = li % 4 === 1 ? 'target' : 'king_value'
  const truth = kind === 'target' ? last.target : last.squad[0].value
  const pool = [...new Set([truth, truth + 1, truth - 1, truth + 2, truth - 2, truth + 5, truth - 5].filter((n) => n >= 1))]
  const choices = pool.slice(0, 4).sort(() => Math.random() - 0.5)
  return { kind, wave: last.w, phase: last.p, choices }
}

export default function AlgebrawlGame() {
  const tele = useTelemetry(KEY)
  const clock = useActiveClock()
  const [game, setGame] = useState(null)
  const [error, setError] = useState('')
  const [li, setLi] = useState(0)
  const [bi, setBi] = useState(0)
  const [hp, setHp] = useState(3)
  const [chain, setChain] = useState(EMPTY)
  const [pending, setPending] = useState(null)
  const [status, setStatus] = useState('loading') // loading | playing | resolving | won | lost | probe | finished
  const [msg, setMsg] = useState('')
  const [score, setScore] = useState(0)
  const [elapsed, setElapsed] = useState(0)
  const [done, setDone] = useState(new Set())
  const [shakeUnit, setShakeUnit] = useState(null)
  const [fx, setFx] = useState(null)
  const [sound, setSound] = useState(true)
  const [probe, setProbe] = useState(null)
  const [hint, setHint] = useState(null)
  const [hints, setHints] = useState(0)
  const [saveError, setSaveError] = useState('')
  const calcMark = useRef(0)
  const elapsedRef = useRef(0)

  const level = game?.levels[li]
  const battles = useMemo(() => (level ? flatten(level) : []), [level])
  const battle = battles[bi]
  const values = useMemo(() => (battle ? battle.squad.map((u) => u.value) : []), [battle])
  const used = usedUnits(chain)
  const current = chain.start === null ? null
    : (chain.steps.at(-1)?.after ?? values[chain.start])

  // A hint describes one exact board; as soon as the student changes it, the hint is stale.
  useEffect(() => { setHint(null) }, [chain, bi, li])

  useEffect(() => {
    if (status !== 'playing') return undefined
    const id = setInterval(() => {
      if (document.hidden) return
      elapsedRef.current += 1
      setElapsed(elapsedRef.current)
    }, 1000)
    return () => clearInterval(id)
  }, [status])

  const startBattle = useCallback((lvl, idx) => {
    const b = flatten(lvl)[idx]
    setBi(idx); setChain(EMPTY); setPending(null); setMsg(''); setFx(null)
    calcMark.current = clock.now()
    clock.reset()
    setStatus('playing')
    tele.push('BATTLE_START', lvl.level_key, {}, { wave: b.w, phase: b.p })
  }, [clock, tele])

  const loadLevel = useCallback((levels, i) => {
    const lvl = levels[i]
    setLi(i); setHp(lvl.king_hp); setElapsed(0); setProbe(null); setHints(0)
    elapsedRef.current = 0
    tele.push('LEVEL_START', lvl.level_key)
    startBattle(lvl, 0)
  }, [tele, startBattle])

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

  const act = level?.level_key

  function tryStep(op, unitIdx) {
    const operand = op === 'sq' ? null : values[unitIdx]
    let err = null
    let next
    if (op !== 'sq' && used.has(unitIdx)) err = 'unit_reused'
    else {
      const r = applyOp(current, op, operand)
      if (r.error) err = r.error
      else next = r.value
    }
    const rt = clock.lap()
    if (err) {
      tele.push('INVALID_STEP', act, { response_time: rt }, { reason: err, op, unit: unitIdx })
      play('error', sound)
      setShakeUnit(unitIdx); setTimeout(() => setShakeUnit(null), 300)
      setMsg(ERROR_TEXT[err] || 'That is not allowed.')
      setPending(null)
      return
    }
    setChain((c) => ({ ...c, steps: [...c.steps, { op, unit: unitIdx, after: next }] }))
    setPending(null); setMsg('')
    play('select', sound)
    tele.push('EQUATION_STEP', act, { response_time: rt }, { op, unit: unitIdx })
  }

  function clickUnit(i) {
    if (status !== 'playing') return
    if (chain.start === null) {
      setChain({ start: i, steps: [] }); setMsg('')
      play('select', sound)
      tele.push('START_UNIT', act, { response_time: clock.lap() }, { unit: i })
    } else if (pending) tryStep(pending, i)
    else setMsg('Choose an operation card first, then the unit to combine with.')
  }

  function clickOp(op) {
    if (status !== 'playing' || !level.allowed_ops.includes(op)) return
    if (chain.start === null) { setMsg('Pick a unit to start your equation.'); return }
    if (op === 'sq') tryStep('sq', null)
    else { setPending(pending === op ? null : op); setMsg('') }
  }

  async function getHint() {
    if (status !== 'playing') return
    try {
      const { data } = await api.post(`/games/${KEY}/hint`, {
        level: act, wave: battle.w, phase: battle.p, start: chain.start,
        steps: chain.steps.map(({ op, unit }) => ({ op, unit })),
      })
      const h = data.hint
      tele.push('HINT_USED', act, {}, { wave: battle.w, phase: battle.p, kind: h.kind, remaining: h.remaining ?? null })
      setHints((n) => n + 1)
      setHint(h)
      setMsg(
        h.kind === 'start' ? `Hint: start with the glowing unit. About ${h.remaining} step${h.remaining > 1 ? 's' : ''} to go.`
          : h.kind === 'step' ? `Hint: use the glowing card${h.step.op === 'sq' ? '' : ' with the glowing unit'} next. ${h.remaining} step${h.remaining > 1 ? 's' : ''} left.`
            : h.kind === 'attack' ? 'You already have the target. Press Attack!'
              : h.kind === 'restart' ? 'This chain cannot reach the target. Undo it and start with the glowing unit.'
                : 'No hint available for this battle.')
    } catch (e) {
      setMsg(errorMessage(e))
    }
  }

  function undo() {
    if (status !== 'playing' || chain.start === null) return
    tele.push('UNDO', act, { response_time: clock.lap() })
    play('undo', sound)
    setPending(null); setMsg('')
    setChain((c) => (c.steps.length ? { ...c, steps: c.steps.slice(0, -1) } : EMPTY))
  }

  function restart() {
    if (status === 'resolving') return
    tele.push('RESTART', act, {}, { reason: 'player' })
    loadLevel(game.levels, li)
  }

  function winLevel() {
    play('win', sound)
    setStatus('won')
    setDone((d) => new Set(d).add(act))
    tele.push('LEVEL_COMPLETE', act, {}, { duration_s: elapsedRef.current })
    tele.flush()
  }

  function attack() {
    if (status !== 'playing') return
    if (chain.start === null || chain.steps.length === 0) { setMsg('Build an equation first: a unit, a card, then another unit.'); return }
    const steps = chain.steps.map(({ op, unit }) => ({ op, unit }))
    const res = evaluate(values, chain.start, steps, level.allowed_ops)
    if (res.error) { setMsg(ERROR_TEXT[res.error] || 'Invalid equation.'); return }
    const rt = clock.lap()
    const calc = Math.round((clock.now() - calcMark.current)) / 1000
    tele.push('ATTACK', act, { response_time: rt }, { wave: battle.w, phase: battle.p, start: chain.start, steps, calc_time_s: calc })
    const out = outcome(res.value, battle.target)
    calcMark.current = clock.now()

    if (out === 'SUCCESS') {
      play('hit', sound); setFx('hit'); setStatus('resolving')
      setScore((s) => s + 100 + 25 * hp)
      setMsg(`${res.value} = target! The enemy is defeated!`)
      setTimeout(() => {
        if (bi + 1 < battles.length) startBattle(level, bi + 1)
        else winLevel()
      }, 1000)
    } else if (out === 'UNDER') {
      play('error', sound)
      setMsg(`Too weak! You made ${res.value} but the target is ${battle.target}.`)
      setChain(EMPTY); setPending(null)
    } else {
      play('corrupt', sound); setFx('corrupt'); setTimeout(() => setFx(null), 1000)
      setMsg(`CORRUPTION! ${res.value} is above ${battle.target}. The Boar King loses a heart.`)
      setChain(EMPTY); setPending(null)
      if (hp - 1 <= 0) { setHp(0); setStatus('lost') } else setHp(hp - 1)
    }
  }

  function afterLevel() {
    if ((li + 1) % 2 === 0 && li + 1 < game.levels.length) { setProbe(probeFor(level, li)); setStatus('probe') }
    else nextLevel()
  }

  function answerProbe(chosen) {
    tele.push('MEMORY_PROBE', act, {}, { kind: probe.kind, wave: probe.wave, phase: probe.phase, chosen })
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
  if (!game || status === 'loading' || !battle) return <p className="p-8 text-slate-500">Marching to the battlefield…</p>

  const hearts = Array.from({ length: level.king_hp }, (_, i) => i < hp)
  const enemy = battle.boss ? 'BOSS' : 'BLOB'
  const remaining = battle.phases - battle.p

  return (
    <main id="main" className="px-font min-h-screen bg-slate-900 pb-16 text-slate-100">
      <div className="mx-auto max-w-4xl px-3 py-5">
        <Link to="/student/streams/science" className="inline-flex items-center gap-1 text-sm text-violet-300 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Science games
        </Link>

        <div className="pixel-box mt-3 flex flex-wrap items-center justify-between gap-2 bg-indigo-950 p-3 text-xs sm:text-sm">
          <h1 className="text-base font-extrabold uppercase text-amber-300 sm:text-lg">Super Algebrawl</h1>
          <div className="flex flex-wrap items-center gap-2" aria-live="polite">
            <span className={`px-2 py-1 font-bold text-slate-900 ${DIFF_STYLE[level.difficulty]}`}>{level.difficulty}</span>
            <span className="bg-slate-800 px-2 py-1">LV {li + 1}/{game.levels.length}</span>
            <span className="bg-slate-800 px-2 py-1">ENEMY {bi + 1}/{battles.length}</span>
            <span className="bg-slate-800 px-2 py-1">⏱ {fmt(elapsed)}</span>
            <span className="bg-slate-800 px-2 py-1">SCORE {score}</span>
            <span className="flex gap-0.5 bg-slate-800 px-2 py-1" aria-label={`${hp} of ${level.king_hp} hearts`}>
              {hearts.map((on, i) => <span key={i} className={on ? 'text-red-500' : 'text-slate-600'}>♥</span>)}
            </span>
          </div>
        </div>

        {/* Arena */}
        <section aria-label="Battlefield" className="pixel-box mt-6 overflow-hidden bg-gradient-to-b from-indigo-950 via-purple-900 to-purple-800">
          <div className="flex items-end justify-around px-4 pt-6">
            <div className="text-center">
              <div className="mb-3 inline-block border-4 border-amber-300 bg-slate-900 px-5 py-2" aria-label={`Target ${battle.target}`}>
                <div className="text-[10px] uppercase tracking-widest text-amber-200">Target</div>
                <div className="text-4xl font-extrabold text-amber-300">{battle.target}</div>
              </div>
              <div className="flex justify-center gap-1 text-xs" aria-label={`${remaining} enemy health`}>
                {Array.from({ length: battle.phases }, (_, i) => (
                  <span key={i} className={i < remaining ? 'text-red-500' : 'text-slate-600'}>■</span>
                ))}
                {battle.boss && <span className="ml-1 text-fuchsia-300">BOSS {battle.p + 1}/{battle.phases}</span>}
              </div>
            </div>
            <div className={`${fx === 'hit' ? 'animate-enemy-hit' : fx === 'corrupt' ? 'animate-corrupt' : 'animate-bob'}`}>
              <Sprite name={enemy} scale={battle.boss ? 14 : 11} label={battle.boss ? 'Boss enemy' : 'Corrupted blob enemy'} />
            </div>
          </div>
          <div className="pixel-ground mt-4 h-5" aria-hidden />
        </section>

        {/* Equation: a running-total tape, because every card works on the total so far (not BODMAS) */}
        <section aria-label="Equation" className="pixel-box mt-6 bg-slate-950 p-4">
          <div className="flex min-h-14 flex-wrap items-center gap-x-2 gap-y-3 text-2xl font-extrabold sm:text-3xl" aria-live="polite">
            {chain.start === null ? <span className="text-sm font-normal text-slate-500">Pick a unit to start your attack…</span> : (
              <>
                <span className="bg-violet-700 px-3 py-1" aria-label={`Start with ${values[chain.start]}`}>{values[chain.start]}</span>
                {chain.steps.map((s, k) => (
                  <span key={k} className="flex items-center gap-2">
                    <span className="text-slate-500" aria-hidden>→</span>
                    <span className="text-amber-300">{SYMBOL[s.op]}</span>
                    {s.op !== 'sq' && <span className="bg-violet-700 px-3 py-1">{values[s.unit]}</span>}
                    <span className="text-slate-400">=</span>
                    <span className={k === chain.steps.length - 1 ? (s.after === battle.target ? 'text-emerald-400' : s.after > battle.target ? 'text-red-400' : 'text-slate-100') : 'text-slate-300'}>{s.after}</span>
                  </span>
                ))}
                {pending && <span className="flex items-center gap-2"><span className="text-slate-500" aria-hidden>→</span><span className="text-amber-300">{SYMBOL[pending]}</span><span className="animate-pulse bg-slate-700 px-3 py-1">?</span></span>}
              </>
            )}
          </div>
          <p className="mt-3 text-xs text-slate-400">
            Each card works on your <b>running total</b>, one step at a time, left to right. There is no BODMAS here:
            {' '}4 + 4 × 3 means (4 + 4) = 8, then × 3 = 24.
          </p>
        </section>

        {/* Operation cards */}
        <section aria-label="Operation cards" className="mt-5 flex flex-wrap justify-center gap-3">
          {OP_ORDER.map((op) => {
            const ok = level.allowed_ops.includes(op)
            return (
              <button key={op} onClick={() => clickOp(op)} disabled={!ok || status !== 'playing'} aria-pressed={pending === op}
                aria-label={ok ? `${OP_NAME[op]} card` : `${OP_NAME[op]} card, unlocks on a later level`}
                title={ok ? OP_NAME[op] : 'Unlocks on a later level'}
                className={`pixel-btn h-16 w-16 text-3xl font-extrabold ${hint?.kind === 'step' && hint.step.op === op ? 'ring-4 ring-amber-300 animate-pulse' : ''} ${ok ? (pending === op ? 'bg-amber-300 text-slate-900' : 'bg-violet-500 text-white hover:bg-violet-400') : 'bg-slate-700 text-slate-500 opacity-60'}`}>
                {SYMBOL[op]}
              </button>
            )
          })}
        </section>

        {/* Squad */}
        <section aria-label="Your squad" className="mt-6">
          <div className="flex flex-wrap items-end justify-center gap-4">
            {battle.squad.map((u, i) => {
              const spent = used.has(i)
              return (
                <button key={i} onClick={() => clickUnit(i)} disabled={status !== 'playing'}
                  aria-label={`${UNIT_NAME[u.kind]} ${u.value}${spent ? ', already used' : ''}`}
                  className={`pixel-btn flex flex-col items-center bg-slate-800 px-3 pb-2 pt-3 ${spent ? 'opacity-40' : 'hover:bg-slate-700'} ${shakeUnit === i ? 'animate-lunge' : ''} ${chain.start === i ? 'ring-4 ring-amber-300' : ''} ${(hint?.kind === 'start' || hint?.kind === 'restart') && hint.start === i || hint?.kind === 'step' && hint.step.unit === i ? 'ring-4 ring-emerald-300 animate-pulse' : ''}`}>
                  <Sprite name={u.kind} scale={7} flip />
                  <span className="mt-1 text-2xl font-extrabold text-amber-200">{u.value}</span>
                  <span className="text-[10px] uppercase text-slate-400">{UNIT_NAME[u.kind]}</span>
                </button>
              )
            })}
          </div>
        </section>

        <p className="mt-4 min-h-6 text-center text-sm text-slate-300" role="status">{msg || 'Unit → card → unit. Each card works on your running total. Make the target exactly; going over costs a heart!'}</p>

        <div className="mt-2 flex flex-wrap items-center justify-center gap-3">
          <button onClick={attack} disabled={status !== 'playing' || chain.steps.length === 0}
            className="pixel-btn flex items-center gap-2 bg-red-500 px-6 py-3 font-extrabold uppercase text-white hover:bg-red-400 disabled:opacity-40"><Swords className="h-5 w-5" /> Attack!</button>
          <button onClick={undo} disabled={status !== 'playing' || chain.start === null}
            className="pixel-btn flex items-center gap-2 bg-slate-200 px-4 py-3 font-bold text-slate-900 disabled:opacity-40"><Undo2 className="h-4 w-4" /> Undo</button>
          <button onClick={getHint} disabled={status !== 'playing'}
            className="pixel-btn flex items-center gap-2 bg-amber-300 px-4 py-3 font-bold text-slate-900 disabled:opacity-40"><Lightbulb className="h-4 w-4" /> Hint{hints ? ` (${hints})` : ''}</button>
          <button onClick={restart} disabled={status === 'resolving'}
            className="pixel-btn flex items-center gap-2 bg-slate-200 px-4 py-3 font-bold text-slate-900 disabled:opacity-40"><RotateCcw className="h-4 w-4" /> Restart</button>
          <button onClick={() => setSound((s) => !s)} aria-label={sound ? 'Mute sound' : 'Unmute sound'} aria-pressed={!sound}
            className="pixel-btn bg-slate-200 p-3 text-slate-900">{sound ? <Volume2 className="h-5 w-5" /> : <VolumeX className="h-5 w-5" />}</button>
          <button onClick={finish} disabled={status !== 'playing'} className="text-sm text-slate-400 underline hover:text-white disabled:opacity-40">Finish for now</button>
        </div>
      </div>

      {status === 'won' && <Overlay>
        <h2 className="text-2xl font-extrabold text-amber-300">LEVEL {li + 1} CLEAR! ⚔️</h2>
        <p className="mt-2 text-slate-300">Score {score} · time {fmt(elapsed)} · {hp}/{level.king_hp} hearts left</p>
        <button autoFocus onClick={afterLevel} className="pixel-btn mt-6 bg-emerald-500 px-8 py-3 font-extrabold uppercase text-white hover:bg-emerald-400">
          {li + 1 < game.levels.length ? 'Next level →' : 'Finish'}
        </button>
      </Overlay>}

      {status === 'lost' && <Overlay>
        <h2 className="text-2xl font-extrabold text-red-400">THE BOAR KING FALLS 💀</h2>
        <p className="mt-2 text-slate-300">Too much corruption. Think about the target before you attack, then try again.</p>
        <button autoFocus onClick={() => { tele.push('RESTART', act, {}, { reason: 'king_down' }); loadLevel(game.levels, li) }}
          className="pixel-btn mt-6 bg-amber-300 px-8 py-3 font-extrabold uppercase text-slate-900">Retry level</button>
      </Overlay>}

      {status === 'probe' && probe && <Overlay>
        <h2 className="text-xl font-extrabold text-amber-300">MEMORY CHECK 🧠</h2>
        <p className="mt-2 text-slate-200">
          {probe.kind === 'target' ? <>What was the <b>target number</b> of the last enemy you fought?</>
            : <>What was the <b>Boar King&apos;s number</b> in your last battle?</>}
        </p>
        <div className="mt-5 flex flex-wrap justify-center gap-3">
          {probe.choices.map((c) => (
            <button key={c} onClick={() => answerProbe(c)} className="pixel-btn h-14 w-20 bg-violet-500 text-2xl font-extrabold text-white hover:bg-violet-400">{c}</button>
          ))}
        </div>
        <button onClick={nextLevel} className="mt-5 text-sm text-slate-400 underline">Skip</button>
      </Overlay>}

      {status === 'finished' && <Overlay>
        <h2 className="text-2xl font-extrabold text-amber-300">BATTLE SESSION OVER 🎉</h2>
        <p className="mt-3 text-slate-300">You cleared {done.size} of {game.levels.length} levels. Score {score}.</p>
        {saveError
          ? <p role="alert" className="mt-3 bg-red-950 p-3 text-sm text-red-300">{saveError}</p>
          : <p className="mt-3 text-sm text-slate-400">Your battles were saved. Check your profile to see your skills.</p>}
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          {saveError && <button onClick={finish} className="pixel-btn bg-amber-300 px-6 py-2.5 font-bold text-slate-900">Try saving again</button>}
          <Link to="/student/profile" className="pixel-btn bg-violet-500 px-6 py-2.5 font-bold text-white">My profile</Link>
          <Link to="/student/welcome" className="pixel-btn bg-slate-200 px-6 py-2.5 font-bold text-slate-900">Back to streams</Link>
        </div>
      </Overlay>}
    </main>
  )
}

function Overlay({ children }) {
  return (
    <div role="dialog" aria-modal="true" className="px-font fixed inset-0 z-30 flex items-center justify-center bg-black/70 p-4">
      <div className="pixel-box max-w-md bg-indigo-950 p-8 text-center">{children}</div>
    </div>
  )
}
