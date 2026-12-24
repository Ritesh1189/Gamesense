// Client-side mirror of backend/app/game_engine/algebrawl.py (instant feedback only).
// The server replays every submitted equation through its own copy of these rules.

export const MAX_VALUE = 100000
export const OP_ORDER = ['add', 'sub', 'mul', 'div', 'sq']
export const SYMBOL = { add: '+', sub: '−', mul: '×', div: '÷', sq: 'x²' }
export const OP_NAME = { add: 'Add', sub: 'Subtract', mul: 'Multiply', div: 'Divide', sq: 'Square' }

export const ERROR_TEXT = {
  div_zero: 'You cannot divide by zero.',
  not_exact: 'That division is not exact. Only whole numbers are allowed.',
  negative: 'The result cannot go below zero.',
  too_large: 'That number is too big!',
  unit_reused: 'Each unit can be used only once per attack.',
  op_not_allowed: 'That card is not available on this level.',
  bad_unit: 'Pick one of your units.',
}

/** -> { value } or { error } */
export function applyOp(value, op, operand = null) {
  let next
  if (op === 'sq') next = value * value
  else {
    if (operand === null) return { error: 'missing_operand' }
    if (op === 'add') next = value + operand
    else if (op === 'sub') {
      next = value - operand
      if (next < 0) return { error: 'negative' }
    } else if (op === 'mul') next = value * operand
    else if (op === 'div') {
      if (operand === 0) return { error: 'div_zero' }
      if (value % operand !== 0) return { error: 'not_exact' }
      next = value / operand
    } else return { error: 'unknown_op' }
  }
  if (next > MAX_VALUE) return { error: 'too_large' }
  return { value: next }
}

/** Evaluate start + steps left to right. -> { value } or { error } */
export function evaluate(values, start, steps, allowed) {
  if (!Number.isInteger(start) || start < 0 || start >= values.length) return { error: 'bad_unit' }
  if (!steps.length) return { error: 'empty' }
  const used = new Set([start])
  let value = values[start]
  for (const s of steps) {
    if (!allowed.includes(s.op)) return { error: 'op_not_allowed' }
    let operand = null
    if (s.op !== 'sq') {
      if (!Number.isInteger(s.unit) || s.unit < 0 || s.unit >= values.length) return { error: 'bad_unit' }
      if (used.has(s.unit)) return { error: 'unit_reused' }
      used.add(s.unit)
      operand = values[s.unit]
    }
    const r = applyOp(value, s.op, operand)
    if (r.error) return r
    value = r.value
  }
  return { value }
}

export const outcome = (result, target) => (result === target ? 'SUCCESS' : result < target ? 'UNDER' : 'OVER')

/** Units already committed to the equation being built. */
export function usedUnits(chain) {
  const s = new Set()
  if (chain.start !== null) s.add(chain.start)
  chain.steps.forEach((x) => { if (x.unit !== null && x.unit !== undefined) s.add(x.unit) })
  return s
}
