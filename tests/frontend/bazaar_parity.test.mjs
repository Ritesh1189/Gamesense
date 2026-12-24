// Replays the Python-generated 10-day script through logic.js. Every number must match exactly.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  buy, demandFor, forecastProfit, newState, repayLoan, setPrice, settle, simDay, stockUnits, takeLoan,
} from '../../frontend/src/games/Commerce/BazaarBoss/logic.js'

const fx = JSON.parse(readFileSync(new URL('../fixtures/bazaar_parity.json', import.meta.url), 'utf8'))
const cfg = fx.config

test('JS shop simulation reproduces the Python results for all 10 days', () => {
  let state = newState(cfg)
  let day = 0
  const reports = []
  for (const a of fx.actions) {
    const dayCfg = cfg.daily[Math.max(day, 1) - 1]
    if (a.op === 'day') day = a.day
    else if (a.op === 'loan') { const r = takeLoan(state, cfg, a.amount); assert.ok(!r.error, r.error); state = r.state }
    else if (a.op === 'repay') { const r = repayLoan(state, cfg, a.amount); assert.ok(!r.error, r.error); state = r.state }
    else if (a.op === 'buy') { const r = buy(state, cfg, dayCfg, a.product, a.supplier, a.qty); assert.ok(!r.error, r.error); state = r.state }
    else if (a.op === 'price') { const r = setPrice(state, a.product, a.price, a.discount); assert.ok(!r.error, r.error); state = r.state }
    else if (a.op === 'forecast') assert.equal(forecastProfit(state), a.value, `forecast day ${day}`)
    else if (a.op === 'end_day') {
      const r = simDay(state, cfg, dayCfg)
      state = r.state
      reports.push(r.report)
    }
  }
  assert.equal(reports.length, 10)
  reports.forEach((rep, i) => assert.deepEqual(rep, fx.expected_days[i], `day ${i + 1} report`))
  const { result } = settle(state, cfg.start_cash)
  assert.deepEqual(result, fx.expected_settle)
})

test('demand formula spot checks (hand-calculated, same as the Python tests)', () => {
  const products = Object.fromEntries(cfg.products.map((p) => [p.id, p]))
  const day = (events = []) => ({ day: 1, trend: { soap: 1, milk: 1 }, ref: { soap: 30, milk: 30 }, events })
  assert.equal(demandFor(products.soap, day(), 30, 0), 25)
  assert.equal(demandFor(products.soap, day(), 36, 0), 19)
  assert.equal(demandFor(products.soap, day(), 30, 10), 28)
  assert.equal(demandFor(products.soap, day(), 60, 0), 0)
  assert.equal(demandFor(products.milk, day(), 1, 0), 75)
  const ev = [{ scope: 'all', demand_mult: 1.0, needs_discount: true }]
  assert.equal(demandFor(products.soap, day(ev), 30, 0), 21)
  assert.ok(demandFor(products.soap, day(ev), 30, 10) > 25)
})

test('actions are validated like the server does', () => {
  const st = newState(cfg)
  const d = cfg.daily[0]
  assert.equal(buy(st, cfg, d, 'soap', 'bulk', 29).error, 'below_min_order')
  assert.equal(buy(st, cfg, d, 'soap', 'local', 0).error, 'bad_quantity')
  assert.equal(buy(st, cfg, d, 'soap', 'local', 501).error, 'bad_quantity')
  assert.equal(buy(st, cfg, d, 'gold', 'local', 1).error, 'unknown_item')
  assert.equal(buy(st, cfg, d, 'notebook', 'local', 500).error, 'not_enough_cash')
  assert.equal(setPrice(st, 'soap', 0, 0).error, 'bad_price')
  assert.equal(setPrice(st, 'soap', 30, 7).error, 'bad_price')
  assert.equal(takeLoan(st, cfg, 123).error, 'bad_amount')
  assert.equal(takeLoan(st, cfg, 600_000).error, 'loan_cap')
  assert.equal(repayLoan(st, cfg, 50_000).error, 'cannot_repay')
  const r = buy(st, cfg, d, 'soap', 'local', 5)
  assert.equal(stockUnits(r.state, 'soap'), 5)
  assert.equal(stockUnits(st, 'soap'), 0, 'input state is not mutated')
})
