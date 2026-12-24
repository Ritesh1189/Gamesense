// Tiny WebAudio sound effects (no asset files). Browsers need a user gesture first; every
// call here happens inside a click handler or shortly after one.
let ctx = null

function tone(freq, start, dur, type = 'sine', gain = 0.08) {
  const c = ctx
  const o = c.createOscillator()
  const g = c.createGain()
  o.type = type
  o.frequency.value = freq
  g.gain.setValueAtTime(gain, c.currentTime + start)
  g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + start + dur)
  o.connect(g).connect(c.destination)
  o.start(c.currentTime + start)
  o.stop(c.currentTime + start + dur)
}

const SOUNDS = {
  select: () => tone(520, 0, 0.08),
  pour: () => { tone(300, 0, 0.12, 'triangle'); tone(380, 0.1, 0.12, 'triangle'); tone(460, 0.2, 0.15, 'triangle') },
  error: () => tone(140, 0, 0.2, 'sawtooth', 0.06),
  undo: () => tone(400, 0, 0.1, 'triangle'),
  hit: () => { tone(220, 0, 0.08, 'square', 0.06); tone(440, 0.07, 0.12, 'square', 0.06); tone(660, 0.16, 0.2, 'square', 0.06) },
  corrupt: () => { tone(120, 0, 0.18, 'sawtooth', 0.07); tone(90, 0.15, 0.25, 'sawtooth', 0.07) },
  coin: () => { tone(988, 0, 0.07, 'square', 0.05); tone(1319, 0.07, 0.18, 'square', 0.05) },
  win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.12, 0.25)),
}

export function play(name, enabled = true) {
  if (!enabled) return
  try {
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)()
    if (ctx.state === 'suspended') ctx.resume()
    SOUNDS[name]?.()
  } catch { /* audio is optional */ }
}
