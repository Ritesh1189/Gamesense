// Run: node --test "tests/frontend/*.test.mjs"
import test from 'node:test'
import assert from 'node:assert/strict'
import { applyOp, evaluate, outcome, usedUnits } from '../../frontend/src/games/Science/SuperAlgebrawl/logic.js'
import { SIZE, SPRITES } from '../../frontend/src/games/Science/SuperAlgebrawl/sprites.js'

const ALL = ['add', 'sub', 'mul', 'div', 'sq']

// Mirrors tests/game_logic/test_algebrawl.py so both copies of the rules behave identically.
test('valid operations', () => {
  assert.deepEqual(applyOp(6, 'add', 4), { value: 10 })
  assert.deepEqual(applyOp(6, 'sub', 4), { value: 2 })
  assert.deepEqual(applyOp(6, 'mul', 4), { value: 24 })
  assert.deepEqual(applyOp(24, 'div', 4), { value: 6 })
  assert.deepEqual(applyOp(7, 'sq'), { value: 49 })
  assert.deepEqual(applyOp(0, 'div', 5), { value: 0 })
})

test('invalid operations give a reason', () => {
  assert.deepEqual(applyOp(6, 'div', 0), { error: 'div_zero' })
  assert.deepEqual(applyOp(7, 'div', 2), { error: 'not_exact' })
  assert.deepEqual(applyOp(3, 'sub', 5), { error: 'negative' })
  assert.deepEqual(applyOp(100000, 'add', 1), { error: 'too_large' })
  assert.deepEqual(applyOp(400, 'sq'), { error: 'too_large' })
  assert.deepEqual(applyOp(6, 'add'), { error: 'missing_operand' })
})

test('spec example: Mouse 6 x Hedgehog 4 = 24', () => {
  const r = evaluate([6, 4], 0, [{ op: 'mul', unit: 1 }], ALL)
  assert.deepEqual(r, { value: 24 })
  assert.equal(outcome(r.value, 24), 'SUCCESS')
})

test('chains are left to right, units are single use, ops can be locked', () => {
  assert.deepEqual(evaluate([6, 4, 2], 0, [{ op: 'mul', unit: 1 }, { op: 'sub', unit: 2 }], ALL), { value: 22 })
  assert.deepEqual(evaluate([3, 2], 0, [{ op: 'add', unit: 1 }, { op: 'sq' }], ALL), { value: 25 })
  assert.deepEqual(evaluate([6, 4], 0, [{ op: 'add', unit: 0 }], ALL), { error: 'unit_reused' })
  assert.deepEqual(evaluate([6, 4], 0, [{ op: 'mul', unit: 1 }], ['add']), { error: 'op_not_allowed' })
  assert.deepEqual(evaluate([6, 4], 9, [{ op: 'mul', unit: 1 }], ALL), { error: 'bad_unit' })
  assert.deepEqual(evaluate([6, 4], 0, [], ALL), { error: 'empty' })
})

test('outcomes', () => {
  assert.equal(outcome(24, 24), 'SUCCESS')
  assert.equal(outcome(10, 24), 'UNDER')
  assert.equal(outcome(30, 24), 'OVER')
})

test('usedUnits includes start and operands', () => {
  assert.deepEqual([...usedUnits({ start: 2, steps: [{ op: 'add', unit: 0 }, { op: 'sq', unit: null }] })].sort(), [0, 2])
  assert.equal(usedUnits({ start: null, steps: [] }).size, 0)
})

test('every sprite is a 12x12 grid and every character has a palette colour', () => {
  for (const [name, { rows, palette }] of Object.entries(SPRITES)) {
    assert.equal(rows.length, SIZE, `${name} rows`)
    for (const row of rows) {
      assert.equal(row.length, SIZE, `${name} row "${row}"`)
      for (const ch of row) if (ch !== '.') assert.ok(palette[ch], `${name} missing colour for "${ch}"`)
    }
  }
  for (const needed of ['KING', 'MOUSE', 'HEDGEHOG', 'BLOB', 'BOSS']) assert.ok(SPRITES[needed], needed)
})
