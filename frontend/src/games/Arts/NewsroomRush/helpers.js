// Small pure helpers for the newsroom desk (kept separate so they can be tested without React).

/** Move the item at `index` one place up (-1) or down (+1). Returns a new array; out-of-range moves are no-ops. */
export function moveItem(list, index, dir) {
  const to = index + dir
  if (index < 0 || index >= list.length || to < 0 || to >= list.length) return list
  const next = [...list]
  ;[next[index], next[to]] = [next[to], next[index]]
  return next
}

/** mm:ss for a number of seconds (never negative). */
export function clock(seconds) {
  const s = Math.max(0, Math.ceil(seconds))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

/** What the student has built so far, in the shape the server's review endpoint expects. */
export function buildSubmission({ order, marks, headline, lead, ethics }) {
  return {
    selected: [...order],
    rejected: Object.entries(marks).filter(([, m]) => m === 'reject').map(([id]) => id),
    headline: headline ?? null,
    lead: lead ?? null,
    ethics: ethics ?? null,
  }
}

/** A round can be published by hand once there is something to publish. */
export const canPublish = ({ order, headline, lead, ethics }) => order.length > 0 && !!headline && !!lead && !!ethics

export const VERDICT_LABEL = {
  FACT: 'Verified fact', QUOTE: 'On-record quote', IMAGE: 'Verified photo',
  RUMOUR: 'Unverified rumour', BIASED: 'Opinion, not evidence', FAKE: 'Fake',
}
