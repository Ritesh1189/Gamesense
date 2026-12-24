import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, Banknote, Calculator, Newspaper, Store, Undo2, Volume2, VolumeX } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../../../services/api'
import useActiveClock from '../../../hooks/useActiveClock'
import useTelemetry from '../../../hooks/useTelemetry'
import { play } from '../../../utils/sound'
import {
  DISCOUNTS, ERROR_TEXT, buy, fmtMoney, forecastProfit, newState, repayLoan, setPrice, settle, simDay,
  stockUnits, takeLoan,
} from './logic'

const KEY = 'BAZAAR_BOSS'
const ICON = { milk: '🥛', biscuits: '🍪', soap: '🧼', notebook: '📓' }
const DIFF_STYLE = { EASY: 'bg-emerald-200 text-emerald-900', MEDIUM: 'bg-amber-200 text-amber-900', HARD: 'bg-rose-200 text-rose-900' }
const EVENT_ICON = { festival: '🎉', rainy: '🌧️', rival: '🏪', supplier_increase: '📈', sudden_demand: '🔥', customer_discount: '🏷️' }

const trendOf = (t) => (t >= 1.05 ? { arrow: '↑', text: 'demand rising', cls: 'text-emerald-600' }
  : t <= 0.95 ? { arrow: '↓', text: 'demand falling', cls: 'text-rose-600' } : { arrow: '→', text: 'steady', cls: 'text-slate-500' })

