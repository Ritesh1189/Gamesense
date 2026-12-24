// Client-side mirror of backend/app/game_engine/bazaar.py. Same formula, same integer money (paise).
// tests/frontend/bazaar_parity.test.mjs replays a 10-day script and must match the Python results exactly.
// The server replays the student's events through ITS copy, so this file only gives instant feedback.

export const MAX_QTY = 500
export const DISCOUNTS = [0, 5, 10, 20]
export const LIQUIDATION_PCT = 50

const clone = (x) => structuredClone(x)
const isInt = (n) => Number.isInteger(n)

export const rupees = (paise) => paise / 100
export const fmtMoney = (paise) => {
  const neg = paise < 0
  const r = Math.abs(Math.round(paise / 100))
  return `${neg ? '−' : ''}₹${r.toLocaleString('en-IN')}`
}

export function newState(config) {
  const first = config.daily[0]
  return {
    cash: config.start_cash,
    loan: 0,
    stock: Object.fromEntries(config.products.map((p) => [p.id, []])),
    prices: Object.fromEntries(config.products.map((p) => [p.id, [first.ref[p.id], 0]])),
  }
}

export const stockUnits = (state, pid) => state.stock[pid].reduce((a, b) => a + b[0], 0)

/** -> { state, cost } or { error } */
export function buy(state, config, dayCfg, pid, sid, qty) {
  const sup = config.suppliers.find((s) => s.id === sid)
  if (!(pid in dayCfg.cost) || !sup) return { error: 'unknown_item' }
  if (!isInt(qty) || qty < 1 || qty > MAX_QTY) return { error: 'bad_quantity' }
  if (qty < sup.min_order) return { error: 'below_min_order' }
  const unit = dayCfg.cost[pid][sid] * 100
  const cost = unit * qty
  if (cost > state.cash) return { error: 'not_enough_cash' }
  const st = clone(state)
  st.cash -= cost
  st.stock[pid].push([qty, unit, 0])
  return { state: st, cost }
}

export function setPrice(state, pid, price, disc) {
  if (!(pid in state.prices)) return { error: 'unknown_item' }
  if (!isInt(price) || price < 1 || price > 999 || !DISCOUNTS.includes(disc)) return { error: 'bad_price' }
  const st = clone(state)
  st.prices[pid] = [price, disc]
  return { state: st }
}

export function takeLoan(state, config, amount) {
  if (!isInt(amount) || amount <= 0 || amount % config.loan_step) return { error: 'bad_amount' }
  if (state.loan + amount > config.max_loan) return { error: 'loan_cap' }
  const st = clone(state)
  st.loan += amount
  st.cash += amount
  return { state: st }
}

export function repayLoan(state, config, amount) {
  if (!isInt(amount) || amount <= 0 || amount % config.loan_step) return { error: 'bad_amount' }
  if (amount > state.loan || amount > state.cash) return { error: 'cannot_repay' }
  const st = clone(state)
  st.loan -= amount
  st.cash -= amount
  return { state: st }
}

/** Profit if every unit in stock sold at the applied prices, minus what it cost (paise). */
export function forecastProfit(state) {
  let total = 0
  for (const [pid, batches] of Object.entries(state.stock)) {
    const [price, disc] = state.prices[pid]
    for (const [qty, unit] of batches) total += qty * price * (100 - disc) - qty * unit
  }
  return total
}

export function eventMultiplier(events, pid, disc) {
  let e = 1.0
  for (const ev of events) {
    if (ev.scope !== 'all' && ev.scope !== pid) continue
    e = e * (ev.needs_discount ? (disc >= 10 ? 1.10 : 0.85) : ev.demand_mult)
  }
  return e
}

export function demandFor(product, dayCfg, price, disc) {
  const pid = product.id
  const peff = (price * (100 - disc)) / 100
  const ref = dayCfg.ref[pid]
  const f = Math.max(0.0, Math.min(2.5, 1 + (product.elasticity * (ref - peff)) / ref))
  const e = eventMultiplier(dayCfg.events, pid, disc)
  return Math.floor(product.base_demand * dayCfg.trend[pid] * e * f + 0.5)
}

/** Open the shop. -> { state, report } */
export function simDay(state, config, dayCfg) {
  const st = clone(state)
  const rep = { day: dayCfg.day, products: {}, revenue: 0, cogs: 0, wastage: 0, rent: config.rent, interest: 0,
    cash_before_open: state.cash }
  for (const p of config.products) {
    const batches = st.stock[p.id]
    const avail = batches.reduce((a, b) => a + b[0], 0)
    const [price, disc] = st.prices[p.id]
    const demand = demandFor(p, dayCfg, price, disc)
    const sold = Math.min(demand, avail)
    let need = sold
    let cogs = 0
    for (const b of batches) {
      const take = Math.min(b[0], need)
      b[0] -= take
      cogs += take * b[1]
      need -= take
    }
    st.stock[p.id] = batches.filter((b) => b[0] > 0)
    const revenue = sold * price * (100 - disc)
    rep.products[p.id] = { demand, avail, sold, stockout: demand > avail, revenue, cogs, price, disc,
      wasted_qty: 0, wasted_cost: 0 }
    rep.revenue += revenue
    rep.cogs += cogs
  }
  rep.interest = Math.floor((st.loan * config.interest_pct) / 100)
  st.cash += rep.revenue - config.rent - rep.interest
  for (const p of config.products) {
    const keep = []
    for (const b of st.stock[p.id]) {
      b[2] += 1
      if (p.shelf_life !== null && b[2] >= p.shelf_life) {
        const r = rep.products[p.id]
        r.wasted_qty += b[0]
        r.wasted_cost += b[0] * b[1]
        rep.wastage += b[0] * b[1]
      } else keep.push(b)
    }
    st.stock[p.id] = keep
  }
  rep.profit = rep.revenue - rep.cogs - rep.wastage - rep.rent - rep.interest
  rep.cash_after = st.cash
  rep.bankrupt = st.cash < 0
  return { state: st, report: rep }
}

/** After the last day: repay the loan, value unsold stock at LIQUIDATION_PCT of cost. */
export function settle(state, startCash) {
  const st = clone(state)
  st.cash -= st.loan
  st.loan = 0
  const leftover = Object.values(st.stock).flat().reduce((a, b) => a + b[0] * b[1], 0)
  const liquidation = Math.floor((leftover * LIQUIDATION_PCT) / 100)
  const netWorth = st.cash + liquidation
  return { state: st, result: { cash: st.cash, leftover_cost: leftover, liquidation_value: liquidation,
    net_worth: netWorth, profit: netWorth - startCash, bankrupt: st.cash < 0 } }
}

export const ERROR_TEXT = {
  not_enough_cash: 'Not enough cash for that order.',
  below_min_order: 'This supplier needs a bigger minimum order.',
  bad_quantity: 'Enter a whole number from 1 to 500.',
  unknown_item: 'Unknown product or supplier.',
  bad_price: 'Choose a price from ₹1 to ₹999 and a listed discount.',
  bad_amount: 'Loans move in ₹500 steps.',
  loan_cap: 'The most you can owe is ₹5,000.',
  cannot_repay: 'You cannot repay more than you owe or more cash than you have.',
}
