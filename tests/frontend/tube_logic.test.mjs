// Run: node --test tests/frontend
import test from 'node:test'
import assert from 'node:assert/strict'
import { applyPour, isSolved, pourAmount, topRun } from '../../frontend/src/games/Science/TestTubeColorSorter/logic.js'

// These cases deliberately mirror tests/game_logic/test_tube_sorter.py so both copies of
// the rules are held to the same behaviour.
test('top run', () => {
  assert.deepEqual(topRun([]), [null, 0])
  assert.deepEqual(topRun([1, 2, 2, 2]), [2, 3])
})

test('pour into empty tube and onto same colour', () => {
  const tubes = [[0, 1, 1], [], [1]]
  assert.equal(pourAmount(tubes, 0, 1), 2)
  assert.equal(pourAmount(tubes, 0, 2), 2)
  const [next, n] = applyPour(tubes, 0, 1)
  assert.deepEqual(next, [[0], [1, 1], [1]])
  assert.equal(n, 2)
  assert.deepEqual(tubes, [[0, 1, 1], [], [1]], 'input not mutated')
})

test('illegal pours', () => {
  const tubes = [[0, 1], [0], []]
  assert.equal(pourAmount(tubes, 0, 1), 0)
  assert.equal(pourAmount(tubes, 2, 0), 0)
  assert.equal(pourAmount(tubes, 0, 0), 0)
  assert.equal(pourAmount(tubes, 0, 9), 0)
  assert.throws(() => applyPour(tubes, 0, 1))
})

test('capacity limits the amount', () => {
  assert.equal(pourAmount([[3, 2, 2, 2], [2, 2]], 0, 1), 2)
  assert.equal(pourAmount([[2, 2, 2], [2, 2, 2, 2]], 0, 1), 0)
  assert.equal(pourAmount([[2, 2, 2], [2]], 0, 1), 3)
})

test('solved criterion', () => {
  assert.ok(isSolved([[1, 1], [2, 2, 2], []]))
  assert.ok(!isSolved([[1, 2], []]))
})
