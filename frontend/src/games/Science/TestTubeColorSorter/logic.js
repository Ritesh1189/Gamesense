// Client-side mirror of backend/app/game_engine/tube_sorter.py (instant feedback only).
// The server replays every POUR through its own copy of these rules before using it for analysis.

export const COLOURS = [
  { name: 'Ruby', hex: '#e53935', symbol: '●' },
  { name: 'Sky', hex: '#1e88e5', symbol: '▲' },
  { name: 'Lime', hex: '#7cb342', symbol: '■' },
  { name: 'Sun', hex: '#fdd835', symbol: '◆' },
  { name: 'Violet', hex: '#8e24aa', symbol: '★' },
  { name: 'Orange', hex: '#fb8c00', symbol: '♥' },
  { name: 'Teal', hex: '#00897b', symbol: '✚' },
  { name: 'Pink', hex: '#ec407a', symbol: '⬟' },
]

export function topRun(tube) {
  if (tube.length === 0) return [null, 0]
  const colour = tube[tube.length - 1]
  let n = 1
  while (n < tube.length && tube[tube.length - 1 - n] === colour) n++
  return [colour, n]
}

/** Units that would move from src to dst. 0 = illegal move. */
export function pourAmount(tubes, src, dst, cap = 4) {
  if (src === dst || !tubes[src] || !tubes[dst]) return 0
  const [colour, run] = topRun(tubes[src])
  if (colour === null) return 0
  const room = cap - tubes[dst].length
  if (room <= 0) return 0
  if (tubes[dst].length && tubes[dst][tubes[dst].length - 1] !== colour) return 0
  return Math.min(run, room)
}

export function applyPour(tubes, src, dst, cap = 4) {
  const n = pourAmount(tubes, src, dst, cap)
  if (n === 0) throw new Error('illegal pour')
  const next = tubes.map((t) => [...t])
  for (let k = 0; k < n; k++) next[dst].push(next[src].pop())
  return [next, n]
}

export const isSolved = (tubes) => tubes.every((t) => new Set(t).size <= 1)
