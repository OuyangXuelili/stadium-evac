/** Mặt bằng 2D nhìn từ trên của một khu.
 * Nhận: mặt bằng, vị trí từng người, bản đồ nóng, phiếu. Trả: hình 2D, bấm cửa để đóng mở. */
import { useEffect, useRef, useState } from 'react'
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
  /** Các vùng bị vật rơi hoặc cháy chặn */
  fallen?: Point[][]
  /** Tên ghi ở giữa từng chỗ bị chặn */
  names?: { text: string; at: Point }[]
  /** Chỉ tô nhóm người này, số thứ tự theo GROUPS */
  group?: number
  /** Bấm vào một điểm của khán đài, tọa độ mét */
  onPick?: (x: number, y: number) => void
  /** Kéo từ góc này sang góc kia, tọa độ mét */
  onDraw?: (from: Point, to: Point) => void
  onToggleDoor?: (door: string) => void
  label: string
}

const PAD = 0.4

/** Mặt bằng khán đài. Nền và cửa là SVG, người vẽ bằng canvas vì có thể tới vài nghìn chấm. */
export function StandMap({ layout, blocked, people, heat, plan, fallen, names, group, onToggleDoor, onPick, onDraw, label }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [box, setBox] = useState<[Point, Point] | null>(null)
  const [x0, y0, x1, y1] = layout.bounds
  const width = x1 - x0 + 2 * PAD
  const height = y1 - y0 + 2 * PAD
  const path = (p: Point[]) => 'M' + p.map(([x, y]) => `${x - x0 + PAD} ${y1 - y + PAD}`).join('L') + 'Z'

  const metres = (e: React.PointerEvent): Point => {
    const r = e.currentTarget.getBoundingClientRect()
    return [x0 - PAD + ((e.clientX - r.left) / r.width) * width, y1 + PAD - ((e.clientY - r.top) / r.height) * height]
  }

  useEffect(() => {
    const c = canvas.current!
    const draw = () => {
      const ratio = devicePixelRatio || 1
      c.width = Math.round(c.clientWidth * ratio)
      c.height = Math.round(c.clientHeight * ratio)
      const g = c.getContext('2d')!
      const scale = c.width / width
      const style = getComputedStyle(c)
      // khán đài lúc nào cũng đủ ghế; người vẽ đè lên ghế
      g.fillStyle = style.getPropertyValue('--chair')
      for (const [x, y] of layout.seats) g.fillRect((x - x0 + PAD - 0.15) * scale, (y1 - y + PAD - 0.15) * scale, 0.3 * scale, 0.3 * scale)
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
      const dots: Frames['frames'][number] = people ?? []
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
        {box && <path className="drawing" d={path([box[0], [box[1][0], box[0][1]], box[1], [box[0][0], box[1][1]]])} />}
        {onPick && <rect className={onDraw ? 'pick draw' : 'pick'} width={width} height={height}
          onPointerDown={(e) => {
            if (e.button) return
            e.currentTarget.setPointerCapture(e.pointerId)
            setBox([metres(e), metres(e)])
          }}
          onPointerMove={(e) => { if (box) setBox([box[0], metres(e)]) }}
          onPointerCancel={() => setBox(null)}
          onPointerUp={(e) => {
            if (!box) return
            const [from, to] = [box[0], metres(e)]
            setBox(null)
            // nhích tay chưa tới một mét thì vẫn là bấm
            if (onDraw && Math.hypot(to[0] - from[0], to[1] - from[1]) >= 1) onDraw(from, to)
            else onPick(...from)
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
              {/* vùng bấm rộng hơn cửa; đang đặt cháy, vật rơi thì thu về sát nhãn để không che lối bậc */}
              <rect className="hit" x={(l + r) / 2 - wide / 2 - (onPick ? 0.3 : 1)} y={t - (onPick ? 1.2 : 6)} width={wide + (onPick ? 0.6 : 2)} height={onPick ? 2.1 : b - t + 6.4} />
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
      {/* tên nằm trên lớp chấm ghế, không thì bị che */}
      {names && names.length > 0 && <svg className="names" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
        {names.map((n) => <text key={n.text} className="name" x={n.at[0] - x0 + PAD} y={y1 - n.at[1] + PAD} textAnchor="middle" dominantBaseline="central">{n.text}</text>)}
      </svg>}
    </div>
  )
}
