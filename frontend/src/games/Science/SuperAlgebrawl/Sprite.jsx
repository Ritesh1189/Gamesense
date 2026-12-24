import { useEffect, useRef } from 'react'
import { SIZE, SPRITES } from './sprites'

/** Draws one pixel-art sprite on a tiny canvas and scales it up without smoothing. */
export default function Sprite({ name, scale = 8, label, className = '', flip = false }) {
  const ref = useRef(null)
  useEffect(() => {
    const ctx = ref.current.getContext('2d')
    const { rows, palette } = SPRITES[name]
    ctx.clearRect(0, 0, SIZE, SIZE)
    rows.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch === '.') return
      ctx.fillStyle = palette[ch]
      ctx.fillRect(x, y, 1, 1)
    }))
  }, [name])
  return (
    <canvas ref={ref} width={SIZE} height={SIZE} role="img" aria-label={label || name}
      className={className}
      style={{ width: SIZE * scale, height: SIZE * scale, imageRendering: 'pixelated', transform: flip ? 'scaleX(-1)' : undefined }} />
  )
}
