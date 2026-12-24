import { useCallback, useEffect, useRef } from 'react'

/**
 * A clock that does not run while the browser tab is hidden, so a student who switches tabs
 * is not recorded as "thinking" for minutes. now() is active milliseconds.
 */
export default function useActiveClock() {
  const hidden = useRef({ total: 0, since: null })
  const last = useRef(0)

  const now = useCallback(() => {
    const h = hidden.current
    return performance.now() - h.total - (h.since !== null ? performance.now() - h.since : 0)
  }, [])

  useEffect(() => {
    const onVis = () => {
      const h = hidden.current
      if (document.hidden) h.since = performance.now()
      else if (h.since !== null) { h.total += performance.now() - h.since; h.since = null }
    }
    document.addEventListener('visibilitychange', onVis)
    last.current = now()
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [now])

  /** Seconds since the previous lap() (or reset()), rounded to milliseconds. */
  const lap = useCallback(() => {
    const t = now()
    const s = Math.max(0, (t - last.current) / 1000)
    last.current = t
    return Math.round(s * 1000) / 1000
  }, [now])

  const reset = useCallback(() => { last.current = now() }, [now])
  return { now, lap, reset }
}
