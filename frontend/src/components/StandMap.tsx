import { useEffect, useRef } from 'react'
import type { Frames, Layout, Point } from '../lib/api'
import { CELL } from '../lib/heat'
import type { Heat } from '../lib/heat'

type Props = {
  layout: Layout
  blocked: string[]
  people?: Frames['frames'][number]
  heat?: Heat
  onToggleDoor?: (door: string) => void
  label: string
}

const PAD = 0.4

/** Mặt bằng khán đài. Nền và cửa là SVG, người vẽ bằng canvas vì có thể tới vài nghìn chấm. */
export function StandMap({ layout, blocked, people, heat, onToggleDoor, label }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [x0, y0, x1, y1] = layout.bounds
  const width = x1 - x0 + 2 * PAD
  const height = y1 - y0 + 2 * PAD
  const path = (p: Point[]) => 'M' + p.map(([x, y]) => `${x - x0 + PAD} ${y1 - y + PAD}`).join('L') + 'Z'

  useEffect(() => {
    const c = canvas.current!
    const draw = () => {
      const ratio = devicePixelRatio || 1
      c.width = Math.round(c.clientWidth * ratio)
      c.height = Math.round(c.clientHeight * ratio)
      const g = c.getContext('2d')!
      const scale = c.width / width
      const style = getComputedStyle(c)
      if (heat) {
        g.fillStyle = style.getPropertyValue('--heat')
        heat.values.forEach((v, i) => {
          g.globalAlpha = Math.min(1, v / heat.top)
          const row = Math.floor(i / heat.cols)
          g.fillRect(((i % heat.cols) * CELL + PAD) * scale, (y1 - y0 - (row + 1) * CELL + PAD) * scale, CELL * scale, CELL * scale)
        })
        return
      }
      const dots = people ?? layout.seats.map(([x, y]): [number, number, number] => [x, y, 2])
      ;['--move', '--wait', '--sit'].forEach((color, state) => {
        g.fillStyle = style.getPropertyValue(color)
        g.beginPath()
        for (const [x, y, s] of dots) {
          if (s !== state) continue
          const px = (x - x0 + PAD) * scale
          const py = (y1 - y + PAD) * scale
          g.moveTo(px + 0.18 * scale, py)
          g.arc(px, py, 0.18 * scale, 0, 7)
        }
        g.fill()
      })
    }
    draw()
    const observer = new ResizeObserver(draw)
    observer.observe(c)
    const dark = matchMedia('(prefers-color-scheme: dark)')
    dark.addEventListener('change', draw)
    return () => {
      observer.disconnect()
      dark.removeEventListener('change', draw)
    }
  }, [layout, people, heat, width, x0, y0, y1])

  return (
    <div className="map" style={{ aspectRatio: `${width} / ${height}` }}>
      <svg viewBox={`0 0 ${width} ${height}`} role="group" aria-label={label}>
        <path className="floor" fillRule="evenodd" d={[layout.outline, ...layout.holes].map(path).join('')} />
        {layout.aisles.map((a, i) => (
          <path key={i} className="stair" d={path(a)} />
        ))}
        {Object.entries(layout.exits).map(([door, ring]) => {
          const shut = blocked.includes(door)
          const xs = ring.map((p) => p[0] - x0 + PAD)
          const ys = ring.map((p) => y1 - p[1] + PAD)
          const [l, r, t, b] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
          const toggle = onToggleDoor && (() => onToggleDoor(door))
          return (
            <g
              key={door}
              className={`door ${shut ? 'shut' : 'open'} ${toggle ? 'clickable' : ''}`}
              {...(toggle && {
                role: 'button',
                tabIndex: 0,
                'aria-pressed': shut,
                'aria-label': `Cửa ${door}, ${shut ? 'đang bị chặn' : 'đang mở'}`,
                onClick: toggle,
                onKeyDown: (e: React.KeyboardEvent) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    toggle()
                  }
                },
              })}
            >
              {/* vùng bấm rộng hơn cửa */}
              <rect className="hit" x={l - 0.5} y={t - 1.2} width={r - l + 1} height={b - t + 1.6} />
              <rect className="leaf" x={l} y={t} width={r - l} height={b - t} />
              {shut && <path className="cross" d={`M${l} ${t}L${r} ${b}M${r} ${t}L${l} ${b}`} />}
              <text x={r + 0.25} y={b}>
                {door}
              </text>
            </g>
          )
        })}
      </svg>
      <canvas ref={canvas} aria-hidden="true" />
    </div>
  )
}
