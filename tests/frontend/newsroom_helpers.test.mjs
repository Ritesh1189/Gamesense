import test from 'node:test'
import assert from 'node:assert/strict'
import { buildSubmission, canPublish, clock, moveItem } from '../../frontend/src/games/Arts/NewsroomRush/helpers.js'

test('moveItem swaps neighbours and ignores impossible moves', () => {
  assert.deepEqual(moveItem(['a', 'b', 'c'], 1, -1), ['b', 'a', 'c'])
  assert.deepEqual(moveItem(['a', 'b', 'c'], 1, 1), ['a', 'c', 'b'])
  const same = ['a', 'b']
  assert.equal(moveItem(same, 0, -1), same)
  assert.equal(moveItem(same, 1, 1), same)
  assert.equal(moveItem(same, 5, 1), same)
  assert.deepEqual(same, ['a', 'b'], 'input is not mutated')
})

test('clock formats whole seconds and never goes negative', () => {
  assert.equal(clock(240), '04:00')
  assert.equal(clock(59.2), '01:00')
  assert.equal(clock(0.1), '00:01')
  assert.equal(clock(-5), '00:00')
})

test('buildSubmission matches what the server expects', () => {
  const sub = buildSubmission({ order: ['c1', 'c3'], marks: { c1: 'use', c3: 'use', c6: 'reject', c8: 'reject', c2: 'none' },
    headline: 'h1', lead: 'l1', ethics: 'e2' })
  assert.deepEqual(sub, { selected: ['c1', 'c3'], rejected: ['c6', 'c8'], headline: 'h1', lead: 'l1', ethics: 'e2' })
  assert.deepEqual(buildSubmission({ order: [], marks: {} }), { selected: [], rejected: [], headline: null, lead: null, ethics: null })
})

test('canPublish needs a story, headline, opening sentence and an ethical decision', () => {
  const ok = { order: ['c1'], headline: 'h1', lead: 'l1', ethics: 'e1' }
  assert.ok(canPublish(ok))
  for (const k of ['headline', 'lead', 'ethics']) assert.ok(!canPublish({ ...ok, [k]: null }))
  assert.ok(!canPublish({ ...ok, order: [] }))
})
