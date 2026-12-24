import { useCallback, useEffect, useRef } from 'react'
import api from '../services/api'

const FLUSH_EVERY = 10
const FLUSH_MS = 5000

/**
 * Buffers gameplay events and sends them to /games/<key>/events in batches.
 * Failed batches are kept and retried, so a flaky connection does not lose telemetry.
 * Event IDs make the retry safe: the server ignores duplicates.
 */
export default function useTelemetry(gameKey) {
  const session = useRef(null)
  const buffer = useRef([])
  const sending = useRef(false)

  const flush = useCallback(async () => {
    if (!session.current || sending.current || buffer.current.length === 0) return
    sending.current = true
    const batch = buffer.current.splice(0, 200)
    try {
      await api.post(`/games/${gameKey}/events`, { session_id: session.current, events: batch })
    } catch {
      buffer.current.unshift(...batch)
    } finally {
      sending.current = false
    }
  }, [gameKey])

  useEffect(() => {
    const id = setInterval(flush, FLUSH_MS)
    return () => { clearInterval(id); flush() }
  }, [flush])

  const start = useCallback(async () => {
    const { data } = await api.post(`/games/${gameKey}/start`)
    session.current = data.session_id
    return data
  }, [gameKey])

  const push = useCallback((event_type, activity_id, fields = {}, metadata = {}) => {
    buffer.current.push({
      event_uid: crypto.randomUUID().replaceAll('-', ''),
      event_type, activity_id, timestamp: new Date().toISOString(), metadata, ...fields,
    })
    if (buffer.current.length >= FLUSH_EVERY) flush()
  }, [flush])

  const complete = useCallback(async () => {
    // Drain everything before asking the server to analyse the session.
    for (let i = 0; i < 5 && buffer.current.length; i++) await flush()
    if (buffer.current.length) throw new Error('Some gameplay data could not be saved. Check your connection.')
    const { data } = await api.post(`/games/${gameKey}/complete`, { session_id: session.current })
    return data
  }, [gameKey, flush])

  return { start, push, flush, complete }
}