export default function BazaarGame() {
  const tele = useTelemetry(KEY)
  const clock = useActiveClock()
  const [game, setGame] = useState(null)
  const [error, setError] = useState('')
  const [li, setLi] = useState(0)
  const [day, setDay] = useState(1)
  const [shop, setShop] = useState(null)
  const [draft, setDraft] = useState({})
  const [form, setForm] = useState({})
  const [undoStack, setUndoStack] = useState([])
  const [marketOpen, setMarketOpen] = useState(false)
  const [marketSeen, setMarketSeen] = useState(false)
  const [report, setReport] = useState(null)
  const [history, setHistory] = useState([])
  const [result, setResult] = useState(null)
  const [status, setStatus] = useState('loading') // loading | planning | report | bankrupt | final | finished
  const [msg, setMsg] = useState('')
  const [calc, setCalc] = useState({ answer: '', done: null })
  const [sound, setSound] = useState(true)
  const [done, setDone] = useState(new Set())
  const [saveError, setSaveError] = useState('')

  const level = game?.levels[li]
  const dayCfg = level?.daily[day - 1]
  const act = level?.level_key
  const products = level?.products ?? []

  const beginDay = useCallback((lvl, d, st) => {
    setDay(d); setUndoStack([]); setMarketOpen(false); setMarketSeen(false); setMsg('')
    setCalc({ answer: '', done: null }); setReport(null)
    setDraft(Object.fromEntries(lvl.products.map((p) => [p.id, { price: st.prices[p.id][0], disc: st.prices[p.id][1] }])))
    setForm(Object.fromEntries(lvl.products.map((p) => [p.id, { sid: 'local', qty: '' }])))
    clock.reset()
    setStatus('planning')
    tele.push('DAY_START', lvl.level_key, {}, { day: d })
  }, [clock, tele])

  const loadLevel = useCallback((levels, i) => {
    const lvl = levels[i]
    const st = newState(lvl)
    setLi(i); setShop(st); setHistory([]); setResult(null)
    tele.push('LEVEL_START', lvl.level_key)
    beginDay(lvl, 1, st)
  }, [tele, beginDay])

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

  const fail = (code) => { play('error', sound); setMsg(ERROR_TEXT[code] || 'That is not allowed.') }

  function openMarket() {
    const next = !marketOpen
    setMarketOpen(next)
    if (next && !marketSeen) {
      setMarketSeen(true)
      tele.push('MARKET_VIEW', act, {}, { day })
    }
  }

  function doBuy(pid) {
    const f = form[pid]
    const qty = Number(f.qty)
    const r = buy(shop, level, dayCfg, pid, f.sid, qty)
    if (r.error) return fail(r.error)
    setUndoStack((u) => [...u, shop])
    setShop(r.state); setMsg('')
    setForm((x) => ({ ...x, [pid]: { ...f, qty: '' } }))
    play('coin', sound)
    tele.push('BUY', act, { response_time: clock.lap() }, { product: pid, supplier: f.sid, qty })
  }

  function undoBuy() {
    if (!undoStack.length) return
    setShop(undoStack.at(-1)); setUndoStack((u) => u.slice(0, -1)); setMsg('')
    play('undo', sound)
    tele.push('UNDO_BUY', act, { response_time: clock.lap() })
  }

  /** Send every changed price to the server log and the shop state. Returns the new state, or null on error. */
  function applyPrices(from = shop) {
    let st = from
    for (const p of products) {
      const d = draft[p.id]
      const price = Number(d.price)
      const [curPrice, curDisc] = st.prices[p.id]
      if (price === curPrice && d.disc === curDisc) continue
      const r = setPrice(st, p.id, price, d.disc)
      if (r.error) { fail(r.error); return null }
      st = r.state
      tele.push('SET_PRICE', act, { response_time: clock.lap() }, { product: p.id, price, discount: d.disc })
    }
    setShop(st)
    return st
  }

  function loan(kind, amountRupees) {
    const paise = amountRupees * 100
    const r = kind === 'take' ? takeLoan(shop, level, paise) : repayLoan(shop, level, paise)
    if (r.error) return fail(r.error)
    setShop(r.state); setMsg('')
    play(kind === 'take' ? 'coin' : 'select', sound)
    tele.push(kind === 'take' ? 'TAKE_LOAN' : 'REPAY_LOAN', act, { response_time: clock.lap() }, { amount: amountRupees })
  }

  function checkCalc() {
    const answer = Number(calc.answer)
    if (calc.answer === '' || Number.isNaN(answer)) return setMsg('Type your estimate in rupees first.')
    const st = applyPrices()
    if (!st) return
    const truth = forecastProfit(st) / 100
    const ok = Math.abs(answer - truth) <= Math.max(10, 0.05 * Math.abs(truth))
    tele.push('CALC_CHECK', act, {}, { answer })
    setCalc({ answer: calc.answer, done: { ok, truth } })
    play(ok ? 'win' : 'error', sound)
  }

  function openShop() {
    const st = applyPrices()
    if (!st) return
    tele.push('END_DAY', act, {}, { day })
    const { state: after, report: rep } = simDay(st, level, dayCfg)
    setHistory((h) => [...h, rep])
    setReport(rep)
    play('coin', sound)
    if (rep.bankrupt) { setShop(after); setStatus('bankrupt'); return }
    if (day === level.days) {
      const s = settle(after, level.start_cash)
      setShop(s.state); setResult(s.result)
    } else setShop(after)
    setStatus('report')
  }

  function afterReport() {
    if (day < level.days) { beginDay(level, day + 1, shop); return }
    if (result.bankrupt) { setStatus('bankrupt'); return }
    tele.push('LEVEL_COMPLETE', act)
    tele.flush()
    setDone((d) => new Set(d).add(act))
    play('win', sound)
    setStatus('final')
  }

  function restart() {
    tele.push('RESTART', act, {}, { reason: status === 'bankrupt' ? 'bankrupt' : 'player' })
    loadLevel(game.levels, li)
  }

  async function finish() {
    setStatus('finished'); setSaveError('')
    try { await tele.complete() } catch (e) { setSaveError(e.message || errorMessage(e)) }
  }

  const events = dayCfg?.events ?? []
  const cumProfit = useMemo(() => history.reduce((a, r) => a + r.profit, 0), [history])
  if (error) return <p role="alert" className="p-8 text-red-700">{error}</p>
  if (!game || status === 'loading' || !shop) return <p className="p-8 text-slate-500">Opening the shop…</p>

  const dirty = products.some((p) => Number(draft[p.id].price) !== shop.prices[p.id][0] || draft[p.id].disc !== shop.prices[p.id][1])
  const isCalcDay = level.calc_check_days.includes(day)

  return (
    <main id="main" className="min-h-screen bg-amber-50 pb-16">
      <div className="awning h-9" aria-hidden />
      <div className="mx-auto max-w-5xl px-3 py-4">
        <Link to="/student/streams/commerce" className="inline-flex items-center gap-1 text-sm text-rose-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Commerce games
        </Link>

        <header className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-rose-200 bg-white p-4 shadow">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-rose-500 text-white"><Store className="h-7 w-7" /></span>
            <div>
              <h1 className="text-xl font-extrabold leading-tight">Bazaar Boss: Run Your Shop</h1>
              <p className="text-sm text-slate-500">Finish day 10 with the biggest profit, and never run out of cash.</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm" aria-live="polite">
            <span className={`rounded-full px-3 py-1 font-bold ${DIFF_STYLE[level.difficulty]}`}>{level.difficulty}</span>
            <span className="rounded-full bg-slate-100 px-3 py-1 font-bold">Day {day}/{level.days}</span>
            <span className="rounded-full bg-emerald-100 px-3 py-1 font-bold text-emerald-900">Cash {fmtMoney(shop.cash)}</span>
            <span className={`rounded-full px-3 py-1 ${shop.loan ? 'bg-rose-100 font-bold text-rose-900' : 'bg-slate-100'}`}>Loan {fmtMoney(shop.loan)}</span>
            <span className={`rounded-full px-3 py-1 ${cumProfit < 0 ? 'bg-rose-100' : 'bg-slate-100'}`}>Profit so far {fmtMoney(cumProfit)}</span>
          </div>
        </header>

        {/* Market report */}
        <section className="mt-4 rounded-2xl border-2 border-sky-200 bg-white p-4 shadow-sm" aria-label="Market report">
          <button onClick={openMarket} aria-expanded={marketOpen}
            className="flex w-full items-center justify-between gap-2 text-left font-bold text-sky-800">
            <span className="flex items-center gap-2"><Newspaper className="h-5 w-5" /> Market news &amp; trends for today</span>
            <span className="rounded-full bg-sky-100 px-3 py-1 text-xs">{marketOpen ? 'Hide' : marketSeen ? 'Show again' : 'Read before you buy!'}</span>
          </button>
          {marketOpen && (
            <div className="mt-3 space-y-3 text-sm">
              <ul className="space-y-1">
                {events.length === 0 && <li className="text-slate-500">A normal day. No special news.</li>}
                {events.map((e, i) => <li key={i} className="rounded-lg bg-amber-50 px-3 py-2 font-medium">{EVENT_ICON[e.type]} {e.label}</li>)}
                {dayCfg.forecast.map((f, i) => <li key={`f${i}`} className="rounded-lg bg-sky-50 px-3 py-2">🔮 Tomorrow: {f}</li>)}
              </ul>
              <div className="grid gap-2 sm:grid-cols-4">
                {products.map((p) => {
                  const t = trendOf(dayCfg.trend[p.id])
                  return (
                    <div key={p.id} className="rounded-xl border border-slate-200 p-2 text-center">
                      <div className="text-2xl">{ICON[p.id]}</div>
                      <div className="font-semibold">{p.name}</div>
                      <div>Market price <b>₹{dayCfg.ref[p.id]}</b></div>
                      <div className={`font-bold ${t.cls}`}>{t.arrow} {t.text}</div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </section>

        {/* Buying */}
        <section className="mt-4 rounded-2xl border-2 border-amber-200 bg-white p-4 shadow-sm" aria-label="Suppliers and stock">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-extrabold">1. Compare suppliers and buy stock</h2>
            <button onClick={undoBuy} disabled={!undoStack.length} className="flex items-center gap-1 rounded-lg bg-slate-100 px-3 py-1.5 text-sm font-semibold disabled:opacity-40">
              <Undo2 className="h-4 w-4" /> Undo last purchase
            </button>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="py-1">Product</th>
                  {level.suppliers.map((s) => <th key={s.id} className="py-1">{s.name}{s.min_order > 1 && <span className="block text-[11px] font-normal">min {s.min_order}</span>}</th>)}
                  <th className="py-1">In stock</th><th className="py-1">Buy</th>
                </tr>
              </thead>
              <tbody>
                {products.map((p) => {
                  const costs = level.suppliers.map((s) => dayCfg.cost[p.id][s.id])
                  const cheapest = Math.min(...costs)
                  const batches = shop.stock[p.id]
                  const left = p.shelf_life && batches.length ? Math.min(...batches.map((b) => p.shelf_life - b[2])) : null
                  return (
                    <tr key={p.id} className="border-t border-slate-100">
                      <td className="py-2 font-semibold">{ICON[p.id]} {p.name}</td>
                      {costs.map((c, i) => <td key={i} className={c === cheapest ? 'font-extrabold text-emerald-700' : ''}>₹{c}</td>)}
                      <td>{stockUnits(shop, p.id)}{left !== null && <span className="block text-[11px] text-rose-600">{left <= 1 ? 'spoils tonight!' : `spoils in ${left} nights`}</span>}</td>
                      <td>
                        <div className="flex gap-1">
                          <select aria-label={`Supplier for ${p.name}`} value={form[p.id].sid} onChange={(e) => setForm((x) => ({ ...x, [p.id]: { ...x[p.id], sid: e.target.value } }))}
                            className="rounded-lg border border-slate-300 px-1 py-1">
                            {level.suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                          </select>
                          <input aria-label={`Quantity of ${p.name}`} type="number" min="1" max="500" value={form[p.id].qty} placeholder="qty"
                            onChange={(e) => setForm((x) => ({ ...x, [p.id]: { ...x[p.id], qty: e.target.value } }))}
                            onKeyDown={(e) => e.key === 'Enter' && doBuy(p.id)} className="w-16 rounded-lg border border-slate-300 px-2 py-1" />
                          <button onClick={() => doBuy(p.id)} className="rounded-lg bg-amber-400 px-3 py-1 font-bold hover:bg-amber-300">Buy</button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* Pricing */}
        <section className="mt-4 rounded-2xl border-2 border-emerald-200 bg-white p-4 shadow-sm" aria-label="Pricing">
          <h2 className="text-lg font-extrabold">2. Set your selling prices</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {products.map((p) => (
              <div key={p.id} className="rounded-xl border border-slate-200 p-3">
                <div className="font-semibold">{ICON[p.id]} {p.name}</div>
                <div className="text-xs text-slate-500">Market price ₹{dayCfg.ref[p.id]}</div>
                <label className="mt-2 block text-xs font-medium">Price (₹)
                  <input type="number" min="1" max="999" value={draft[p.id].price}
                    onChange={(e) => setDraft((d) => ({ ...d, [p.id]: { ...d[p.id], price: e.target.value } }))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1 text-base" />
                </label>
                <label className="mt-2 block text-xs font-medium">Discount
                  <select value={draft[p.id].disc} onChange={(e) => setDraft((d) => ({ ...d, [p.id]: { ...d[p.id], disc: Number(e.target.value) } }))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1 text-base">
                    {DISCOUNTS.map((x) => <option key={x} value={x}>{x}% off</option>)}
                  </select>
                </label>
              </div>
            ))}
          </div>
          <div className="mt-3 flex items-center gap-3">
            <button onClick={() => applyPrices()} disabled={!dirty} className="rounded-xl bg-emerald-500 px-4 py-2 font-bold text-white hover:bg-emerald-400 disabled:opacity-40">Apply prices</button>
            {dirty && <span className="text-sm text-amber-700">You have prices that are not applied yet. They are applied automatically when you open the shop.</span>}
          </div>
        </section>

        {/* Money */}
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <section className="rounded-2xl border-2 border-violet-200 bg-white p-4 shadow-sm" aria-label="Loan">
            <h2 className="flex items-center gap-2 text-lg font-extrabold"><Banknote className="h-5 w-5" /> 3. Loan (optional)</h2>
            <p className="mt-1 text-sm text-slate-600">Borrow up to ₹5,000. You pay 2% interest <b>every day</b> until it is repaid. It is repaid automatically after day {level.days}.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {[500, 1000, 2000].map((a) => <button key={a} onClick={() => loan('take', a)} className="rounded-lg bg-violet-500 px-3 py-2 text-sm font-bold text-white hover:bg-violet-400">Borrow ₹{a}</button>)}
              {[500, 1000].map((a) => <button key={`r${a}`} onClick={() => loan('repay', a)} disabled={shop.loan < a * 100} className="rounded-lg bg-slate-200 px-3 py-2 text-sm font-bold disabled:opacity-40">Repay ₹{a}</button>)}
            </div>
          </section>

          <section className="rounded-2xl border-2 border-fuchsia-200 bg-white p-4 shadow-sm" aria-label="Profit forecast check">
            <h2 className="flex items-center gap-2 text-lg font-extrabold"><Calculator className="h-5 w-5" /> Profit forecast check</h2>
            {isCalcDay ? (
              <>
                <p className="mt-1 text-sm text-slate-600">If <b>every unit in your stock</b> sold at your applied prices (after discount), what profit would you make over what the stock cost? Answer in ₹ (within 5% counts).</p>
                <div className="mt-3 flex gap-2">
                  <input type="number" aria-label="Your profit estimate in rupees" value={calc.answer} disabled={!!calc.done}
                    onChange={(e) => setCalc({ answer: e.target.value, done: null })} placeholder="₹"
                    className="w-32 rounded-lg border border-slate-300 px-2 py-1" />
                  <button onClick={checkCalc} disabled={!!calc.done} className="rounded-lg bg-fuchsia-500 px-3 py-2 text-sm font-bold text-white disabled:opacity-40">Check</button>
                </div>
                {calc.done && <p role="status" className={`mt-2 text-sm font-semibold ${calc.done.ok ? 'text-emerald-700' : 'text-rose-700'}`}>
                  {calc.done.ok ? 'Spot on!' : 'Not quite.'} The forecast is ₹{Math.round(calc.done.truth).toLocaleString('en-IN')}.</p>}
              </>
            ) : <p className="mt-1 text-sm text-slate-500">This check appears on days {level.calc_check_days.join(', ')}.</p>}
          </section>
        </div>

        <p className="mt-4 min-h-6 text-center text-sm font-medium text-rose-700" role="status">{msg}</p>

        <div className="mt-2 flex flex-wrap items-center justify-center gap-3">
          <button onClick={openShop} className="flex items-center gap-2 rounded-2xl bg-rose-500 px-8 py-4 text-lg font-extrabold text-white shadow-lg hover:bg-rose-400">
            <Store className="h-6 w-6" /> Open the shop for day {day}
          </button>
          <button onClick={restart} className="rounded-xl bg-white px-4 py-3 font-semibold shadow ring-1 ring-slate-200">Restart scenario</button>
          <button onClick={() => setSound((s) => !s)} aria-label={sound ? 'Mute sound' : 'Unmute sound'} aria-pressed={!sound} className="rounded-xl bg-white p-3 shadow ring-1 ring-slate-200">
            {sound ? <Volume2 className="h-5 w-5" /> : <VolumeX className="h-5 w-5" />}
          </button>
          <button onClick={finish} className="text-sm text-slate-500 underline hover:text-slate-800">Finish for now</button>
        </div>
      </div>

      {status === 'report' && report && <DayReport report={report} level={level} events={events} result={result} onNext={afterReport} />}

      {status === 'bankrupt' && <Overlay>
        <h2 className="text-2xl font-extrabold text-rose-700">Out of cash! 💸</h2>
        <p className="mt-2 text-slate-600">The shop could not pay its bills and closed. Buying less stock, or keeping a cash reserve for rent and interest, would have kept it open.</p>
        <button autoFocus onClick={restart} className="mt-6 rounded-xl bg-rose-500 px-8 py-3 font-bold text-white">Try this scenario again</button>
      </Overlay>}

      {status === 'final' && result && <Overlay>
        <h2 className="text-2xl font-extrabold text-emerald-700">Day {level.days} done! 🏆</h2>
        <dl className="mt-4 space-y-1 text-left text-sm">
          <Row k="Cash after repaying any loan" v={fmtMoney(result.cash)} />
          <Row k={`Unsold stock (cost ${fmtMoney(result.leftover_cost)}) valued at 50%`} v={fmtMoney(result.liquidation_value)} />
          <Row k="Starting money" v={fmtMoney(level.start_cash)} />
          <Row k="Total profit" v={fmtMoney(result.profit)} bold />
        </dl>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          {li + 1 < game.levels.length && <button autoFocus onClick={() => loadLevel(game.levels, li + 1)} className="rounded-xl bg-emerald-500 px-6 py-3 font-bold text-white">Next scenario →</button>}
          <button onClick={finish} className="rounded-xl bg-white px-6 py-3 font-bold ring-1 ring-slate-300">Finish</button>
        </div>
      </Overlay>}

      {status === 'finished' && <Overlay>
        <h2 className="text-2xl font-extrabold text-rose-700">Shop closed for now 🎉</h2>
        <p className="mt-3 text-slate-600">You completed {done.size} of {game.levels.length} scenarios.</p>
        {saveError ? <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{saveError}</p>
          : <p className="mt-3 text-sm text-slate-500">Your shop decisions were saved. Check your profile to see your skills.</p>}
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          {saveError && <button onClick={finish} className="rounded-xl bg-rose-500 px-6 py-2.5 font-bold text-white">Try saving again</button>}
          <Link to="/student/profile" className="rounded-xl bg-rose-500 px-6 py-2.5 font-bold text-white">My profile</Link>
          <Link to="/student/welcome" className="rounded-xl bg-white px-6 py-2.5 font-bold ring-1 ring-slate-300">Back to streams</Link>
        </div>
      </Overlay>}
    </main>
  )
}

function Row({ k, v, bold }) {
  return <div className={`flex justify-between gap-4 ${bold ? 'border-t pt-2 text-base font-extrabold' : ''}`}><dt>{k}</dt><dd>{v}</dd></div>
}

function DayReport({ report, level, events, result, onNext }) {
  const prods = level.products
  const lost = prods.filter((p) => report.products[p.id].stockout)
  const waste = prods.filter((p) => report.products[p.id].wasted_qty > 0)
  return (
    <Overlay wide>
      <h2 className="text-2xl font-extrabold">Day {report.day} results</h2>
      {events.length > 0 && <p className="mt-1 text-sm text-slate-500">{events.map((e) => `${EVENT_ICON[e.type]} ${e.label}`).join('  ')}</p>}
      <table className="mt-3 w-full text-sm">
        <thead><tr className="text-left text-slate-500"><th>Product</th><th>Wanted</th><th>Had</th><th>Sold</th><th>Revenue</th></tr></thead>
        <tbody>
          {prods.map((p) => {
            const r = report.products[p.id]
            return (
              <tr key={p.id} className="border-t border-slate-100">
                <td className="py-1">{ICON[p.id]} {p.name}</td><td>{r.demand}</td><td>{r.avail}</td>
                <td className={r.stockout ? 'font-bold text-rose-600' : ''}>{r.sold}{r.stockout ? ' (sold out!)' : ''}</td><td>{fmtMoney(r.revenue)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <dl className="mt-3 space-y-1 text-left text-sm">
        <Row k="Revenue" v={fmtMoney(report.revenue)} />
        <Row k="Cost of the goods you sold" v={`−${fmtMoney(report.cogs)}`} />
        <Row k="Stock that spoiled" v={`−${fmtMoney(report.wastage)}`} />
        <Row k="Rent" v={`−${fmtMoney(report.rent)}`} />
        <Row k="Loan interest" v={`−${fmtMoney(report.interest)}`} />
        <Row k="Profit today" v={fmtMoney(report.profit)} bold />
        <Row k="Cash in the till" v={fmtMoney(report.cash_after)} />
      </dl>
      {(lost.length > 0 || waste.length > 0) && (
        <p className="mt-3 rounded-lg bg-amber-50 p-2 text-left text-sm text-amber-900">
          {lost.length > 0 && <>Customers left empty-handed for {lost.map((p) => p.name).join(', ')}. </>}
          {waste.length > 0 && <>{waste.map((p) => `${report.products[p.id].wasted_qty} ${p.name}`).join(', ')} spoiled overnight.</>}
        </p>
      )}
      <button autoFocus onClick={onNext} className="mt-5 rounded-xl bg-rose-500 px-8 py-3 font-bold text-white">
        {report.day < level.days ? `On to day ${report.day + 1} →` : result ? 'See final results →' : 'Continue'}
      </button>
    </Overlay>
  )
}

function Overlay({ children, wide }) {
  return (
    <div role="dialog" aria-modal="true" className="fixed inset-0 z-30 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4">
      <div className={`${wide ? 'max-w-xl' : 'max-w-md'} w-full rounded-3xl bg-white p-6 text-center shadow-2xl`}>{children}</div>
    </div>
  )
}
