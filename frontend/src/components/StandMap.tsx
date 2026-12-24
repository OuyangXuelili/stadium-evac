/** Mặt bằng 2D nhìn từ trên của một khu.
 * Nhận: mặt bằng, vị trí từng người, bản đồ nóng, phiếu. Trả: hình 2D, bấm cửa để đóng mở. */
import { useEffect, useRef } from 'react'
import type { Frames, Layout, Plan, Point } from '../lib/api'
import { CELL } from '../lib/heat'
import type { Heat } from '../lib/heat'
import { exitColor, zoneAt } from '../lib/scale'

type Props = {
  layout: Layout
  blocked: string[]
  people?: Frames['frames'][number]
  heat?: Heat
  /** Tô ghế theo lối ra được chỉ */
  plan?: Plan
  /** Khoảng lối bậc bị vật rơi chặn */
  fallen?: Point[][]
  /** Chỉ tô nhóm người này, số thứ tự theo GROUPS */
  group?: number
  /** Bấm vào một điểm của khán đài, tọa độ mét */
  onPick?: (x: number, y: number) => void
  onToggleDoor?: (door: string) => void
  label: string
}

const PAD = 0.4

/** Mặt bằng khán đài. Nền và cửa là SVG, người vẽ bằng canvas vì có thể tới vài nghìn chấm. */
export function StandMap({ layout, blocked, people, heat, plan, fallen, group, onToggleDoor, onPick, label }: Props) {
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
      if (plan && !people) {
        g.globalAlpha = 0.72
        for (const [x, y] of layout.seats) {
          g.fillStyle = style.getPropertyValue(exitColor(plan[zoneAt(layout, x, y)] ?? '1'))
          g.fillRect((x - x0 + PAD - 0.17) * scale, (y1 - y + PAD - 0.17) * scale, 0.34 * scale, 0.34 * scale)
        }
        return
      }
      const dots: Frames['frames'][number] = people ?? layout.seats.map(([x, y]) => [x, y, 2])
      const faded = (p: (typeof dots)[number]) => group != null && !!people && p[3] !== group
      ;['--seat', '--move', '--wait', '--sit'].forEach((color, i) => {
        g.fillStyle = style.getPropertyValue(color)
        g.beginPath()
        for (const p of dots) {
          const [x, y] = p
          if (faded(p) ? i : p[2] !== i - 1) continue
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
    return () => observer.disconnect()
  }, [layout, people, heat, plan, group, width, x0, y0, y1])

  return (
    <div className="map" style={{ aspectRatio: `${width} / ${height}`, '--ratio': width / height } as React.CSSProperties}>
      <svg viewBox={`0 0 ${width} ${height}`} role="group" aria-label={label}>
        <path className="floor" fillRule="evenodd" d={[layout.outline, ...layout.holes].map(path).join('')} />
        {layout.aisles.map((a, i) => (
          <path key={i} className="stair" d={path(a)} />
        ))}
        {layout.bays.map((b, i) => <path key={'bay' + i} className="bay" d={path([[b.left, b.rear], [b.right, b.rear], [b.right, b.rear + b.depth], [b.left, b.rear + b.depth]])}><title>{`Khoang xe lăn ${b.places} chỗ`}</title></path>)}
        {fallen && <path className="fallen" d={fallen.map(path).join(' ')} />}
        {onPick && <rect className="pick" width={width} height={height} onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          onPick(x0 - PAD + ((e.clientX - box.left) / box.width) * width, y1 + PAD - ((e.clientY - box.top) / box.height) * height)
        }} />}
        {Object.entries(layout.exits).map(([door, ring]) => {
          const shut = blocked.includes(door)
          const xs = ring.map((p) => p[0] - x0 + PAD)
          const ys = ring.map((p) => y1 - p[1] + PAD)
          const [l, r, t, b] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
          const wide = Math.max(r - l, shut ? 5.6 : 3.4)
          const toggle = onToggleDoor && (() => onToggleDoor(door))
          return (
            <g
              key={door}
              className={`door ${shut ? 'shut' : 'open'} ${toggle ? 'clickable' : ''}`}
              {...(toggle && {
                role: 'button',
                tabIndex: 0,
                'aria-pressed': shut,
                'aria-label': `Lối ra ${door}, ${shut ? 'đang bị chặn' : 'đang mở'}`,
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
              <rect className="hit" x={(l + r) / 2 - wide / 2 - 1} y={t - 6} width={wide + 2} height={b - t + 6.4} />
              <rect className="leaf" x={(l + r) / 2 - wide / 2} y={t - 0.9} width={wide} height={1.5} rx={0.2}
                style={shut ? undefined : { fill: `var(${exitColor(door)})` }} />
              <text x={(l + r) / 2} y={t + 0.2} textAnchor="middle">
                {shut ? `Lối ${door} chặn` : `Lối ${door}`}
              </text>
            </g>
          )
        })}
      </svg>
      <canvas ref={canvas} aria-hidden="true" />
    </div>
  )
}
